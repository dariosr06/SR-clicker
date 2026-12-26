# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""De dedos levantados a botones del ratón. @spec REQ-15, REQ-18"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum, auto

from .geometry import ScreenPx
from .hand import FingerState


class MouseButton(Enum):
    LEFT = auto()
    RIGHT = auto()


class Finger(Enum):
    THUMB = auto()
    PINKY = auto()


@dataclass(frozen=True, slots=True)
class ButtonAction:
    button: MouseButton
    pressed: bool


@dataclass(slots=True)
class GestureInterpreter:
    """Un dedo levantado mantiene su botón pulsado, para poder arrastrar.

    - Levantar un dedo desvía el índice, así que se pulsa donde estaba el puntero un cuarto de
      segundo antes (medido en F0.7) y se queda clavado ahí. Solo arrastra si el dedo se aleja
      `drag_px`; si no, cada clic sería un arrastre pequeño.
    - Los dos dedos a la vez no pulsan nada: es una mano que se abre.
    - Hasta no ver los dos dedos bajados no pulsa: empezar a controlar con el pulgar arriba no
      debe hacer clic.
    """

    bindings: Mapping[Finger, MouseButton | None] = field(
        default_factory=lambda: {Finger.THUMB: MouseButton.LEFT, Finger.PINKY: MouseButton.RIGHT}
    )
    press_frames: int = 3
    release_frames: int = 2
    lookback_s: float = 0.25
    drag_px: float = 60.0
    settle_s: float = 0.6  # quieto tras soltar, para que un doble clic caiga en el mismo sitio
    _history: deque[tuple[float, ScreenPx]] = field(default_factory=deque, init=False)
    _locked: bool = field(default=True, init=False)
    _finger: Finger | None = field(default=None, init=False)
    _held: MouseButton | None = field(default=None, init=False)
    _streak: int = field(default=0, init=False)
    _anchor: ScreenPx | None = field(default=None, init=False)
    _origin: ScreenPx | None = field(default=None, init=False)
    _dragging: bool = field(default=False, init=False)
    _free_at: float = field(default=math.inf, init=False)

    @property
    def held(self) -> MouseButton | None:
        return self._held

    @property
    def frozen(self) -> bool:
        """El puntero no sigue al dedo tal cual: está clavado o arrastrando."""
        return self._anchor is not None

    def release_all(self) -> tuple[ButtonAction, ...]:
        """Al pausar, perder la mano, ceder al ratón o fallar algo. Olvida todo lo demás."""
        actions = (ButtonAction(self._held, False),) if self._held else ()
        self._history.clear()
        self._locked, self._finger, self._held = True, None, None
        self._streak, self._dragging = 0, False
        self._anchor = self._origin = None
        return actions

    def interrupt(self) -> None:
        """La mano ha hecho otra cosa que señalar: hay que bajar los dedos antes de pulsar."""
        self._locked, self._streak = True, 0

    def update(
        self, fingers: FingerState, p: ScreenPx, now: float
    ) -> tuple[ScreenPx, tuple[ButtonAction, ...]]:
        """Dónde poner el puntero y qué botones cambiar después de moverlo."""
        self._history.append((now, p))
        while now - self._history[0][0] > 4 * self.lookback_s:
            self._history.popleft()
        up = [f for f, raised in ((Finger.THUMB, fingers.thumb), (Finger.PINKY, fingers.pinky)) if raised]
        actions: tuple[ButtonAction, ...] = ()
        if self._held is not None:
            actions = self._holding(up, p, now)
        elif len(up) == 1 and not self._locked:
            actions = self._raising(up[0], p, now)
        else:
            self._finger, self._streak = None, 0
        if len(up) == 2:
            self._locked = True
        elif not up:
            self._locked = False
        return self._place(p, now), actions

    def _raising(self, finger: Finger, p: ScreenPx, now: float) -> tuple[ButtonAction, ...]:
        self._streak = self._streak + 1 if finger is self._finger else 1
        self._finger = finger
        button = self.bindings.get(finger)
        actions: tuple[ButtonAction, ...] = ()
        if button is not None and self._streak >= self.press_frames:
            if self._anchor is None:
                self._anchor = self._before(now)
            self._origin, self._dragging, self._free_at = p, False, math.inf
            self._held, self._streak = button, 0
            actions = (ButtonAction(button, True),)
        return actions

    def _holding(self, up: list[Finger], p: ScreenPx, now: float) -> tuple[ButtonAction, ...]:
        self._streak = 0 if self._finger in up else self._streak + 1
        actions: tuple[ButtonAction, ...] = ()
        if len(up) == 2 or self._streak >= self.release_frames:
            if self._dragging:  # bajar el dedo también desvía el índice
                self._anchor = self._shifted(self._before(now))
            actions = (ButtonAction(self._held, False),) if self._held else ()
            self._origin, self._dragging = p, False
            self._held, self._finger, self._streak = None, None, 0
            self._free_at = now + self.settle_s
        return actions

    def _place(self, p: ScreenPx, now: float) -> ScreenPx:
        far = self._origin is not None and math.dist((p.x, p.y), (self._origin.x, self._origin.y)) > self.drag_px
        if self._held is not None and far and not self._dragging:
            self._dragging, self._origin = True, p  # arranca desde donde está, sin salto
        elif self._held is None and (far or now >= self._free_at):
            self._anchor = self._origin = None
        placed = self._anchor or p
        return self._shifted(p) if self._dragging else placed

    def _shifted(self, p: ScreenPx) -> ScreenPx:
        """Arrastrando, el puntero se mueve lo mismo que el dedo desde que empezó."""
        a, o = self._anchor or p, self._origin or p
        return ScreenPx(a.x + p.x - o.x, a.y + p.y - o.y)

    def _before(self, now: float) -> ScreenPx:
        return min(self._history, key=lambda h: abs(h[0] - (now - self.lookback_s)))[1]
