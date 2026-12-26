# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El bucle entero con cámara, modelo, puntero y reloj falsos. @spec RNF-13"""

from __future__ import annotations

import threading
import time

import numpy as np
import pytest

from sr_clicker.application import control_loop as cl
from sr_clicker.application.control_loop import ControlLoop
from sr_clicker.application.ports import Frame
from sr_clicker.domain.control import ControlState, ControlStateMachine
from sr_clicker.domain.geometry import ScreenPx, ScreenSize
from sr_clicker.domain.gestures import ButtonAction, GestureInterpreter, MouseButton
from sr_clicker.domain.pointer import PointerController
from sr_clicker.domain.result import Err, Ok
from sr_clicker.domain.smoothing import PointSmoother

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30
S = ControlState


class FakeSource:
    """Cada imagen es distinta, salvo con `frozen`."""

    def __init__(self, clock) -> None:
        self.clock, self.n = clock, 0
        self.available, self.reads, self.frozen = True, True, False
        self.closed = 0

    def open(self):
        return Ok(None) if self.available else Err("sin cámara")

    def next_frame(self):
        self.n += not self.frozen
        image = np.full((32, 32, 3), self.n % 250, np.uint8)
        return Ok(Frame(image, self.clock())) if self.reads else Err("sin imagen")

    def close(self) -> None:
        self.closed += 1


class FakeTracker:
    """Contesta al momento con `hand`, o nada si está atascado."""

    def __init__(self) -> None:
        self.hand, self.stuck, self.received = None, False, 0
        self.rejects = False

    def start(self, on_hand):
        self.on_hand = on_hand
        return Ok(None)

    def submit(self, frame):
        self.received += 1
        if not self.stuck and not self.rejects:
            self.on_hand(self.hand, frame.captured_at)
        return Err("rechazada") if self.rejects else Ok(None)

    def stop(self) -> None: ...


class FakePointer:
    def __init__(self) -> None:
        self.at, self.path = ScreenPx(960, 540), []
        self.held: set[MouseButton] = set()
        self.pressed = 0
        self.locked = False
        self.confirmed = 0
        self.before_press = lambda: None

    def screen_size(self):
        return Ok(SCREEN)

    def position(self):
        return Err("bloqueado") if self.locked else Ok(self.at)

    def any_button_down(self) -> bool:
        return False

    def move_to(self, p):
        self.at = p
        self.path.append(p)
        return Ok(None)

    def button(self, action: ButtonAction):
        if action.pressed:
            self.before_press()
            self.pressed += 1
        (self.held.add if action.pressed else self.held.discard)(action.button)
        return Ok(None)

    def confirm_releases(self) -> None:
        self.confirmed += 1

    def release_all(self) -> None:
        if not self.locked:
            self.held.clear()


class Rig:
    """Avanza a mano, sin hilos: cada paso es un fotograma y una ronda del vigilante."""

    def __init__(self, hotkey: bool = True) -> None:
        self.now = 100.0
        self.source, self.tracker, self.pointer = FakeSource(lambda: self.now), FakeTracker(), FakePointer()
        controller = PointerController(
            PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=hotkey), gestures=GestureInterpreter()
        )
        self.loop = ControlLoop(
            self.source, self.tracker, self.pointer, controller,
            limits=cl.Limits(retry_s=0), clock=lambda: self.now,
        )
        self.tracker.start(self.loop._on_hand)

    def run(self, hand=None, n: int = 1) -> None:
        self.tracker.hand = hand
        for _ in range(n):
            self.now += FRAME
            self.loop.capture_step()
            self.loop.watch_step()

    @property
    def notice(self) -> str:
        return self.loop.snapshot().notice


@pytest.fixture
def rig(hand) -> Rig:
    """Ya controlando, con la mano quieta."""
    r = Rig()
    r.run(n=5)
    r.loop.toggle()
    r.run(hand(), 10)
    assert r.loop.state is S.TRACKING
    return r


def test_empieza_en_pausa_y_en_pausa_no_usa_el_modelo_ni_mueve(hand) -> None:
    """@spec REQ-06, RNF-06"""
    r = Rig()
    assert r.loop.state is S.PAUSED
    r.run(hand(), 20)
    assert r.loop.state is S.PAUSED and r.tracker.received == 0 and r.pointer.path == []


def test_la_mano_mueve_el_puntero_y_la_pausa_lo_para(rig, hand) -> None:
    """@spec REQ-03, REQ-06"""
    rig.run(hand(0.4), 30)
    assert rig.pointer.at.x > 1200  # en espejo: la izquierda de la imagen es su derecha
    rig.loop.toggle()
    moves = len(rig.pointer.path)
    rig.run(hand(0.6), 30)
    assert len(rig.pointer.path) == moves
    assert rig.loop.snapshot().hand is None


def test_sin_tecla_de_pausa_no_se_activa(hand) -> None:
    """@spec REQ-06"""
    r = Rig(hotkey=False)
    r.run(n=3)
    r.loop.toggle()
    r.run(hand(), 10)
    assert r.loop.state is S.PAUSED and r.notice == cl.NO_HOTKEY and r.pointer.path == []


def test_no_se_activa_antes_de_ver_la_camara() -> None:
    r = Rig()
    r.loop.toggle()
    assert r.loop.state is S.PAUSED and r.notice == cl.OPENING
    r.run(n=2)
    assert r.notice == ""


@pytest.mark.parametrize("how", ["congelada", "sin imagen"])
def test_camara_perdida_para_suelta_y_se_recupera_sin_reiniciar(rig, hand, how) -> None:
    """@spec REQ-01, RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held
    rig.source.frozen, rig.source.reads = how == "congelada", how == "congelada"
    rig.run(hand(thumb=0.9), 12)
    assert rig.loop.state is S.TRACKING  # menos de 500 ms
    rig.run(hand(thumb=0.9), 6)
    assert rig.loop.state is S.FAILED and rig.notice and not rig.pointer.held
    rig.loop.toggle()
    assert rig.loop.state is S.FAILED
    rig.source.frozen, rig.source.reads = False, True
    rig.run(hand(), 14)
    assert rig.loop.state is S.PAUSED and rig.notice == cl.RECOVERED  # nunca controla solo
    rig.now += 1
    rig.run(n=1)
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING and rig.notice == ""


def test_una_imagen_suelta_no_es_recuperarse(rig) -> None:
    """Iriun puede mostrar un cartel fijo de «desconectado». @spec REQ-01"""
    rig.source.frozen = True
    rig.run(n=20)
    rig.source.n += 1
    rig.run(n=30)
    assert rig.loop.state is S.FAILED


def test_si_la_camara_no_abre_lo_dice_y_lo_reintenta(hand) -> None:
    """@spec REQ-01"""
    r = Rig()
    r.source.available = False
    r.run(n=3)
    assert r.loop.state is S.FAILED and r.notice == "sin cámara"
    r.source.available = True
    r.run(n=15)
    assert r.loop.state is S.PAUSED


def test_lectura_bloqueada_la_detecta_el_vigilante(rig, hand) -> None:
    """El hilo de captura no vuelve de `read()`. @spec REQ-01, RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.now += 0.6
    rig.loop.watch_step()
    assert rig.loop.state is S.FAILED and not rig.pointer.held


def test_modelo_atascado_acaba_en_pausa(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.tracker.stuck = True
    rig.run(hand(), 60)
    assert rig.loop.state is S.PAUSED and rig.notice == cl.MODEL_SILENT and not rig.pointer.held
    rig.tracker.stuck = False
    paused_at = rig.now
    while rig.now - paused_at < 1:
        rig.run(hand())
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_modelo_que_rechaza_la_imagen_acaba_en_pausa(rig) -> None:
    rig.tracker.rejects = True
    rig.run()
    assert rig.loop.state is S.PAUSED and rig.notice == "rechazada"


def test_pantalla_bloqueada_pausa_y_suelta_en_cuanto_se_puede(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.pointer.locked = True
    rig.run(hand(thumb=0.9), 3)
    assert rig.loop.state is S.PAUSED and rig.notice == "bloqueado" and rig.pointer.held
    rig.pointer.locked = False
    rig.run()
    assert not rig.pointer.held


def test_pausar_justo_al_pulsar_no_deja_el_boton_abajo(rig, hand) -> None:
    """F8 llega entre la comprobación y la pulsación. @spec REQ-06, REQ-15"""
    rig.pointer.before_press = rig.loop.toggle
    rig.run(hand(thumb=0.9), 3)
    assert rig.pointer.pressed == 1 and not rig.pointer.held
    assert rig.loop.state is S.PAUSED


def test_respuestas_de_antes_de_activar_no_cuentan(rig, hand) -> None:
    """El modelo contesta tarde a un fotograma de antes de la pausa."""
    old = rig.now
    rig.loop.toggle()
    rig.now += 0.2
    rig.loop.toggle()
    moves = len(rig.pointer.path)
    for i in range(5):
        rig.tracker.on_hand(hand(0.3), old - i * FRAME)
    assert len(rig.pointer.path) == moves


def test_error_inesperado_al_calcular_pausa(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.loop._observer = lambda *_: 1 / 0
    with pytest.raises(ZeroDivisionError):
        rig.run(hand())
    assert rig.loop.state is S.PAUSED and rig.notice == cl.UNEXPECTED and not rig.pointer.held


@pytest.mark.parametrize("how", ["cámara", "modelo"])
def test_f8_justo_tras_pararse_solo_no_activa(rig, hand, how) -> None:
    """El usuario ve algo raro y pulsa F8 para pausar. @spec REQ-06, RNF-09"""
    if how == "cámara":
        rig.source.frozen = True
        rig.run(n=17)
        rig.source.frozen = False
        rig.run(n=12)
    else:
        rig.tracker.stuck = True
        while rig.loop.state is S.TRACKING:
            rig.run()
        rig.tracker.stuck = False
    notice = rig.notice
    rig.loop.toggle()
    assert rig.loop.state is S.PAUSED and rig.notice == notice != ""
    for _ in range(31):
        rig.run(hand())
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_pausar_y_activar_a_mano_no_espera(rig, hand) -> None:
    rig.loop.toggle()
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_imagen_congelada_que_solo_revive_al_reabrir(rig) -> None:
    """@spec REQ-01"""
    rig.source.frozen = True
    opened = rig.source.open

    def reopen():
        rig.source.frozen = False
        return opened()

    rig.source.open = reopen
    rig.run(n=30 * 10)
    assert rig.source.closed == 1 and rig.loop.state is S.PAUSED


def test_camara_perdida_mientras_se_activa_conserva_el_aviso(rig) -> None:
    """@spec REQ-01"""
    rig.loop.toggle()
    rig.loop._lose_camera(cl.FROZEN)
    rig.loop._activate()
    assert rig.loop.state is S.FAILED and rig.notice == cl.FROZEN and not rig.loop._active.is_set()


def test_el_vigilante_no_anula_una_activacion_a_la_vez(rig) -> None:
    """F8 llega mientras el vigilante mira si está en pausa. @spec REQ-06"""
    rig.loop.toggle()
    rig.pointer.release_all = lambda: rig.loop._active.is_set() or rig.loop._activate()
    rig.loop.watch_step()
    assert rig.loop.state is S.SEARCHING


def test_siempre_se_comprueba_que_windows_ha_soltado(rig, hand) -> None:
    """También mientras se controla. @spec REQ-15, R6"""
    before = rig.pointer.confirmed
    rig.run(hand(), 5)
    assert rig.pointer.confirmed == before + 5


def test_cerrar_no_se_cuelga_con_el_modelo_atascado(rig) -> None:
    """@spec RNF-09"""
    stuck = threading.Event()
    rig.tracker.stop = lambda: stuck.wait(30)
    start = time.perf_counter()
    rig.loop.stop()
    assert time.perf_counter() - start < 5
    stuck.set()


def test_quitar_los_clics_suelta(rig, hand) -> None:
    """@spec REQ-15"""
    rig.run(hand(thumb=0.9), 5)
    rig.loop.set_clicks(False)
    assert not rig.pointer.held and not rig.loop.snapshot().clicks_enabled


def test_con_hilos_de_verdad_f8_no_espera_al_modelo_atascado(hand) -> None:
    """El hilo del modelo tiene el cerrojo y no lo suelta. @spec REQ-06, RNF-09"""
    source, tracker, pointer = FakeSource(time.perf_counter), FakeTracker(), FakePointer()
    read = source.next_frame
    source.next_frame = lambda: (time.sleep(0.005), read())[1]
    controller = PointerController(
        PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=True), gestures=GestureInterpreter()
    )
    loop = ControlLoop(source, tracker, pointer, controller)
    assert isinstance(loop.start(), Ok)
    time.sleep(0.2)
    tracker.hand = hand()
    loop.toggle()
    time.sleep(0.3)
    assert loop.state is S.TRACKING and pointer.path
    pointer.held.add(MouseButton.LEFT)
    free, taken = threading.Event(), threading.Event()

    def hog() -> None:
        with loop._lock:
            taken.set()
            free.wait(5)

    threading.Thread(target=hog, daemon=True).start()
    assert taken.wait(1)
    start = time.perf_counter()
    loop.toggle()
    assert time.perf_counter() - start < 0.1  # REQ-06
    assert loop.state is S.PAUSED and not pointer.held
    free.set()
    loop.stop()
    assert source.closed == 1
