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
    """Índice y meñique arriba, a la vez y con la palma a la cámara: una pulsación por gesto.

    Es la misma postura que el clic del meñique, porque al señalar la palma también mira a la cámara
    (medido en F0.7). Lo que cambia es cómo se llega: si ya se estaba señalando con el meñique
    bajado, subirlo es un clic; si los dos dedos salen juntos, es este gesto. Por eso, ante la duda
    (al empezar o tras un parón) cuenta como que ya se señalaba. @spec REQ-20
    """

    together_s: float = 0.35  # de subir el índice a subir el meñique
    away_s: float = 0.25  # menos tiempo sin la postura es un fallo de detección
    lost_s: float = 1.0  # sin ver la mano no se sabe si la ha soltado: hace falta más
    low_s: float = 0.15  # un meñique mal leído un instante no es bajarlo
    hold_s: float = 0.3
    palm: float = 0.5
    _began: float | None = field(default=None, init=False)  # índice arriba, corazón y anular abajo
    _off: float | None = field(default=None, init=False)
    _held: float | None = field(default=None, init=False)
    _low: float | None = field(default=None, init=False)
    _plain: bool = field(default=True, init=False)  # estaba señalando sin más
    _done: bool = field(default=False, init=False)
    _up: bool = field(default=False, init=False)

    @property
    def claims(self) -> bool:
        """Los dedos levantados son de este gesto, no un clic."""
        return self._up

    def reset(self) -> None:
        self._began = self._off = self._held = self._low = None
        self._done, self._up, self._plain = False, False, True

    def update(self, fingers: FingerState | None, palm: float, now: float, pressing: bool = False) -> bool:
        """True una sola vez, cuando el gesto se ha mantenido lo suficiente.

        `pressing`: hay un botón pulsado, así que los dedos están haciendo clic.
        """
        fired = False
        # Señalando ya, el corazón puede subir para hacer clic: eso no es soltar la postura.
        posed = fingers is not None and fingers.index and not fingers.ring
        if fingers is None or not posed or (fingers.middle and not self._plain):
            self._off = now if self._off is None else self._off
            self._held, self._up, self._low = None, False, None
            if now - self._off >= (self.lost_s if fingers is None else self.away_s):
                self._began, self._plain, self._done = None, False, False
        else:
            self._off = None
            self._began = now if self._began is None else self._began
            self._low = None if fingers.pinky else (now if self._low is None else self._low)
            alone = self._low is not None and now - self._low >= self.low_s
            if pressing or (alone and now - self._began > self.together_s):
                self._plain = True
            self._up = fingers.pinky and not self._plain and palm > self.palm
            self._held = (now if self._held is None else self._held) if self._up else None
            if self._held is not None and not self._done and now - self._held >= self.hold_s:
                self._done = fired = True
        return fired
