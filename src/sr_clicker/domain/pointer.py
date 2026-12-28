# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Reúne el dominio: entra una mano y sale una orden. @spec REQ-03"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field, replace
from typing import TypeAlias

from .control import (
    ControlEvent,
    ControlState,
    ControlStateMachine,
    CursorArbiter,
    CursorReading,
    CursorVerdict,
    HandPresence,
)
from .geometry import ImagePoint, ScreenNorm, ScreenPx, ScreenSize
from .gestures import ButtonAction, Finger, GestureInterpreter
from .hand import FingerReader, FingerState, HandObservation
from .mapping import PointerMapper, ZoneMapper
from .poses import Extra, FistScroller, RockSwitch, Shortcut, Wheel
from .smoothing import NOMINAL_FPS, PointSmoother, Reacquisition


@dataclass(frozen=True, slots=True)
class Hold:
    """No mover el puntero."""

    buttons: tuple[ButtonAction, ...] = ()
    extra: Extra | None = None


@dataclass(frozen=True, slots=True)
class MoveTo:
    """Mover y, después, cambiar los botones que se indiquen."""

    target: ScreenPx
    buttons: tuple[ButtonAction, ...] = ()
    extra: Extra | None = None


PointerCommand: TypeAlias = Hold | MoveTo


@dataclass(slots=True)
class PointerController:
    """No es seguro entre hilos: quien lo use debe llamarlo con un cerrojo.

    Orden del cálculo: índice, mapeo con límites, filtro y holgura, transición y píxeles.
    """

    smoother: PointSmoother
    machine: ControlStateMachine = field(default_factory=ControlStateMachine)
    mapper: PointerMapper = field(default_factory=ZoneMapper)
    arbiter: CursorArbiter = field(default_factory=CursorArbiter)
    presence: HandPresence = field(default_factory=HandPresence)
    fingers: FingerReader = field(default_factory=FingerReader)
    reacquisition: Reacquisition = field(default_factory=Reacquisition)
    gestures: GestureInterpreter | None = None  # sin él no hay clics
    scroller: FistScroller | None = None
    rock: RockSwitch | None = None
    rewind_s: float = 0.25  # al cerrar el puño, el índice baja y arrastra el puntero
    verdict: CursorVerdict = field(default=CursorVerdict.OURS, init=False)
    _last_target: ScreenPx | None = field(default=None, init=False)
    _raised: FingerState | None = field(default=None, init=False)
    _trail: deque[tuple[float, ScreenPx]] = field(default_factory=deque, init=False)

    @property
    def screen(self) -> ScreenSize:
        return self.smoother.screen

    @property
    def state(self) -> ControlState:
        return self.machine.state

    @property
    def raised(self) -> FingerState | None:
        """Los dedos levantados en el último fotograma."""
        return self._raised

    def handle(self, event: ControlEvent) -> ControlState:
        """Órdenes de fuera: activar, pausar, calibrar o avisar de un fallo.

        Quien la llame debe soltar después los botones que tuviera pulsados. @spec REQ-15
        """
        was_active = self.state.active
        state = self.machine.on_event(event)
        if state.active != was_active or state is ControlState.CALIBRATING:
            self._forget()
        return state

    def update(
        self, hand: HandObservation | None, cursor: CursorReading, now: float
    ) -> PointerCommand:
        """Un fotograma. `now` es el instante en que se capturó. @spec REQ-05, REQ-07, REQ-12"""
        if not self.state.active:
            return Hold()
        before = self.state
        target = self._target(hand)
        self._judge_mouse(cursor, now)
        shortcut = self._rock(hand, now)
        event = self.presence.update(target is not None, now)
        if event is not None:
            self.machine.on_event(event)
        if event is ControlEvent.HAND_LOST and target is None:
            self.fingers.reset()
        command: PointerCommand = Hold()
        if self.state is ControlState.TRACKING and target is not None:
            command = self._move(target, cursor, now, before is not ControlState.TRACKING)
        elif self.state is not ControlState.TRACKING and self.gestures is not None:
            command = Hold(self.gestures.release_all(self._raised))
        elif self._raised is not None and self.gestures is not None:
            self.gestures.interrupt(self._raised)
        if shortcut is not None:
            command = replace(command, extra=shortcut)
        elif target is None and not command.buttons:  # primero soltar donde está; luego, moverse
            command = self._scroll(command, hand, cursor, now)
        elif self.scroller is not None and self.state is ControlState.TRACKING:
            self.scroller.reset()
        elif self.scroller is not None:
            self.scroller.update(None, now)  # aún puede ser un índice mal leído
        return command

    def _rock(self, hand: HandObservation | None, now: float) -> Shortcut | None:
        """Antes que los clics: los dedos de este gesto no deben pulsar. @spec REQ-20"""
        shortcut = None
        if self.rock is not None:
            pressing = self.gestures is not None and self.gestures.held is not None
            fired = self.rock.update(self._raised, hand, now, pressing)
            # Con el ratón al mando se sigue mirando, para no tomar por nuevo un gesto de antes.
            if fired and self.state is not ControlState.YIELDED_TO_MOUSE:
                shortcut = Shortcut.TASK_VIEW
            if self.rock.claims and self.gestures is not None:
                for finger in Finger:
                    self.gestures.block(finger)
        return shortcut

    def _scroll(
        self, command: PointerCommand, hand: HandObservation | None, cursor: CursorReading, now: float
    ) -> PointerCommand:
        """La rueda actúa donde está el puntero: al empezar vuelve adonde apuntaba. @spec REQ-19"""
        if self.scroller is not None and self.state is ControlState.YIELDED_TO_MOUSE:
            self.scroller.reset()
            self._trail.clear()
        elif self.scroller is not None:
            was_active = self.scroller.active
            units = self.scroller.update(hand if self._raised is not None else None, now)
            if self.scroller.active and not was_active and self._trail and now - self._trail[-1][0] < 1.0:
                aim = self._trail[-1][0] - self.rewind_s
                self._last_target = min(self._trail, key=lambda seen: abs(seen[0] - aim))[1]
                self.arbiter.note_request(cursor.position, self._last_target)
                command = MoveTo(self._last_target, command.buttons)
            elif units:
                command = replace(command, extra=Wheel(units))
        return command

    def _forget(self) -> None:
        """Al activar, nada de lo anterior debe influir."""
        self.smoother.reset()
        self.arbiter.reset()
        self.presence.reset()
        self.fingers.reset()
        self.verdict = CursorVerdict.OURS
        self._trail.clear()
        for gesture in (self.scroller, self.rock):
            if gesture is not None:
                gesture.reset()
        if self.gestures is not None:
            self.gestures.release_all()

    def look(self, hand: HandObservation | None) -> ImagePoint | None:
        """Dónde está la punta del índice, si la mano está señalando. No mueve nada."""
        usable = hand is not None and hand.is_finite()
        middle_free = self.gestures is not None and self.gestures.uses(Finger.MIDDLE)
        self._raised = self.fingers.read(hand, middle_free) if hand is not None and usable else None
        pointing = self._raised is not None and self._raised.is_pointing(middle_free)
        return hand.index_tip() if hand is not None and pointing else None

    def _target(self, hand: HandObservation | None) -> ScreenNorm | None:
        tip = self.look(hand)
        return self.mapper.map(tip) if tip is not None else None

    def _judge_mouse(self, cursor: CursorReading, now: float) -> None:
        self.verdict = self.arbiter.judge(cursor, now)
        if self.verdict is CursorVerdict.MOVED_BY_MOUSE:
            self.machine.on_event(ControlEvent.MOUSE_USED)
        elif self.arbiter.mouse_idle(now):
            self.machine.on_event(ControlEvent.MOUSE_IDLE)

    def _move(
        self, target: ScreenNorm, cursor: CursorReading, now: float, starting: bool
    ) -> PointerCommand:
        blocked = self.verdict is CursorVerdict.BLOCKED
        if starting:
            self.smoother.reset()
            self._last_target = None
        smooth = self.smoother.filter(target, now)
        if starting or blocked:
            # Bloqueado, la transición se reinicia en cada fotograma, ya empezada para seguir
            # probando: cuando Windows vuelva a dejar mover, el puntero no saltará.
            current = ScreenNorm.from_px(cursor.position, self.screen)
            since = now - 1 / NOMINAL_FPS if blocked else now
            self.reacquisition.begin(current, smooth, since)
        pixel = self.reacquisition.apply(smooth, now).to_px(self.screen)
        buttons: tuple[ButtonAction, ...] = ()
        if self.gestures is not None and self._raised is not None:
            was_frozen = self.gestures.frozen
            pixel, buttons = self.gestures.update(self._raised, pixel, now)
            pixel = self.screen.inside(pixel)
            if was_frozen and not self.gestures.frozen:
                pixel = self._last_target or cursor.position
                self.reacquisition.begin(ScreenNorm.from_px(pixel, self.screen), smooth, now)
        self._trail.append((now, pixel))
        while now - self._trail[0][0] > 4 * self.rewind_s:
            self._trail.popleft()
        # Repetir el mismo píxel devolvería a su sitio un ratón que se mueve despacio y nunca
        # se notaría que lo están usando.
        command: PointerCommand = Hold(buttons)
        if blocked or pixel != self._last_target:
            self.arbiter.note_request(cursor.position, pixel)
            self._last_target = pixel
            command = MoveTo(pixel, buttons)
        return command
