# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Vista previa: imagen, mano y zona, que se mueve arrastrándola o con las flechas. @spec REQ-08"""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..application.control_loop import UiSnapshot
from ..domain.control import ControlState
from ..domain.geometry import ActiveZone, ImagePoint
from ..domain.gestures import Bindings, Finger
from ..domain.hand import INDEX_TIP
from .hand_art import BONES, CHAINS, INDEX, PINKY, paint_finger, paint_lines
from .texts import ACTIONS
from .theme import BONE, INK, LIVE, palette

STEP = 0.02
_ARROWS = {
    Qt.Key.Key_Left: (-STEP, 0.0),
    Qt.Key.Key_Right: (STEP, 0.0),
    Qt.Key.Key_Up: (0.0, -STEP),
    Qt.Key.Key_Down: (0.0, STEP),
}
_SIZES = {Qt.Key.Key_Plus: 0.05, Qt.Key.Key_Minus: -0.05}


class PreviewView(QWidget):
    """Todo lo de fuera va en coordenadas de la imagen; el espejo solo se aplica al pintar."""

    zone_dragged = Signal(object)  # ActiveZone, a medio mover
    zone_edited = Signal(object)  # ActiveZone, la definitiva

    def __init__(self) -> None:
        super().__init__()
        self.zone, self.mirror = ActiveZone(), True
        self.outline: tuple[ImagePoint, ...] = ()  # esquinas calibradas: sustituyen a la zona
        self.shows_zone = True
        self._snapshot: UiSnapshot | None = None
        self._grip: tuple[float, float] | None = None
        self._bindings: Bindings = {}
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(420, 240)
        self.setAccessibleName("Vista previa de la cámara")
        self.setAccessibleDescription("Las flechas mueven la zona activa; más y menos cambian su tamaño.")

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(640, 360)

    def show_snapshot(self, snapshot: UiSnapshot) -> None:
        previous, self._snapshot = self._snapshot, snapshot
        same = previous is not None and previous.frame is snapshot.frame and previous.hand is snapshot.hand
        if not same or previous.state is not snapshot.state:
            self.update()

    def waiting(self) -> str:
        """Lo que se lee mientras no hay imagen; el motivo lo dice la barra."""
        failed = self._snapshot is not None and self._snapshot.state is ControlState.FAILED
        return "Sin imagen" if failed else "Abriendo la cámara…"

    def show_zone(self, zone: ActiveZone, mirror: bool, outline: tuple[ImagePoint, ...] = ()) -> None:
        self.zone, self.mirror, self.outline = zone, mirror, outline
        self._grip = None if outline else self._grip
        self.update()

    def show_bindings(self, bindings: Bindings) -> None:
        """@spec REQ-18"""
        self._bindings = bindings
        self.update()

    # --- Coordenadas ---

    def _area(self) -> QRectF:
        """Dónde va la imagen, centrada y sin deformarla."""
        frame = self._snapshot.frame if self._snapshot else None
        ratio = frame.image.shape[1] / frame.image.shape[0] if frame else 16 / 9
        width = min(float(self.width()), self.height() * ratio)
        height = width / ratio
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def to_view(self, p: ImagePoint) -> QPointF:
        area = self._area()
        x = 1 - p.x if self.mirror else p.x
        return QPointF(area.x() + x * area.width(), area.y() + p.y * area.height())

    def to_image(self, p: QPointF) -> ImagePoint:
        area = self._area()
        x = (p.x() - area.x()) / area.width()
        return ImagePoint(1 - x if self.mirror else x, (p.y() - area.y()) / area.height())

    def zone_rect(self) -> QRectF:
        c, w, h = self.zone.center, self.zone.width / 2, self.zone.height / 2
        a = self.to_view(ImagePoint(c.x - w, c.y - h))
        return QRectF(a, self.to_view(ImagePoint(c.x + w, c.y + h))).normalized()

    # --- Mover la zona ---

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        editable = self.shows_zone and not self.outline
        if editable and event.button() is Qt.MouseButton.LeftButton and self.zone_rect().contains(event.position()):
            p = self.to_image(event.position())
            self._grip = (p.x - self.zone.center.x, p.y - self.zone.center.y)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._grip is not None:
            p = self.to_image(event.position())
            self.zone_dragged.emit(self.zone.moved_to(ImagePoint(p.x - self._grip[0], p.y - self._grip[1])))

    def mouseReleaseEvent(self, _event: QMouseEvent) -> None:  # noqa: N802
        if self._grip is not None:
            self._grip = None
            self.zone_edited.emit(self.zone)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = Qt.Key(event.key())
        if self.outline or not self.shows_zone:
            super().keyPressEvent(event)
        elif key in _ARROWS:
            dx, dy = _ARROWS[key]
            c = self.zone.center
            self.zone_edited.emit(self.zone.moved_to(ImagePoint(c.x - dx if self.mirror else c.x + dx, c.y + dy)))
        elif key in _SIZES:
            side = self.zone.width + _SIZES[key]
            self.zone_edited.emit(self.zone.resized(side, side))
        else:
            super().keyPressEvent(event)

    # --- Pintar ---

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        with QPainter(self) as painter:
            self._paint(painter)

    def _paint(self, painter: QPainter) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = self._area()
        painter.fillRect(self.rect(), QColor(palette().stage))
        if self._snapshot is not None and self._snapshot.frame is not None:
            self._paint_image(painter, area)
            self._paint_zone(painter, area)
            self._paint_hand(painter, self._snapshot)
        else:
            painter.setPen(QColor(palette().text))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.waiting())
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for color, width in ((INK, 8), (BONE, 3)):
                painter.setPen(QPen(QColor(color), width))
                painter.drawRect(QRectF(self.rect()).adjusted(4, 4, -4, -4))

    def _paint_image(self, painter: QPainter, area: QRectF) -> None:
        ratio = self.devicePixelRatioF()
        size = (max(1, round(area.width() * ratio)), max(1, round(area.height() * ratio)))
        source = self._snapshot.frame.image
        if not area.contains(QRectF(self.rect()).adjusted(1, 1, -1, -1)):  # sobra ventana: la misma imagen, borrosa
            small = cv2.GaussianBlur(cv2.resize(source, (48, 27), interpolation=cv2.INTER_AREA), (0, 0), 3)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(QRectF(self.rect()), self._to_qt(small))
            painter.fillRect(self.rect(), _faded(INK, 110))
        # Reducir con OpenCV cuesta menos que pedírselo a Qt y se ve mejor.
        shrinks = size[0] <= source.shape[1]
        image = cv2.resize(source, size, interpolation=cv2.INTER_AREA if shrinks else cv2.INTER_LINEAR)
        painter.drawImage(area, self._to_qt(image))

    def _to_qt(self, image: np.ndarray) -> QImage:
        image = cv2.flip(image, 1) if self.mirror else image
        height, width = image.shape[:2]
        return QImage(image.data, width, height, image.strides[0], QImage.Format.Format_BGR888).copy()

    def _paint_zone(self, painter: QPainter, area: QRectF) -> None:
        """Lo de fuera se oscurece: ahí el puntero ya no avanza."""
        path = QPainterPath()
        if self.outline:
            path.addPolygon(QPolygonF([self.to_view(corner) for corner in self.outline]))
            if len(self.outline) > 3:
                path.closeSubpath()
        elif self.shows_zone:
            path.addRoundedRect(self.zone_rect(), 14, 14)
        if len(self.outline) > 3 or (self.shows_zone and not self.outline):
            outside = QPainterPath()
            outside.addRect(area)
            painter.fillPath(outside.subtracted(path), _faded(INK, 80))
        # Una sombra debajo del trazo claro: se tiene que ver sobre cualquier imagen.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for color, width in ((_faded(INK, 110), 4.5), (QColor(BONE), 1.8)):
            painter.setPen(QPen(color, width))
            painter.drawPath(path)
            for corner in self.outline:
                painter.drawEllipse(self.to_view(corner), 5, 5)

    # --- La mano ---

    def _paint_hand(self, painter: QPainter, snapshot: UiSnapshot) -> None:
        """Las líneas de la mano, el dedo que hace algo resaltado y qué hace, junto a su punta."""
        if snapshot.hand is not None:
            points = [self.to_view(point) for point in snapshot.hand.landmarks]
            thick = self._line_width(points)
            under = QColor(_faded(INK, 90))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(under, thick * 2.6, c=Qt.PenCapStyle.RoundCap, j=Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(_skeleton(points))
            paint_lines(painter, points, BONE, thick)
            for finger in self._acting(snapshot):
                paint_finger(painter, [points[k] for k in CHAINS[finger]], LIVE, thick * 1.6)
            tip = points[INDEX_TIP]
            painter.setPen(QPen(QColor(INK), 1.5))
            painter.setBrush(QColor(BONE))
            painter.drawEllipse(tip, thick * 4.4, thick * 4.4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(LIVE))
            painter.drawEllipse(tip, thick * 2.7, thick * 2.7)
            for finger in self._acting(snapshot):
                self._paint_word(painter, points[CHAINS[finger][-1]], ACTIONS[self._bindings[finger]])

    def _line_width(self, points: list[QPointF]) -> float:
        """Más finas cuanto más lejos está la mano."""
        palm = points[INDEX[0]] - points[PINKY[0]]
        return max(1.4, min(3.0, math.hypot(palm.x(), palm.y()) / 45))

    def _acting(self, snapshot: UiSnapshot) -> list[Finger]:
        """Solo los que pulsan: con la mano abierta, o si antes hay que bajarlos, ninguno."""
        up, used = snapshot.fingers, [f for f in CHAINS if self._bindings.get(f)]
        pointing = up is not None and up.is_pointing(Finger.MIDDLE in used) and not snapshot.other_gesture
        return [f for f in used if pointing and f not in snapshot.clicks_blocked and getattr(up, f.name.lower())]

    def _paint_word(self, painter: QPainter, tip: QPointF, word: str) -> None:
        font = QFont(self.font())
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(word) + 24
        x = min(max(8.0, tip.x() - width / 2), self.width() - width - 8.0)
        box = QRectF(x, max(8.0, tip.y() - 48), width, 30)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(INK))
        painter.drawRoundedRect(box, 15, 15)
        painter.setPen(QColor(BONE))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, word)


def _faded(color: str, alpha: int) -> QColor:
    faded = QColor(color)
    faded.setAlpha(alpha)
    return faded


def _skeleton(points: list[QPointF]) -> QPainterPath:
    """De un solo trazo, para que la sombra no se oscurezca donde se cruza."""
    path = QPainterPath()
    for bone in BONES:
        path.addPolygon(QPolygonF([points[k] for k in bone]))
    return path
