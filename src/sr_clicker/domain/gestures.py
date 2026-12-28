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
from typing import TypeAlias

from .geometry import ScreenPx
from .hand import FingerState


class MouseButton(Enum):
    LEFT = auto()
    RIGHT = auto()
    MIDDLE = auto()


class Finger(Enum):
    THUMB = auto()
    MIDDLE = auto()
    PINKY = auto()


class FingerAction(Enum):
    """Lo que puede hacer un dedo al levantarse. @spec REQ-18"""

    LEFT_CLICK = auto()
    DOUBLE_CLICK = auto()
    RIGHT_CLICK = auto()
    MIDDLE_CLICK = auto()

    @property
    def button(self) -> MouseButton:
        return _BUTTONS[self]


_BUTTONS = {
    FingerAction.LEFT_CLICK: MouseButton.LEFT,
    FingerAction.DOUBLE_CLICK: MouseButton.LEFT,
    FingerAction.RIGHT_CLICK: MouseButton.RIGHT,
    FingerAction.MIDDLE_CLICK: MouseButton.MIDDLE,
}
Bindings: TypeAlias = Mapping[Finger, FingerAction | None]
DEFAULT_BINDINGS: Bindings = {
    Finger.THUMB: FingerAction.LEFT_CLICK,
    Finger.MIDDLE: None,
    Finger.PINKY: FingerAction.RIGHT_CLICK,
}


@dataclass(frozen=True, slots=True)
class ButtonAction:
    """`double`: segundo toque seguido, que debe contar como doble clic aunque sea lento."""

    button: MouseButton
    pressed: bool
    double: bool = False


@dataclass(slots=True)
class GestureInterpreter:
    """Un dedo levantado mantiene su botón pulsado, para poder arrastrar.

    - Levantar un dedo desvía el índice, así que se pulsa donde estaba el puntero un cuarto de
      segundo antes (medido en F0.7) y se queda clavado ahí. Solo arrastra si el dedo se aleja
      `drag_px`; si no, cada clic sería un arrastre pequeño.
    - Dos dedos a la vez no pulsan nada: es una mano que se abre.
    - Un dedo sin acción no cuenta para nada: puede quedarse levantado sin estorbar.
    - Un dedo no pulsa hasta haberlo visto bajado: empezar a controlar con el pulgar arriba no
      debe hacer clic. Mientras tanto tampoco estorba al otro.
    - Dos toques cerca y seguidos son un doble clic, y el segundo cae donde el primero. Con la
      mano se tarda más del medio segundo que da Windows, y entre toque y toque el índice se
      mueve: por eso cuenta la distancia al primero y no que el puntero siga clavado.
    """

    bindings: Bindings = field(default_factory=lambda: dict(DEFAULT_BINDINGS))
    press_frames: int = 2
    release_frames: int = 2
    lookback_s: float = 0.25
    drag_px: float = 60.0
    gesture_s: float = 0.4  # subir el dedo mueve el índice: aún no es arrastrar
    lower_s: float = 0.25  # y bajarlo también: aún no es irse a otro sitio
    settle_s: float = 0.7  # quieto tras soltar, para que un doble clic caiga en el mismo sitio
    tap_s: float = 0.8  # más tiempo pulsado no es un toque, y no puede empezar un doble clic
    quick_s: float = 0.5  # tan poco tras soltar, lo que se ha movido es el propio gesto
    double_s: float = 1.0  # de soltar el primero a pulsar el segundo
    double_px: float = 100.0  # lo que puede alejarse el dedo entre los dos
    catch_up_s: float = 0.3  # lo que se movió al empezar a arrastrar se recupera poco a poco
    glitch_frames: int = 2  # dejar de señalar tan poco es un error de detección
    _history: deque[tuple[float, ScreenPx]] = field(default_factory=deque, init=False)
    _locked: set[Finger] = field(default_factory=lambda: set(Finger), init=False)
    _not_pointing: int = field(default=0, init=False)
    _finger: Finger | None = field(default=None, init=False)
    _held: MouseButton | None = field(default=None, init=False)
    _last: FingerAction | None = field(default=None, init=False)
    _resting: set[Finger] = field(default_factory=set, init=False)
    _streak: int = field(default=0, init=False)
    _anchor: ScreenPx | None = field(default=None, init=False)
    _origin: ScreenPx | None = field(default=None, init=False)
    _dragging: bool = field(default=False, init=False)
    _changed_at: float = field(default=-math.inf, init=False)
    _double: bool = field(default=False, init=False)
    _tap: tuple[float, ScreenPx] | None = field(default=None, init=False)  # último toque: cuándo y dónde
    _pressed_at: float = field(default=-math.inf, init=False)
    _drag_at: float = field(default=-math.inf, init=False)
    _start: ScreenPx | None = field(default=None, init=False)

    @property
    def held(self) -> MouseButton | None:
        return self._held

    @property
    def frozen(self) -> bool:
        """El puntero no sigue al dedo tal cual: está clavado o arrastrando."""
        return self._anchor is not None

    @property
    def blocked(self) -> tuple[Finger, ...]:
        """Los dedos levantados que no pulsarán hasta que se bajen."""
        resting = self._resting if self._held is None else set()
        return tuple(finger for finger in Finger if finger in resting)

    def uses(self, finger: Finger) -> bool:
        return self.bindings.get(finger) is not None

    def release_all(self, fingers: FingerState | None = None) -> tuple[ButtonAction, ...]:
        """Al pausar, perder la mano, ceder al ratón o fallar algo. Olvida todo lo demás.

        Si se ven los dedos, los bajados quedan listos para pulsar y un toque recién hecho sigue
        valiendo: la postura se pierde a ratos y no debe estropear un doble clic.
        """
        if self._held is not None or fingers is None:
            self._tap = None
        actions = (ButtonAction(self._held, False),) if self._held else ()
        self._history.clear()
        self._locked = self._raised(fingers) if fingers else set(Finger)
        self._finger = self._held = None
        self._streak, self._not_pointing, self._dragging, self._double = 0, 0, False, False
        self._resting = set()
        self._anchor = self._origin = None
        return actions

    def block(self, finger: Finger) -> None:
        """Ese dedo está haciendo otro gesto: no pulsa hasta que se baje."""
        if self._finger is not finger or self._held is None:
            self._locked.add(finger)

    def interrupt(self, fingers: FingerState) -> None:
        """La mano hace otra cosa que señalar: hay que bajar los dedos antes de pulsar."""
        self._not_pointing += 1
        raised = self._raised(fingers)
        if self._not_pointing > self.glitch_frames or len(raised) >= 2:
            # El dedo que mantiene un botón no se bloquea: parecería bajado y lo soltaría.
            holding = {self._finger} if self._held is not None else set()
            self._locked, self._streak = raised - holding, 0

    def update(
        self, fingers: FingerState, p: ScreenPx, now: float
    ) -> tuple[ScreenPx, tuple[ButtonAction, ...]]:
        """Dónde poner el puntero y qué botones cambiar después de moverlo."""
        self._history.append((now, p))
        while now - self._history[0][0] > 4 * self.lookback_s:
            self._history.popleft()
        self._not_pointing = 0
        raised = self._raised(fingers)
        self._locked &= raised
        self._resting = raised & self._locked
        up = raised - self._locked
        actions: tuple[ButtonAction, ...] = ()
        if self._held is not None:
            actions = self._holding(up, p, now)
        elif len(up) == 1:
            actions = self._raising(next(iter(up)), p, now)
        else:
            self._finger, self._streak = None, 0
        if len(up) >= 2:
            self._locked |= up
        return self._place(p, now), actions

    def _raised(self, fingers: FingerState) -> set[Finger]:
        seen = {Finger.THUMB: fingers.thumb, Finger.MIDDLE: fingers.middle, Finger.PINKY: fingers.pinky}
        return {finger for finger, raised in seen.items() if raised and self.uses(finger)}

    def _raising(self, finger: Finger, p: ScreenPx, now: float) -> tuple[ButtonAction, ...]:
        action = self.bindings.get(finger)
        streak = self._streak + 1 if finger is self._finger else 1
        self._finger, self._streak = finger, streak if action is not None else 0
        actions: tuple[ButtonAction, ...] = ()
        if action is not None and self._streak >= self.press_frames:
            twice = action is FingerAction.DOUBLE_CLICK
            here = self._before(now)
            quick = now - self._changed_at <= self.quick_s
            if self._anchor is not None and (quick or self._near(self._anchor, here)):
                here = self._anchor
            first_at = self._first_tap(here, now) if action is self._last and not twice else None
            self._double = first_at is not None and not self._double  # el tercero empieza otra cuenta
            self._anchor = first_at or here
            self._origin, self._dragging, self._changed_at = p, False, now
            self._start, self._pressed_at = p, now
            self._held, self._last, self._streak = action.button, action, 0
            first = (ButtonAction(action.button, True), ButtonAction(action.button, False)) if twice else ()
            actions = (*first, ButtonAction(action.button, True, self._double))
        return actions

    def _first_tap(self, here: ScreenPx, now: float) -> ScreenPx | None:
        """Dónde fue el toque anterior, si este puede ser el segundo de un doble clic."""
        at = None
        if self._tap is not None and now - self._tap[0] <= self.double_s:
            before = self._tap[1]
            at = before if self._near(before, here) else None
        return at

    def _near(self, a: ScreenPx, b: ScreenPx) -> bool:
        return math.dist((a.x, a.y), (b.x, b.y)) <= self.double_px

    def _holding(self, up: set[Finger], p: ScreenPx, now: float) -> tuple[ButtonAction, ...]:
        self._streak = 0 if self._finger in up else self._streak + 1
        actions: tuple[ButtonAction, ...] = ()
        if len(up) >= 2 or self._streak >= self.release_frames:
            if self._dragging:  # bajar el dedo también desvía el índice
                self._anchor = self._shifted(self._before(now), now)
            tapped = not self._dragging and now - self._pressed_at <= self.tap_s
            self._tap = (now, self._anchor) if tapped and self._anchor is not None else None
            actions = (ButtonAction(self._held, False),) if self._held else ()
            self._origin, self._dragging = p, False
            self._held, self._finger, self._streak = None, None, 0
            self._changed_at = now
        return actions

    def _place(self, p: ScreenPx, now: float) -> ScreenPx:
        waited = now - self._changed_at
        gesture = self.gesture_s if self._held is not None else self.lower_s
        if self._origin is not None and waited <= gesture:
            self._origin = p
        far = self._origin is not None and math.dist((p.x, p.y), (self._origin.x, self._origin.y)) > self.drag_px
        if self._held is not None and far and not self._dragging:
            self._dragging, self._origin, self._drag_at = True, p, now  # arranca desde donde está, sin salto
        elif self._held is None and self._streak == 0 and (far or waited > self.settle_s):
            self._anchor = self._origin = None
        placed = self._anchor or p
        return self._shifted(p, now) if self._dragging else placed

    def _shifted(self, p: ScreenPx, now: float) -> ScreenPx:
        """Arrastrando, el puntero se mueve lo mismo que el dedo desde que pulsó.

        Arranca sin salto: lo recorrido antes de saber que era un arrastre se suma poco a poco.
        """
        a, o, s = self._anchor or p, self._origin or p, self._start or p
        late = min(1.0, (now - self._drag_at) / self.catch_up_s)
        return ScreenPx(
            round(a.x + p.x - o.x + late * (o.x - s.x)), round(a.y + p.y - o.y + late * (o.y - s.y))
        )

    def _before(self, now: float) -> ScreenPx:
        return min(self._history, key=lambda h: abs(h[0] - (now - self.lookback_s)))[1]
