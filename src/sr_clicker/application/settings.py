# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Lo que el usuario elige y se recuerda al cerrar. @spec REQ-09, REQ-13, REQ-18"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

from ..domain.geometry import ActiveZone, ImagePoint
from ..domain.gestures import DEFAULT_BINDINGS, Bindings
from ..domain.mapping import HomographyMapper
from ..domain.result import Result
from .calibration import CORNERS


@dataclass(frozen=True, slots=True)
class CalibrationProfile:
    """Cuatro esquinas y con qué cámara se señalaron: con otra no valen. @spec REQ-09"""

    corners: tuple[ImagePoint, ...]
    camera: str
    size: tuple[int, int]  # ancho y alto de la imagen

    def mapper(self) -> Result[HomographyMapper]:
        return HomographyMapper.from_corners(self.corners, CORNERS)


class Appearance(Enum):
    SYSTEM = auto()  # el que tenga Windows
    LIGHT = auto()
    DARK = auto()


@dataclass(frozen=True, slots=True)
class Settings:
    zone: ActiveZone = ActiveZone()
    mirror: bool = True
    clicks: bool = True
    bindings: Bindings = field(default_factory=lambda: dict(DEFAULT_BINDINGS))
    calibration: CalibrationProfile | None = None
    scroll: bool = True  # REQ-19
    task_view: bool = True  # REQ-20
    appearance: Appearance = Appearance.SYSTEM  # REQ-21
    camera: str = ""  # REQ-22; vacío: aún no se ha elegido
    scroll_inverted: bool = False  # REQ-19
