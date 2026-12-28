# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Gestos de la mano entera: desplazar con el puño y abrir la vista de tareas. @spec REQ-19, REQ-20"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TypeAlias

from .geometry import ImagePoint
from .hand import INDEX, MIDDLE, MIDDLE_MCP, PINKY_MCP, PINKY_TIP, RING, WRIST, FingerState, HandObservation

NOTCH = 120  # lo que Windows llama un paso de rueda
_KNUCKLES = (WRIST, 5, MIDDLE_MCP, 13, PINKY_MCP)
_ASPECT = 16 / 9  # la cámara se pide a 1280×720; solo afecta a un puño muy inclinado


class Shortcut(Enum):
    TASK_VIEW = auto()


@dataclass(frozen=True, slots=True)
class Wheel:
    """Giro de rueda en unidades de Windows: positivo, hacia arriba."""

    units: int


Extra: TypeAlias = Wheel | Shortcut


def is_fist(hand: HandObservation, holding: bool = False) -> bool:
    """Los cinco dedos recogidos y la palma hacia la cámara. Ya cerrado, perdona más.

    En la foto de MediaPipe los dedos se quedan en 34-54°. El pulgar levantado no es un puño.
    """
    bend, pinky, palm = (110, 1.2, 0.3) if holding else (90, 1.1, 0.5)
    return (
        all(hand.straightness(finger) < bend for finger in (INDEX, MIDDLE, RING))
        and hand.ratio(PINKY_TIP, WRIST, PINKY_MCP, WRIST) < pinky
        and hand.thumb_gap() < 0.6
        and hand.palm_to_camera() > palm
    )


@dataclass(slots=True)
class FistScroller:
    """Como el botón central del ratón: donde se cierra el puño es el origen, y cuanto más se aleja
    de él, más rápido se desplaza. Las distancias son en palmas: da igual lo cerca que esté la mano.
    @spec REQ-19"""

    grip_s: float = 0.2  # cerrar la mano de paso no es desplazar
    grace_s: float = 0.2  # un fallo de detección no lo corta
    dead: float = 0.25  # cerca del origen no se mueve
    gain: float = 12.0  # pasos de rueda por segundo a una palma de la zona quieta
    power: float = 1.3  # despacio cerca y deprisa lejos
    top: float = 20.0
    step: int = 30  # cuartos de paso: suave sin mandar cientos de avisos
    _since: float | None = field(default=None, init=False)
    _seen: float = field(default=-math.inf, init=False)
    _origin: float | None = field(default=None, init=False)
    _palm: float = field(default=1.0, init=False)
    _at: float = field(default=0.0, init=False)
    _owed: float = field(default=0.0, init=False)

    @property
    def active(self) -> bool:
        return self._origin is not None

    def reset(self) -> None:
        self._since = self._origin = None
        self._owed = 0.0

    def update(self, hand: HandObservation | None, now: float) -> int:
        """Cuánto girar la rueda en este fotograma."""
        units = 0
        if hand is not None and is_fist(hand, self._since is not None):
            self._since = now if self._since is None else self._since
            self._seen = now
            height = sum(hand.landmarks[k].y for k in _KNUCKLES) / len(_KNUCKLES)
            if self._origin is not None:
                units = self._turn((self._origin - height) / self._palm, now - self._at)
            elif now - self._since >= self.grip_s:
                a, b = hand.landmarks[WRIST], hand.landmarks[MIDDLE_MCP]
                self._origin = height
                self._palm = max(0.02, math.hypot((a.x - b.x) * _ASPECT, a.y - b.y))
            self._at = now
        elif now - self._seen > self.grace_s:
            self.reset()
        return units

    def _turn(self, palms: float, elapsed: float) -> int:
        """`palms` positivo es el puño por encima del origen."""
        far = max(0.0, abs(palms) - self.dead)
        speed = min(self.top, self.gain * far**self.power)
        if far == 0.0:
            self._owed = 0.0
        self._owed += math.copysign(speed * NOTCH * min(elapsed, 0.1), palms)
        units = math.trunc(self._owed / self.step) * self.step
        self._owed -= units
        return units


@dataclass(slots=True)
class RockSwitch:
    """Índice y meñique arriba enseñando el dorso de la mano: una pulsación por gesto. @spec REQ-20

    Con la palma sería la misma postura que el clic del meñique. Para saber que la mano se ha girado
    se compara con cómo está al señalar: al ver el dorso, el modelo puede confundir la mano izquierda
    con la derecha, y eso no cambia hacia dónde han girado los nudillos.
    """

    away_s: float = 0.25  # menos tiempo sin la postura es un fallo de detección
    lost_s: float = 1.0  # sin ver la mano no se sabe si la ha soltado: hace falta más
    hold_s: float = 0.3
    learn_s: float = 0.5  # señalando así de seguido, es su forma de señalar
    unlearn_s: float = 3.0  # con el dorso también se señala un momento: para cambiar hace falta más
    clear: float = 0.5  # la mano, bastante de frente: hace falta para lanzarlo
    jump: float = 0.25  # si la muñeca salta más de un fotograma a otro, es la otra mano
    edge: float = 0.25  # por debajo está de canto y no se sabe de qué lado
    _usual: int = field(default=0, init=False)  # hacia dónde miran los nudillos al señalar
    _other: float | None = field(default=None, init=False)  # desde cuándo señala del otro lado
    _off: float | None = field(default=None, init=False)
    _held: float | None = field(default=None, init=False)
    _wrist: ImagePoint | None = field(default=None, init=False)
    _blind: bool = field(default=True, init=False)  # en el fotograma anterior no se veía la mano
    _back: bool = field(default=False, init=False)
    _done: bool = field(default=True, init=False)  # al empezar, los dedos pueden estar ya arriba
    _claims: bool = field(default=False, init=False)

    @property
    def claims(self) -> bool:
        """Los dedos levantados son de este gesto, no un clic."""
        return self._claims

    @property
    def back(self) -> bool:
        """Se ve el dorso, sea cual sea la postura."""
        return self._back

    def reset(self) -> None:
        self._other = self._off = self._held = self._wrist = None
        self._usual, self._done, self._claims, self._blind, self._back = 0, True, False, True, False

    def update(
        self, fingers: FingerState | None, hand: HandObservation | None, now: float, pressing: bool = False
    ) -> bool:
        """True una sola vez, cuando el gesto se ha mantenido lo suficiente.

        `pressing`: hay un botón pulsado, así que los dedos están haciendo clic.
        """
        self._notice_swap(hand)
        turn = hand.facing() if hand is not None and fingers is not None else 0.0
        side = 0 if abs(turn) < self.edge else (1 if turn > 0 else -1)
        clear = abs(turn) >= self.clear
        pointing = fingers is not None and fingers.index and not fingers.middle and not fingers.ring
        up = fingers is not None and pointing and fingers.pinky
        if pointing and not up:
            self._learn(side if clear else 0, now)
        else:
            self._other = None
        self._back = hand is not None and side != 0 and self._is_back(side, hand)
        self._claims = up and (self._back or side == 0)  # girándola, el meñique tampoco es un clic
        if fingers is not None and self._blind:
            self._off = now  # lo que se tardó en verla no cuenta como haber soltado la postura
        self._blind = fingers is None
        fired = False
        if up and self._back and clear and not pressing:
            self._off = None
            self._held = now if self._held is None else self._held
            if not self._done and now - self._held >= self.hold_s:
                self._done = fired = True
        else:
            self._off = now if self._off is None else self._off
            self._held = None
            self._done = self._done or pressing
            away = now - self._off
            if not pressing and away >= (self.lost_s if fingers is None else self.away_s):
                self._done = False
                self._usual = 0 if fingers is None else self._usual  # puede volver con la otra mano
        return fired

    def _notice_swap(self, hand: HandObservation | None) -> None:
        if hand is not None:
            wrist, before = hand.landmarks[WRIST], self._wrist
            if before is not None and math.hypot(wrist.x - before.x, wrist.y - before.y) > self.jump:
                self._usual, self._other = 0, None
            self._wrist = wrist

    def _is_back(self, side: int, hand: HandObservation) -> bool:
        return side != self._usual if self._usual else hand.palm_to_camera() < 0

    def _learn(self, side: int, now: float) -> None:
        if side in (0, self._usual):
            self._other = None
        else:
            self._other = now if self._other is None else self._other
            if now - self._other >= (self.unlearn_s if self._usual else self.learn_s):
                self._usual, self._other = side, None
