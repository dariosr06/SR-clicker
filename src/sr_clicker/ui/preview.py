# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Vista previa: imagen, mano y zona, que se mueve arrastrándola o con las flechas. @spec REQ-08"""

from __future__ import annotations

import cv2
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..application.control_loop import UiSnapshot
from ..domain.geometry import ActiveZone, ImagePoint
from ..domain.hand import INDEX_TIP
from .glove import PINE, YELLOW
from .theme import palette

STEP = 0.02
BONES = (
    (0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17),
)  # fmt: skip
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
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(420, 240)
        self.setAccessibleName("Vista previa de la cámara")
        self.setAccessibleDescription("Las flechas mueven la zona activa; más y menos cambian su tamaño.")

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(640, 360)

    def show_snapshot(self, snapshot: UiSnapshot) -> None:
        previous, self._snapshot = self._snapshot, snapshot
        if previous is None or previous.frame is not snapshot.frame or previous.hand is not snapshot.hand:
            self.update()

    def show_zone(self, zone: ActiveZone, mirror: bool, outline: tuple[ImagePoint, ...] = ()) -> None:
        self.zone, self.mirror, self.outline = zone, mirror, outline
        self._grip = None if outline else self._grip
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
        p, area = palette(), self._area()
        painter.fillRect(self.rect(), QColor(p.stage))
        if self._snapshot is not None and self._snapshot.frame is not None:
            self._paint_image(painter, area)
            self._paint_zone(painter, area)
            self._paint_hand(painter)
        else:
            painter.setPen(QColor(p.text))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "Aún no hay imagen de la cámara")
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for color, width in ((PINE, 8), (YELLOW, 3)):
                painter.setPen(QPen(QColor(color), width))
                painter.drawRect(QRectF(self.rect()).adjusted(4, 4, -4, -4))

    def _paint_zone(self, painter: QPainter, area: QRectF) -> None:
        """Lo de fuera se oscurece: ahí el puntero ya no avanza."""
        path = QPainterPath()
        if self.outline:
            path.addPolygon(QPolygonF([self.to_view(corner) for corner in self.outline]))
            if len(self.outline) > 3:
                path.closeSubpath()
        elif self.shows_zone:
            path.addRoundedRect(self.zone_rect(), 10, 10)
        if len(self.outline) > 3 or (self.shows_zone and not self.outline):
            outside = QPainterPath()
            outside.addRect(area)
            shade = QColor(PINE)
            shade.setAlpha(120)
            painter.fillPath(outside.subtracted(path), shade)
        # Un borde oscuro debajo del claro: se tiene que ver sobre cualquier imagen.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for color, width in ((PINE, 5), (YELLOW, 2)):
            painter.setPen(QPen(QColor(color), width))
            painter.drawPath(path)
            for corner in self.outline:
                painter.drawEllipse(self.to_view(corner), 5, 5)

    def _paint_image(self, painter: QPainter, area: QRectF) -> None:
        ratio = self.devicePixelRatioF()
        size = (max(1, round(area.width() * ratio)), max(1, round(area.height() * ratio)))
        # Reducir con OpenCV cuesta menos que pedírselo a Qt y se ve mejor.
        image = cv2.resize(self._snapshot.frame.image, size, interpolation=cv2.INTER_AREA)
        image = cv2.flip(image, 1) if self.mirror else image
        view = QImage(image.data, size[0], size[1], image.strides[0], QImage.Format.Format_BGR888)
        painter.drawImage(area, view)

    def _paint_hand(self, painter: QPainter) -> None:
        hand = self._snapshot.hand if self._snapshot else None
        if hand is not None:
            points = [self.to_view(point) for point in hand.landmarks]
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for color, width in ((PINE, 6), (YELLOW, 2.5)):
                pen = QPen(QColor(color), width)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                for bone in BONES:
                    painter.drawPolyline([points[k] for k in bone])
            painter.setPen(QPen(QColor(PINE), 1.5))
            painter.setBrush(QColor(YELLOW))
            for point in points:
                painter.drawEllipse(point, 3.5, 3.5)
            painter.setPen(QPen(QColor(PINE), 3))
            painter.drawEllipse(points[INDEX_TIP], 9, 9)
