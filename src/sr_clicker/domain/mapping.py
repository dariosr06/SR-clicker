# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""De la imagen de la cámara a la pantalla. @spec REQ-03, REQ-08, REQ-09"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from .geometry import ActiveZone, ImagePoint, ScreenNorm, ScreenSize
from .result import Err, Ok, Result

MIN_CALIBRATED_SIDE = 0.15
# Lo que se aparta cada esquina de la diagonal vecina. Un cuadrado mínimo daría 0,106.
MIN_CALIBRATED_DEPTH = 0.1
# Por debajo de esta parte del denominador de las esquinas, el punto está demasiado lejos.
MIN_DEPTH = 0.1


class PointerMapper(Protocol):
    def map(self, p: ImagePoint) -> ScreenNorm | None:
        """Punto de la pantalla, sin salirse de ella, o None si ahí no se puede calcular."""
        ...


@dataclass(frozen=True, slots=True)
class ZoneMapper:
    """Sin calibrar: un rectángulo de la imagen es la pantalla. @spec REQ-08

    El espejo se aplica aquí, no en la imagen: invertirla cambiaría mano izquierda por derecha.
    """

    zone: ActiveZone = ActiveZone()
    mirror: bool = True

    def map(self, p: ImagePoint) -> ScreenNorm | None:
        x = (p.x - self.zone.center.x) / self.zone.width + 0.5
        y = (p.y - self.zone.center.y) / self.zone.height + 0.5
        finite = math.isfinite(x) and math.isfinite(y)
        return ScreenNorm(1 - x if self.mirror else x, y).clamped() if finite else None


def _turns(points: Sequence[ImagePoint]) -> list[float]:
    """Hacia qué lado gira cada esquina. Si todas giran igual, los lados no se cruzan."""
    turns = []
    for i in range(4):
        a, b, c = points[i], points[(i + 1) % 4], points[(i + 2) % 4]
        turns.append((b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x))
    return turns


@dataclass(frozen=True, slots=True)
class HomographyMapper:
    """Zona calibrada: corrige que la cámara mire de lado. @spec REQ-09

    El espejo va incluido en la matriz, porque sale de señalar esquinas reales.
    """

    matrix: tuple[tuple[float, float, float], ...]
    min_depth: float

    @staticmethod
    def from_corners(
        points: Sequence[ImagePoint], targets: Sequence[ScreenNorm]
    ) -> Result[HomographyMapper]:
        """Cuatro puntos señalados y sus cuatro objetivos, recorriendo el borde en orden."""
        if len(points) != 4 or len(targets) != 4:
            return Err("Hacen falta exactamente cuatro esquinas.")
        if not all(math.isfinite(v) for p in points for v in (p.x, p.y)):
            return Err("Alguna esquina no se ha podido medir. Repite la calibración.")
        sides = [
            math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(points, (*points[1:], points[0]))
        ]
        if min(sides) < MIN_CALIBRATED_SIDE:
            return Err("La zona es demasiado pequeña. Separa más las esquinas.")
        turns = _turns(points)
        if not (min(turns) > 0 or max(turns) < 0):
            return Err("Las esquinas están cruzadas. Señálalas en el orden que se indica.")
        heights = [
            abs(turn) / math.dist((a.x, a.y), (c.x, c.y))
            for turn, a, c in zip(turns, points, (*points[2:], *points[:2]))
        ]
        if min(heights) < MIN_CALIBRATED_DEPTH:
            return Err("La zona es demasiado estrecha. Separa más las esquinas.")
        matrix = cv2.getPerspectiveTransform(
            np.array([(p.x, p.y) for p in points], np.float32),
            np.array([(t.x, t.y) for t in targets], np.float32),
        )
        # La misma transformación admite los dos signos: se elige el positivo en la zona.
        matrix = matrix * np.sign(matrix[2] @ (points[0].x, points[0].y, 1.0))
        depths = [float(matrix[2] @ (p.x, p.y, 1.0)) for p in points]
        if not np.isfinite(matrix).all() or min(depths) <= 0:
            return Err("Esa zona no se puede calibrar. Repite con las esquinas más separadas.")
        rows = tuple(tuple(float(v) for v in row) for row in matrix)
        return Ok(HomographyMapper(rows, MIN_DEPTH * min(depths)))

    def map(self, p: ImagePoint) -> ScreenNorm | None:
        """Lejos de la zona el denominador se anula y cambia de signo: el puntero saltaría al
        lado contrario. Ahí se devuelve None."""
        x, y, depth = (a * p.x + b * p.y + c for a, b, c in self.matrix)
        valid = math.isfinite(x) and math.isfinite(y) and depth >= self.min_depth
        return ScreenNorm(x / depth, y / depth).clamped() if valid else None

    def error_px(self, p: ImagePoint, target: ScreenNorm, screen: ScreenSize) -> float:
        """Distancia entre donde cae un punto y donde debería, para el punto de comprobación."""
        mapped = self.map(p)
        error = math.inf
        if mapped is not None:
            dx = (mapped.x - target.x) * (screen.width - 1)
            dy = (mapped.y - target.y) * (screen.height - 1)
            error = math.hypot(dx, dy)
        return error
