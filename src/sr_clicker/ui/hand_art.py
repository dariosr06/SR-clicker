# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La mano dibujada: silueta y, encima, las mismas líneas que se ven sobre la cámara.

Las posturas de `assets/manos.json` son los 21 puntos de manos de verdad, sacados de fotos: por eso
no parece un icono. @spec REQ-10
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from ..domain.gestures import Finger

_POSES = json.loads((Path(__file__).parent / "assets" / "manos.json").read_text(encoding="utf-8"))
THUMB, INDEX, MIDDLE, RING, PINKY = (1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)
CHAINS = {Finger.THUMB: THUMB, Finger.MIDDLE: MIDDLE, Finger.PINKY: PINKY}
BONES = (
    (0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17),
)  # fmt: skip
# Grosor de cada articulación, en anchos de palma.
_WIDTHS = {
    THUMB: (0.20, 0.19, 0.16, 0.135),
    INDEX: (0.17, 0.155, 0.14, 0.125),
    MIDDLE: (0.175, 0.16, 0.145, 0.13),
    RING: (0.165, 0.15, 0.137, 0.122),
    PINKY: (0.15, 0.13, 0.118, 0.105),
}

_BITS = 4  # decimales de las coordenadas al dibujar la máscara


class Pose(Enum):
    """Qué puntos usa y si se ve el dorso."""

    POINT = ("point", False)
    THUMB = ("thumb", False)
    MIDDLE = ("middle", False)
    PINKY = ("pinky", False)
    FIST = ("fist", False)
    ROCK = ("pinky", True)

    def __init__(self, points: str, back: bool) -> None:
        self.points, self.back = points, back


@dataclass(frozen=True, slots=True)
class Ink:
    """Los colores del dibujo. Sin `lines`, solo la silueta."""

    skin: str
    lines: str = ""
    active: str = ""  # el dedo del que se habla


@dataclass(frozen=True, slots=True)
class _Shape:
    points: tuple[QPointF, ...]
    outline: QPainterPath
    unit: float  # ancho de la palma


def paint_hand(painter: QPainter, box: QRectF, pose: Pose, ink: Ink, active: Sequence[Sequence[int]] = (), thin: float = 1.0) -> None:
    """Centrada en `box`, tan grande como quepa. `thin` afina las líneas en dibujos grandes."""
    shape = _shape(pose)
    place = _fit(shape.outline.boundingRect(), box)
    painter.save()
    painter.setTransform(place, True)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ink.skin))
    painter.drawPath(shape.outline)
    painter.restore()
    if ink.lines:
        palm = shape.unit * place.m11() * thin
        points = [place.map(point) for point in shape.points]
        paint_lines(painter, points, ink.lines, max(1.2, palm * 0.035))
        for finger in active:
            paint_finger(painter, [points[k] for k in finger], ink.active, max(2.4, palm * 0.06))


def paint_lines(painter: QPainter, points: Sequence[QPointF], color: str, width: float) -> None:
    """Los huesos y las 21 articulaciones."""
    painter.setPen(_pen(color, width))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for bone in BONES:
        painter.drawPolyline([points[k] for k in bone])
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    for point in points:
        painter.drawEllipse(point, width * 1.5, width * 1.5)


def paint_finger(painter: QPainter, points: Sequence[QPointF], color: str, width: float) -> None:
    """Un dedo resaltado, con la punta marcada."""
    painter.setPen(_pen(color, width))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPolyline(points)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))
    painter.drawEllipse(points[-1], width * 1.4, width * 1.4)


def _pen(color: str, width: float) -> QPen:
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _fit(shape: QRectF, box: QRectF) -> QTransform:
    scale = min(box.width() / shape.width(), box.height() / shape.height())
    place = QTransform()
    place.translate(box.center().x(), box.center().y())
    place.scale(scale, scale)
    place.translate(-shape.center().x(), -shape.center().y())
    return place


# --- La silueta ---


@lru_cache(maxsize=None)
def _shape(pose: Pose) -> _Shape:
    """Se dibuja en una máscara, se desenfoca y se saca el contorno: así las uniones quedan
    redondeadas como en una mano. Una vez por postura."""
    side = 1 if pose.back else -1  # como en un espejo: la palma, con el pulgar a la izquierda
    points = np.array(_POSES[pose.points], np.float64) * (side, 1)
    unit = math.dist(points[5], points[17])
    limbs = {finger: [unit * width for width in widths] for finger, widths in _WIDTHS.items()}
    origin = points.min(axis=0) - unit
    size = np.ceil(points.max(axis=0) + unit - origin).astype(int)
    whole = np.zeros((size[1], size[0]), np.uint8)
    _draw_palm(whole, points - origin, unit)
    for finger, radii in limbs.items():
        _draw_tube(whole, points[list(finger)] - origin, radii)
    return _Shape(tuple(QPointF(x, y) for x, y in points), _contour(whole, unit * 0.06, origin), unit)


def _draw_palm(mask: np.ndarray, points: np.ndarray, unit: float) -> None:
    """De los nudillos a un trozo de muñeca."""
    wrist = points[0]
    along = (points[9] - wrist) / math.dist(points[9], wrist)
    across = np.array((-along[1], along[0]))
    if np.dot(points[5] - points[17], across) < 0:
        across = -across
    inner, outer = (wrist + side * across * unit * 0.30 - along * unit * 0.05 for side in (1, -1))
    arm = along * unit * 0.62
    corners = [outer - arm, inner - arm, inner, *points[[1, 5, 9, 13, 17]], outer]
    polygon = np.array([_fixed(corner) for corner in corners], np.int32)
    cv2.fillPoly(mask, [polygon], 255, cv2.LINE_AA, _BITS)
    cv2.polylines(mask, [polygon], True, 255, round(unit * 0.30), cv2.LINE_AA, _BITS)


def _draw_tube(mask: np.ndarray, points: np.ndarray, radii: Sequence[float]) -> None:
    """Un dedo que se afina hacia la punta."""
    for a, b, wide, thin in zip(points, points[1:], radii, radii[1:]):
        across = np.array((a[1] - b[1], b[0] - a[0])) / max(1.0, math.dist(a, b))
        sides = [a + across * wide, b + across * thin, b - across * thin, a - across * wide]
        cv2.fillConvexPoly(mask, np.array([_fixed(p) for p in sides], np.int32), 255, cv2.LINE_AA, _BITS)
        for center, radius in ((a, wide), (b, thin)):
            cv2.circle(mask, _fixed(center), round(radius * 2**_BITS), 255, -1, cv2.LINE_AA, _BITS)


def _fixed(point: np.ndarray) -> tuple[int, int]:
    """OpenCV admite decimales si se le dan multiplicados."""
    return round(point[0] * 2**_BITS), round(point[1] * 2**_BITS)


def _contour(mask: np.ndarray, blur: float, origin: np.ndarray) -> QPainterPath:
    soft = cv2.GaussianBlur(mask, (0, 0), blur)
    lines, _ = cv2.findContours((soft > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    longest = max(lines, key=len)[:, 0, :].astype(np.float64)
    # Media con los vecinos, para quitar los escalones de los píxeles.
    smooth = sum(np.roll(longest, k, axis=0) for k in range(-4, 5)) / 9 + origin
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(x, y) for x, y in smooth[::3]]))
    path.closeSubpath()
    return path
