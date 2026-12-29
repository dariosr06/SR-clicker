# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""De la cámara al puntero, con todo fallo acabando en pausa. @spec REQ-01, REQ-03, REQ-06"""

from __future__ import annotations

import statistics
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeAlias

import numpy as np

from ..domain.control import ControlEvent, ControlState, CursorReading, CursorVerdict
from ..domain.geometry import ActiveZone, ImagePoint, ScreenSize
from ..domain.gestures import DEFAULT_BINDINGS, Bindings, Finger, GestureInterpreter
from ..domain.hand import FingerState, HandObservation
from ..domain.mapping import HomographyMapper, ZoneMapper
from ..domain.pointer import MoveTo, PointerCommand, PointerController
from ..domain.poses import FistScroller, RockSwitch, Wheel
from ..domain.result import Err, Ok, Result
from .ports import Frame, FrameSource, HandTracker, PointerDevice

# Para medir o registrar desde fuera. Se llama desde el hilo del modelo: debe ser rápido.
Observer: TypeAlias = Callable[[HandObservation | None, PointerCommand, float], None]

FROZEN = "La cámara no envía imágenes nuevas. Revisa que Iriun siga conectado en el móvil."
RECOVERED = "La cámara ha vuelto. Activa el control cuando quieras."
MODEL_SILENT = "El modelo de la mano no responde. Vuelve a activar para reintentarlo."
UNEXPECTED = "Ha fallado algo inesperado y el control se ha parado. Reinicia el programa."
NO_HOTKEY = "Sin la tecla de pausa no se puede activar: otro programa la está usando."
BLOCKED = "Windows no deja mover el puntero aquí: la ventana es de administrador."
OPENING = "La cámara todavía se está abriendo. Espera a ver la imagen."
BUSY = "El programa está ocupado. Vuelve a intentarlo."


@dataclass(frozen=True, slots=True)
class Limits:
    """Tiempos en segundos."""

    frozen_s: float = 0.5  # REQ-01
    first_image_s: float = 8.0  # Iriun tarda en dar la primera
    model_s: float = 1.5
    retry_s: float = 2.0
    reopen_s: float = 8.0  # con la imagen congelada, probar a abrir la cámara otra vez
    surprise_s: float = 1.0  # F8 justo tras una pausa automática quería pausar, no activar
    watch_s: float = 0.05
    recovery_frames: int = 10  # un cartel de «desconectado» también es una imagen nueva


@dataclass(frozen=True, slots=True)
class Sighting:
    """Dónde señala el índice al calibrar, o None si no señala, y cuándo se vio."""

    point: ImagePoint | None = None
    at: float = -float("inf")


@dataclass(frozen=True, slots=True, eq=False)
class UiSnapshot:
    """Lo que necesita una ventana para pintarse. @spec REQ-10"""

    state: ControlState
    frame: Frame | None
    hand: HandObservation | None
    notice: str
    fps: float
    own_ms: float
    clicks_enabled: bool
    clicks_blocked: tuple[Finger, ...]
    scrolling: bool
    pointing: Sighting
    fingers: FingerState | None  # los levantados, si se ve la mano
    other_gesture: bool  # esos dedos son el gesto del dorso, no un clic


class ControlLoop:
    """Une cámara, modelo y puntero.

    Hilos: uno captura, el modelo responde en el suyo y un vigilante comprueba que los otros dos
    siguen vivos. `_active` y `_camera_ok` se consultan sin cerrojo justo antes de mover: pausar
    nunca espera a nadie, ni a un modelo atascado. @spec REQ-06, RNF-09
    """

    def __init__(
        self,
        source: FrameSource,
        tracker: HandTracker,
        pointer: PointerDevice,
        controller: PointerController,
        observer: Observer | None = None,
        limits: Limits = Limits(),
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._source, self._tracker, self._pointer = source, tracker, pointer
        self._controller, self._observer = controller, observer
        self._limits, self._clock = limits, clock
        self._lock = threading.RLock()  # protege `_controller`
        self._active, self._stopping = threading.Event(), threading.Event()
        self._calibrating = threading.Event()
        self._switching = threading.Event()
        self._seen = Sighting()
        self._bindings: Bindings = DEFAULT_BINDINGS
        self._threads: list[threading.Thread] = []
        self._opened = False
        self._camera_ok, self._camera_lost = False, False  # ninguna de las dos: aún abriéndose
        self._camera_worked = False  # solo «vuelve» la que ya se había visto
        self._opened_at = self._activated_at = self._answered_at = -float("inf")
        self._stopped_itself_at = -float("inf")
        self._new_at: float | None = None
        self._submitted_at = -float("inf")
        self._fresh = 0
        self._sample: np.ndarray | None = None
        self._frame: Frame | None = None
        self._hand: HandObservation | None = None
        self._notice = ""
        self._blocked_at = -float("inf")
        self._fps = 0.0
        self.own_ms: deque[float] = deque(maxlen=20000)  # RNF-05

    # --- Órdenes, desde cualquier hilo ---

    def start(self) -> Result[None]:
        """Arranca en pausa. Si la cámara no está, sigue intentándolo. @spec REQ-01"""
        started = self._tracker.start(self._on_hand)
        if isinstance(started, Ok):
            for work in (self._capture, self._watch):
                thread = threading.Thread(target=self._guarded, args=(work,), daemon=True)
                self._threads.append(thread)
                thread.start()
        return started

    def stop(self) -> None:
        self._stopping.set()
        self._pause()
        for thread in self._threads:
            thread.join(timeout=3)
        # MediaPipe espera sin límite a que termine su última respuesta: si está atascada, se deja.
        closing = threading.Thread(target=self._tracker.stop, daemon=True)
        closing.start()
        closing.join(timeout=3)
        self._pointer.release_all()

    def use_camera(self, name: str) -> None:
        """Cambia de cámara, también en marcha. Queda en pausa. @spec REQ-22"""
        self._source.choose(name)
        self._switching.set()
        self._pause()

    def toggle(self) -> None:
        """La tecla de pausa. Calibrando, cancela. @spec REQ-06"""
        surprised = self._clock() - self._stopped_itself_at < self._limits.surprise_s
        if self._calibrating.is_set():
            self.stop_calibration()
        elif self._active.is_set() or not surprised:
            self.set_active(not self._active.is_set())

    def set_active(self, on: bool) -> None:
        if not on:
            self._active.clear()
            self._pointer.release_all()
            self._notice = "" if self._camera_ok else self._notice
        elif self._camera_ok and not self._stopping.is_set():
            self._activate()
        elif not self._camera_lost:
            self._notice = OPENING

    def set_zone(self, zone: ActiveZone, mirror: bool) -> None:
        """@spec REQ-08"""
        with self._lock:
            self._controller.mapper = ZoneMapper(zone, mirror)

    def set_calibration(self, mapper: HomographyMapper) -> None:
        """@spec REQ-09"""
        with self._lock:
            self._controller.mapper = mapper

    def set_clicks(self, enabled: bool, bindings: Bindings | None = None) -> None:
        """Sin `bindings`, cada dedo sigue haciendo lo mismo. @spec REQ-15, REQ-18"""
        with self._lock:
            self._bindings = self._bindings if bindings is None else dict(bindings)
            self._controller.gestures = GestureInterpreter(self._bindings) if enabled else None
        self._pointer.release_all()

    def set_gestures(self, scroll: bool, task_view: bool, scroll_inverted: bool = False) -> None:
        """@spec REQ-19, REQ-20"""
        with self._lock:
            self._controller.scroller = FistScroller(inverted=scroll_inverted) if scroll else None
            self._controller.rock = RockSwitch() if task_view else None

    def start_calibration(self) -> Result[None]:
        """El modelo mira la mano, pero nada mueve el puntero. @spec REQ-09"""
        self.set_active(False)
        started: Result[None] = Err(BUSY)
        if self._lock.acquire(timeout=1.0):
            try:
                if self._camera_ok and not self._stopping.is_set():
                    self._active.clear()  # F8 pudo activar mientras se esperaba el cerrojo
                    self._controller.handle(ControlEvent.PAUSE)
                    self._controller.handle(ControlEvent.CALIBRATE)
                    self._activated_at = self._answered_at = self._clock()
                    self._hand, self._seen, self._notice = None, Sighting(), ""
                    self._calibrating.set()
                    started = Ok(None)
                else:
                    started = Err(self._notice if self._camera_lost else OPENING)
            finally:
                self._lock.release()
        return started

    def stop_calibration(self) -> None:
        self._calibrating.clear()

    @property
    def screen(self) -> ScreenSize:
        return self._controller.screen

    @property
    def state(self) -> ControlState:
        state = self._controller.state if self._active.is_set() else ControlState.PAUSED
        state = ControlState.CALIBRATING if self._calibrating.is_set() else state
        return ControlState.FAILED if self._camera_lost else state

    def snapshot(self) -> UiSnapshot:
        gestures, scroller, rock = (
            self._controller.gestures, self._controller.scroller, self._controller.rock
        )  # fmt: skip
        controlling, hand = self._in_control(), self._hand if self._watching_hand() else None
        blocked = controlling and self._clock() - self._blocked_at < 1.0
        waiting = gestures.blocked if controlling and gestures is not None else ()
        if rock is not None and rock.claims:
            waiting = ()  # no es que falte bajarlos: están haciendo otro gesto
        return UiSnapshot(
            self.state,
            self._frame,
            hand,
            BLOCKED if blocked else self._notice,
            self._fps,
            statistics.median(list(self.own_ms)[-30:] or [0.0]),
            gestures is not None,
            waiting,
            controlling and scroller is not None and scroller.active,
            self._seen,
            self._controller.raised if hand is not None else None,
            hand is not None and rock is not None and rock.claims,
        )

    # --- Pausa y fallos ---

    def _in_control(self) -> bool:
        return self._active.is_set() and self._camera_ok

    def _watching_hand(self) -> bool:
        """El modelo solo trabaja al controlar o calibrar (RNF-06)."""
        return self._in_control() or (self._calibrating.is_set() and self._camera_ok)

    def _pause(self, notice: str = "") -> None:
        self._active.clear()
        self._calibrating.clear()
        self._pointer.release_all()
        self._notice = notice
        if notice:
            self._stopped_itself_at = self._clock()

    def _activate(self) -> None:
        # Con límite: si el modelo se ha atascado con el cerrojo, F8 no debe quedarse esperando.
        if self._lock.acquire(timeout=1.0):
            try:
                if self._camera_ok and not self._stopping.is_set():  # pudo perderse esperando
                    self._calibrating.clear()
                    self._controller.handle(ControlEvent.PAUSE)
                    state = self._controller.handle(ControlEvent.ACTIVATE)
                    self._activated_at = self._answered_at = self._clock()
                    self._hand = None
                    self._notice = "" if state.active else NO_HOTKEY
                    if state.active:
                        self._active.set()
            finally:
                self._lock.release()
        else:
            self._notice = BUSY

    def _lose_camera(self, notice: str) -> None:
        self._camera_ok, self._camera_lost, self._fresh = False, True, 0
        self._pause(notice)

    def _guarded(self, work: Callable[[], None]) -> None:
        """Un error no previsto en un hilo no puede dejar el control puesto. @spec RNF-09"""
        finished = False
        try:
            work()
            finished = True
        finally:
            if not finished:
                self._stopping.set()
                self._lose_camera(UNEXPECTED)

    # --- Hilo de captura ---

    def _capture(self) -> None:
        try:
            while not self._stopping.is_set():
                self.capture_step()
        finally:
            self._source.close()

    def capture_step(self) -> None:
        """Abre la cámara o procesa un fotograma."""
        if self._switching.is_set():
            self._switching.clear()
            self._forget_camera()
        if not self._opened:
            opened = self._source.open()
            self._opened_at, self._new_at = self._clock(), None
            self._opened = isinstance(opened, Ok)  # lo último: el vigilante mira los otros dos
            if isinstance(opened, Err):
                self._lose_camera(opened.message)
                self._stopping.wait(self._limits.retry_s)
        else:
            read = self._source.next_frame()
            if isinstance(read, Ok):
                self._accept(read.value)
            elif self._silent():
                self._lose_camera(read.message)
                self._reopen()
            else:
                self._stopping.wait(0.01)

    def _forget_camera(self) -> None:
        """La siguiente empieza de cero: ni la imagen ni los fallos de la anterior valen."""
        self._camera_ok, self._fresh = False, 0
        self._pause()  # se pudo activar entre medias
        self._reopen()
        self._camera_lost, self._camera_worked, self._notice = False, False, ""
        self._frame, self._sample, self._hand, self._fps = None, None, None, 0.0

    def _reopen(self) -> None:
        """Cerrar puede tardar: antes de empezar, el vigilante deja de esperar imágenes de ella."""
        self._opened = False
        self._source.close()

    def _silent(self) -> bool:
        """¿Lleva demasiado sin una imagen nueva?"""
        waiting = self._new_at is None
        since = self._opened_at if self._new_at is None else self._new_at
        limit = self._limits.first_image_s if waiting else self._limits.frozen_s
        return self._clock() - since > limit

    def _accept(self, frame: Frame) -> None:
        # Una cámara de verdad nunca repite una imagen exacta: siempre hay algo de ruido.
        sample = frame.image[::16, ::16]
        if self._sample is None or not np.array_equal(sample, self._sample):
            gap = frame.captured_at - (self._new_at or frame.captured_at)
            self._fps = 0.9 * self._fps + 0.1 / gap if gap > 0 else self._fps
            self._sample, self._new_at = sample.copy(), frame.captured_at
            self._fresh += 1
        self._frame = frame
        needed = self._limits.recovery_frames if self._camera_lost else 1
        if not self._camera_ok and self._fresh >= needed:
            self._notice = RECOVERED if self._camera_lost and self._camera_worked else ""
            self._stopped_itself_at = self._clock() if self._camera_lost else self._stopped_itself_at
            self._camera_ok, self._camera_lost, self._camera_worked = True, False, True
        elif self._camera_lost and self._clock() - (self._new_at or self._opened_at) > self._limits.reopen_s:
            self._reopen()  # sigue «funcionando» pero repite la misma imagen
        if self._watching_hand():
            self._submitted_at = self._clock()
            sent = self._tracker.submit(frame)
            if isinstance(sent, Err):
                self._pause(sent.message)

    # --- Hilo vigilante ---

    def _watch(self) -> None:
        while not self._stopping.wait(self._limits.watch_s):
            self.watch_step()

    def watch_step(self) -> None:
        """Funciona aunque la cámara o el modelo se hayan quedado bloqueados. @spec REQ-01, RNF-09"""
        if self._opened and not self._camera_lost and self._silent():
            self._lose_camera(FROZEN)
        waiting = self._submitted_at > self._answered_at
        if self._watching_hand() and waiting and self._clock() - self._answered_at > self._limits.model_s:
            self._pause(MODEL_SILENT)
        if not self._camera_ok:
            self._active.clear()
            self._calibrating.clear()
        if not self._in_control():
            self._pointer.release_all()  # por si Windows no dejó soltar un botón al pausar
        self._pointer.confirm_releases()

    # --- Hilo del modelo ---

    def _on_hand(self, hand: HandObservation | None, captured_at: float) -> None:
        finished = False
        try:
            self._answered_at = self._clock()
            with self._lock:
                fresh = captured_at >= self._activated_at
                if fresh and self._in_control():
                    self._control(hand, captured_at)
                elif fresh and self._calibrating.is_set():
                    self._hand, self._seen = hand, Sighting(self._controller.look(hand), captured_at)
            finished = True
        finally:
            if not finished:
                self._pause(UNEXPECTED)

    def _control(self, hand: HandObservation | None, captured_at: float) -> None:
        self._hand = hand
        position = self._pointer.position()
        if isinstance(position, Ok):
            cursor = CursorReading(position.value, self._pointer.any_button_down())
            command = self._controller.update(hand, cursor, captured_at)
            if self._controller.verdict is CursorVerdict.BLOCKED:
                self._blocked_at = self._clock()
            self._obey(command, captured_at)
            if self._observer is not None:
                self._observer(hand, command, captured_at)
        else:
            self._pause(position.message)

    def _obey(self, command: PointerCommand, captured_at: float) -> None:
        """Mira la pausa antes de cada cosa y al final, por si se acaba de pulsar F8."""
        done: Result[None] = Ok(None)
        if isinstance(command, MoveTo) and self._in_control():
            done = self._pointer.move_to(command.target)
            self.own_ms.append((self._clock() - captured_at) * 1000)
        for action in command.buttons:
            if isinstance(done, Ok) and (self._in_control() or not action.pressed):
                done = self._pointer.button(action)
        if command.extra is not None and isinstance(done, Ok) and self._in_control():
            extra = command.extra
            done = self._pointer.scroll(extra.units) if isinstance(extra, Wheel) else self._pointer.task_view()
        if isinstance(done, Err):
            self._pause(done.message)
        elif not self._in_control():
            self._pointer.release_all()
