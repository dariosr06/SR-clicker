# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El guante: hace lo que la aplicación ve y dice qué hace cada dedo. @spec REQ-10, REQ-18"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform

from ..domain.hand import FingerState

PINE, YELLOW = "#10302A", "#F6D743"
BOX = QRectF(0, 0, 100, 128)  # las medidas de abajo, con el pulgar a la izquierda


@dataclass(frozen=True, slots=True)
class _Finger:
    base: QPointF
    angle: float  # grados desde la vertical; negativo, hacia el pulgar
    length: float
    width: float


_FINGERS = {
    "index": _Finger(QPointF(34, 66), -7, 46, 13.5),
    "middle": _Finger(QPointF(48, 63), -1, 52, 13.5),
    "ring": _Finger(QPointF(62, 64), 5, 47, 13.5),
    "pinky": _Finger(QPointF(75, 69), 14, 36, 12),
}
_THUMB = _Finger(QPointF(36, 98), -52, 38, 15)
_PALM = QRectF(26, 62, 56, 48)
_CUFF = QRectF(33, 113, 42, 13)
_FOLDED = 0.2  # un dedo doblado asoma por encima de la palma


@dataclass(frozen=True, slots=True)
class GlovePose:
    """Cuánto está levantado cada dedo, de 0 a 1."""

    thumb: float = 0.0
    index: float = 0.0
    middle: float = 0.0
    ring: float = 0.0
    pinky: float = 0.0
    thumb_right: bool = False
    back: bool = False  # se ve el dorso: uñas en los dedos levantados

    @classmethod
    def pointing(cls) -> GlovePose:
        return cls(index=1.0)

    @classmethod
    def seen(cls, fingers: FingerState, thumb_right: bool, back: bool = False) -> GlovePose:
        raised = (float(f) for f in (fingers.thumb, fingers.index, fingers.middle, fingers.ring, fingers.pinky))
        return cls(*raised, thumb_right=thumb_right, back=back)

    def toward(self, other: GlovePose, step: float) -> GlovePose:
        """Un paso hacia la otra postura; al final llega del todo."""

        def near(a: float, b: float) -> float:
            return b if abs(b - a) < 0.03 else a + (b - a) * step

        names = ("thumb", "index", "middle", "ring", "pinky")
        return replace(other, **{name: near(getattr(self, name), getattr(other, name)) for name in names})


def glove_transform(area: QRectF, thumb_right: bool) -> QTransform:
    """De las medidas del guante al sitio donde se dibuja, centrado y sin deformar."""
    scale = min(area.width() / BOX.width(), area.height() / BOX.height())
    move = QTransform().translate(area.center().x(), area.center().y())
    move.scale(-scale if thumb_right else scale, scale)
    return move.translate(-BOX.center().x(), -BOX.center().y())


def fingertip(name: str, raised: float = 1.0) -> QPointF:
    finger = _THUMB if name == "thumb" else _FINGERS[name]
    reach = finger.length * (_FOLDED + (1 - _FOLDED) * raised)
    turn = math.radians(finger.angle)
    return QPointF(finger.base.x() + math.sin(turn) * reach, finger.base.y() - math.cos(turn) * reach)


def paint_glove(painter: QPainter, area: QRectF, pose: GlovePose, fill: str, gap: str) -> None:
    """`gap` separa los dedos: es el color de lo que hay detrás, o uno oscuro sobre el amarillo."""
    painter.save()
    painter.setTransform(glove_transform(area, pose.thumb_right), True)
    painter.setBrush(QColor(fill))
    painter.setPen(QPen(QColor(gap), 2.6))
    for name in ("ring", "middle", "pinky", "index"):
        painter.drawPath(_capsule(_FINGERS[name].base, fingertip(name, getattr(pose, name)), _FINGERS[name].width))
    palm = QPainterPath()
    palm.addRoundedRect(_PALM, 17, 17)
    out = pose.thumb >= 0.5
    if out:  # de una pieza con la palma
        palm = palm.united(_capsule(_THUMB.base, fingertip("thumb", pose.thumb), _THUMB.width))
    painter.drawPath(palm)
    if not out and not pose.back:  # doblado, cruza por delante
        painter.drawPath(_capsule(QPointF(31, 96), QPointF(60, 84), _THUMB.width))
    cuff = QPainterPath()
    cuff.addRoundedRect(_CUFF, 5, 5)
    painter.drawPath(cuff)
    if pose.back:
        _paint_back(painter, pose, gap)
    painter.restore()


def _paint_back(painter: QPainter, pose: GlovePose, gap: str) -> None:
    """Las tres costuras del dorso de un guante."""
    pen = QPen(QColor(gap), 2.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for x, top in ((41, 76), (54, 74), (67, 76)):
        painter.drawLine(QPointF(x, top), QPointF(x + (54 - x) * 0.12, 94))


def _capsule(a: QPointF, b: QPointF, width: float) -> QPainterPath:
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = math.hypot(dx, dy)
    path = QPainterPath()
    path.addRoundedRect(QRectF(-width / 2, -length - width / 2, width, length + width), width / 2, width / 2)
    turn = QTransform().translate(a.x(), a.y())
    turn.rotate(math.degrees(math.atan2(dx, -dy)))
    return turn.map(path)
