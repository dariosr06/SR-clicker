# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Quién manda en el puntero en cada momento. @spec REQ-05, REQ-06, REQ-07"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum, auto

from .geometry import ScreenPx


class ControlState(Enum):
    PAUSED = auto()
    SEARCHING = auto()
    TRACKING = auto()
    YIELDED_TO_MOUSE = auto()
    CALIBRATING = auto()
    FAILED = auto()

    @property
    def active(self) -> bool:
        return self in _ACTIVE


class ControlEvent(Enum):
    ACTIVATE = auto()
    PAUSE = auto()
    HAND_READY = auto()
    HAND_LOST = auto()
    MOUSE_USED = auto()
    MOUSE_IDLE = auto()
    CALIBRATE = auto()
    FAILURE = auto()
    RECOVERED = auto()


_S, _E = ControlState, ControlEvent
_ACTIVE = frozenset({_S.SEARCHING, _S.TRACKING, _S.YIELDED_TO_MOUSE})
# Lo que no está aquí no cambia nada. Todo error acaba en pausa, nunca controlando.
_TRANSITIONS: dict[tuple[ControlState, ControlEvent], ControlState] = {
    (_S.PAUSED, _E.ACTIVATE): _S.SEARCHING,
    (_S.PAUSED, _E.CALIBRATE): _S.CALIBRATING,
    (_S.CALIBRATING, _E.PAUSE): _S.PAUSED,
    (_S.SEARCHING, _E.HAND_READY): _S.TRACKING,
    (_S.TRACKING, _E.HAND_LOST): _S.SEARCHING,
    (_S.SEARCHING, _E.MOUSE_USED): _S.YIELDED_TO_MOUSE,
    (_S.TRACKING, _E.MOUSE_USED): _S.YIELDED_TO_MOUSE,
    (_S.YIELDED_TO_MOUSE, _E.MOUSE_IDLE): _S.SEARCHING,
    (_S.FAILED, _E.RECOVERED): _S.PAUSED,
    **{(state, _E.PAUSE): _S.PAUSED for state in _ACTIVE},
    **{(state, _E.FAILURE): _S.FAILED for state in _S},
}


@dataclass(slots=True)
class ControlStateMachine:
    """Arranca en pausa. Sin tecla de pausa registrada no se puede activar. @spec REQ-06, RNF-09"""

    hotkey_ready: bool = False
    state: ControlState = field(default=ControlState.PAUSED, init=False)

    def on_event(self, event: ControlEvent) -> ControlState:
        allowed = event is not ControlEvent.ACTIVATE or self.hotkey_ready
        if allowed:
            self.state = _TRANSITIONS.get((self.state, event), self.state)
        return self.state


@dataclass(slots=True)
class HandPresence:
    """Exige unos fotogramas seguidos para empezar y perdona pérdidas breves. @spec REQ-05"""

    frames_to_start: int = 3
    grace_s: float = 0.15
    _streak: int = field(default=0, init=False)
    _last_valid: float = field(default=-math.inf, init=False)

    def reset(self) -> None:
        self._streak = 0
        self._last_valid = -math.inf

    def update(self, valid: bool, now: float) -> ControlEvent | None:
        """`valid` es que hay una mano señalando a un punto que se puede calcular."""
        lost = now - self._last_valid > self.grace_s
        self._streak = (0 if lost else self._streak) + 1 if valid else 0
        if valid:
            self._last_valid = now
        event = None
        if lost:
            event = ControlEvent.HAND_LOST
        elif self._streak >= self.frames_to_start:
            event = ControlEvent.HAND_READY
        return event


@dataclass(frozen=True, slots=True)
class CursorReading:
    """Puntero de Windows justo antes de moverlo."""

    position: ScreenPx
    button_down: bool = False


class CursorVerdict(Enum):
    OURS = auto()
    MOVED_BY_MOUSE = auto()
    BLOCKED = auto()


@dataclass(slots=True)
class CursorArbiter:
    """Compara dónde se pidió el puntero con dónde está. @spec REQ-07

    Si sigue donde estaba antes de pedirlo, Windows ignoró el movimiento, como ocurre sobre una
    ventana de administrador: no es el ratón. La tolerancia cubre el redondeo de Windows.

    Un botón pulsado también cuenta como usar el ratón. Cuando haya clics propios (v0.2) habrá
    que descontarlos aquí, o el programa se cedería el control a sí mismo.
    """

    tolerance_px: int = 3
    idle_s: float = 1.0
    _requested: ScreenPx | None = field(default=None, init=False)
    _earlier: ScreenPx | None = field(default=None, init=False)
    _previous: ScreenPx | None = field(default=None, init=False)
    _anchor: ScreenPx | None = field(default=None, init=False)
    _last_use: float = field(default=-math.inf, init=False)

    def reset(self) -> None:
        self._requested = self._earlier = self._previous = self._anchor = None
        self._last_use = -math.inf

    def note_request(self, before: ScreenPx, requested: ScreenPx) -> None:
        """Si aún hay una petición sin cumplir, se recuerda y el origen no se renueva."""
        if self._requested is None:
            self._previous = before
        else:
            self._earlier = self._requested
        self._requested = requested

    def judge(self, cursor: CursorReading, now: float) -> CursorVerdict:
        """Se llama en cada fotograma, también mientras manda el ratón."""
        position = cursor.position
        verdict = CursorVerdict.OURS
        if cursor.button_down:
            verdict = CursorVerdict.MOVED_BY_MOUSE
            self._settle(position)
        elif self._requested is None:
            # El ancla no avanza: así un ratón muy despacio acaba superando la tolerancia.
            if self._anchor is None or not self._near(self._anchor, position):
                moved = self._anchor is not None
                verdict = CursorVerdict.MOVED_BY_MOUSE if moved else verdict
                self._settle(position)
        elif self._near(self._requested, position):
            self._settle(position)
        elif self._near(self._previous, position):
            verdict = CursorVerdict.BLOCKED
        elif self._near(self._earlier, position):
            # Windows va una petición por detrás: la última sigue pendiente.
            self._previous, self._earlier = position, None
        else:
            verdict = CursorVerdict.MOVED_BY_MOUSE
            self._settle(position)
        if verdict is CursorVerdict.MOVED_BY_MOUSE:
            self._last_use = now
        return verdict

    def _settle(self, position: ScreenPx) -> None:
        self._anchor = position
        self._requested = self._earlier = self._previous = None

    def mouse_idle(self, now: float) -> bool:
        return now - self._last_use >= self.idle_s

    def _near(self, a: ScreenPx | None, b: ScreenPx) -> bool:
        return a is not None and max(abs(a.x - b.x), abs(a.y - b.y)) <= self.tolerance_px
