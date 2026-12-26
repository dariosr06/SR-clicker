# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Movimiento suave: temblor y vuelta de la mano. @spec REQ-04, REQ-05"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from OneEuroFilter import OneEuroFilter

from .geometry import ScreenNorm, ScreenSize

NOMINAL_FPS = 30.0


@dataclass(slots=True)
class PointSmoother:
    """One Euro en cada eje y después una holgura. @spec REQ-04

    La holgura es una cuerda corta entre el dedo y el puntero: mientras no se tensa, el puntero
    no se mueve. Calla el temblor pequeño que el filtro deja pasar. Los tres valores salen de
    medir la mano de Dario (docs/MEDICIONES.md, F0.6) y habrá que repetirlos con otra cámara.
    """

    screen: ScreenSize
    fc_min: float = 1.0
    beta: float = 15.0
    slack_px: float = 8.0
    _filters: tuple[OneEuroFilter, OneEuroFilter] | None = field(default=None, init=False)
    _position: tuple[float, float] | None = field(default=None, init=False)

    def reset(self) -> None:
        self._filters = None
        self._position = None

    def filter(self, p: ScreenNorm, t: float) -> ScreenNorm:
        """`t` es el instante de captura, en segundos: de él sale la velocidad."""
        if self._filters is None:
            self._filters = (
                OneEuroFilter(NOMINAL_FPS, self.fc_min, self.beta),
                OneEuroFilter(NOMINAL_FPS, self.fc_min, self.beta),
            )
        fx, fy = self._filters
        return self._follow(fx(p.x, t), fy(p.y, t))

    def _follow(self, x: float, y: float) -> ScreenNorm:
        """Estira el recorrido lo que mide la cuerda; si no, no llegaría a los bordes."""
        margin = self.slack_px + 1
        width, height = self.screen.width - 1, self.screen.height - 1
        target = (x * (width + 2 * margin) - margin, y * (height + 2 * margin) - margin)
        last = self._position or target
        dx, dy = target[0] - last[0], target[1] - last[1]
        distance = math.hypot(dx, dy)
        pull = 1 - self.slack_px / distance if distance > self.slack_px else 0.0
        self._position = (last[0] + dx * pull, last[1] + dy * pull)
        return ScreenNorm(self._position[0] / width, self._position[1] / height).clamped()


@dataclass(slots=True)
class Reacquisition:
    """Al volver la mano, lleva el puntero de donde está a donde señala, sin saltar. @spec REQ-05"""

    duration_s: float = 0.15
    _offset: tuple[float, float] = field(default=(0.0, 0.0), init=False)
    _started_at: float = field(default=-math.inf, init=False)

    def begin(self, current: ScreenNorm, target: ScreenNorm, now: float) -> None:
        self._offset = (current.x - target.x, current.y - target.y)
        self._started_at = now

    def apply(self, p: ScreenNorm, now: float) -> ScreenNorm:
        left = max(0.0, 1 - (now - self._started_at) / self.duration_s)
        return ScreenNorm(p.x + self._offset[0] * left, p.y + self._offset[1] * left).clamped()
