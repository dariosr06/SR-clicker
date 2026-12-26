# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Coordenadas. Un tipo por sistema, para que no se puedan mezclar. @spec REQ-03"""

from __future__ import annotations

from dataclasses import dataclass

MIN_ZONE_SIDE, MAX_ZONE_SIDE = 0.2, 0.9
_ROUNDING = 1e-9


def _clamp(value: float, low: float, high: float) -> float:
    return min(high, max(low, value))


@dataclass(frozen=True, slots=True)
class ImagePoint:
    """Punto de la imagen de la cámara sin espejo: de 0 a 1, con el origen arriba a la izquierda."""

    x: float
    y: float


@dataclass(frozen=True, slots=True)
class WorldPoint:
    """Punto de la mano en 3D, en metros. No depende de dónde esté en la imagen."""

    x: float
    y: float
    z: float


@dataclass(frozen=True, slots=True)
class ScreenPx:
    """Píxel de la pantalla principal."""

    x: int
    y: int


@dataclass(frozen=True, slots=True)
class ScreenSize:
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width < 2 or self.height < 2:
            raise ValueError(f"Pantalla imposible: {self.width}x{self.height}")


    def inside(self, p: ScreenPx) -> ScreenPx:
        """El píxel de la pantalla más cercano."""
        return ScreenPx(
            int(_clamp(p.x, 0, self.width - 1)), int(_clamp(p.y, 0, self.height - 1))
        )


@dataclass(frozen=True, slots=True)
class ScreenNorm:
    """Punto de la pantalla de 0 a 1. Aquí se filtra: así no influye la resolución."""

    x: float
    y: float

    def clamped(self) -> ScreenNorm:
        return ScreenNorm(_clamp(self.x, 0.0, 1.0), _clamp(self.y, 0.0, 1.0))

    def to_px(self, screen: ScreenSize) -> ScreenPx:
        """El último píxel es ancho-1. Siempre cae dentro de la pantalla."""
        p = self.clamped()
        return ScreenPx(round(p.x * (screen.width - 1)), round(p.y * (screen.height - 1)))

    @staticmethod
    def from_px(p: ScreenPx, screen: ScreenSize) -> ScreenNorm:
        return ScreenNorm(p.x / (screen.width - 1), p.y / (screen.height - 1))


@dataclass(frozen=True, slots=True)
class ActiveZone:
    """Rectángulo de la imagen que equivale a la pantalla completa. @spec REQ-08

    No puede salirse de la imagen: habría partes de la pantalla a las que no se llegaría.
    """

    center: ImagePoint = ImagePoint(0.5, 0.5)
    width: float = 0.5
    height: float = 0.5

    def __post_init__(self) -> None:
        for middle, side in ((self.center.x, self.width), (self.center.y, self.height)):
            if not MIN_ZONE_SIDE - _ROUNDING <= side <= MAX_ZONE_SIDE + _ROUNDING:
                raise ValueError(f"Lado de la zona fuera de rango: {side}")
            if not side / 2 - _ROUNDING <= middle <= 1 - side / 2 + _ROUNDING:
                raise ValueError("La zona se sale de la imagen")

    def moved_to(self, center: ImagePoint) -> ActiveZone:
        """Con ese centro, o lo más cerca que quepa."""
        return self._fitted(center, self.width, self.height)

    def resized(self, width: float, height: float) -> ActiveZone:
        """Con ese tamaño, dentro de los límites. Se desplaza si hace falta para caber."""
        return self._fitted(self.center, width, height)

    @staticmethod
    def _fitted(center: ImagePoint, width: float, height: float) -> ActiveZone:
        w = _clamp(width, MIN_ZONE_SIDE, MAX_ZONE_SIDE)
        h = _clamp(height, MIN_ZONE_SIDE, MAX_ZONE_SIDE)
        x = _clamp(center.x, w / 2, 1 - w / 2)
        y = _clamp(center.y, h / 2, 1 - h / 2)
        return ActiveZone(ImagePoint(x, y), w, h)
