# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Piezas propias de la ventana: interruptor, botones de icono y tarjetas que flotan. @spec RNF-12"""

from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np
from PySide6.QtCore import QPoint, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFocusEvent, QImage, QMouseEvent, QPainter, QPaintEvent, QPen, QWheelEvent
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from .hand_art import INDEX, Ink, Pose, paint_hand
from .theme import palette

_KEYBOARD = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)
_TRACK = QSize(40, 22)


class StillWheel:
    """La rueda desplaza la página, no cambia lo elegido: con el puño se gira sobre lo que haya
    debajo del puntero. @spec REQ-19"""

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        event.ignore()


class Choice(StillWheel, QComboBox): ...


class Slider(StillWheel, QSlider): ...


def text(words: str, name: str = "") -> QLabel:
    label = QLabel(words)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


class Once:
    """Un doble clic cuenta como uno solo: si un dedo hace doble clic, «Pausar» pausaría y
    volvería a activar. @spec REQ-06, REQ-18"""

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        event.accept()


class KeyboardRing:
    """Un aro cuando el foco llega con el teclado, que es cuando hace falta verlo. @spec RNF-12"""

    ring = False

    def focusInEvent(self, event: QFocusEvent) -> None:  # noqa: N802
        if event.reason() is not Qt.FocusReason.ActiveWindowFocusReason:  # al volver, como estaba
            self.ring = event.reason() in _KEYBOARD
        super().focusInEvent(event)

    def paint_ring(self, color: str, inset: float, radius: float) -> None:
        if self.hasFocus() and self.ring:
            with QPainter(self) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(QColor(color), 2))
                painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), radius, radius)


class Button(KeyboardRing, QPushButton):
    def __init__(self, text: str, name: str = "", described: str = "") -> None:
        super().__init__(text)
        self.setObjectName(name)
        if described:
            self.setAccessibleName(described)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        super().paintEvent(event)
        filled = (self.objectName() == "primary" and self.isEnabled()) or self.isChecked()
        self.paint_ring(palette().on_accent if filled else palette().text, 3, 6)


class OnceButton(Once, Button): ...


class Link(OnceButton):
    """Un texto que se pincha y lleva a otra página."""

    def __init__(self, words: str) -> None:
        super().__init__(words, "link")
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class Switch(Once, KeyboardRing, QCheckBox):
    """El texto a la izquierda y el interruptor al final de la línea."""

    def __init__(self, text: str, on: bool) -> None:
        super().__init__(text)
        self.setChecked(on)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:  # noqa: N802
        words = self.fontMetrics().size(0, self.text())
        return QSize(words.width() + 16 + _TRACK.width(), max(32, words.height()))

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def hitButton(self, _place: QPoint) -> bool:  # noqa: N802
        return True  # toda la línea

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p, on = palette(), self.isChecked()
        used = self.isEnabled()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QColor(p.text if used else p.muted))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text())
            track = QRectF(self.width() - _TRACK.width() - 1, (self.height() - _TRACK.height()) / 2, 40, 22)
            fill = p.accent if used else p.line
            painter.setPen(Qt.PenStyle.NoPen if on else QPen(QColor(p.line), 1.5))
            painter.setBrush(QColor(fill) if on else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(track, 11, 11)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor((p.on_accent if used else p.surface) if on else p.line))
            middle = track.right() - 11 if on else track.left() + 11
            painter.drawEllipse(QRectF(middle - 7, track.center().y() - 7, 14, 14))
        self.paint_ring(p.text, 1, 6)


class HandPicture(QWidget):
    """Una postura, con el dedo del que se habla resaltado."""

    def __init__(self, pose: Pose, active: tuple[tuple[int, ...], ...] = (), size: tuple[int, int] = (52, 68)) -> None:
        super().__init__()
        self.pose, self.active = pose, active
        self.setFixedSize(*size)

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = palette()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            paint_hand(painter, QRectF(self.rect()).adjusted(1, 3, -1, -1), self.pose, Ink(p.hand, p.bones, p.accent), self.active)


class HeroHand(QWidget):
    """El lado ilustrado de la pantalla de inicio."""

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = palette()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor(p.hero))
            tall = self.height() * 0.86
            box = QRectF(24, self.height() - tall, self.width() - 48, tall * 1.08)  # la muñeca se sale por abajo
            paint_hand(painter, box, Pose.POINT, Ink(p.hero_hand, "#FFFFFF", p.hero_tip), (INDEX,), 0.6)


class Card(QWidget):
    """Flota sobre la cámara. La sombra se guarda hecha: calcularla en cada imagen costaría."""

    EDGE = 24  # sitio para la sombra alrededor

    def __init__(self, parent: QWidget, radius: int) -> None:
        super().__init__(parent)
        self._radius = radius
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(self.EDGE, self.EDGE, self.EDGE, self.EDGE)
        self.body.setSpacing(0)

    def place(self, inside: QRect) -> None:
        """`inside` es la tarjeta que se ve, sin la sombra."""
        self.setGeometry(inside.adjusted(-self.EDGE, -self.EDGE, self.EDGE, self.EDGE))

    def visible_rect(self) -> QRect:
        return self.geometry().adjusted(self.EDGE, self.EDGE, -self.EDGE, -self.EDGE)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        event.accept()  # si no, se arrastraría la zona que hay debajo

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.drawImage(0, 0, _shadow(self.width(), self.height(), self.EDGE, self._radius))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(palette().surface))
            edge = self.EDGE
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(edge, edge, -edge, -edge), self._radius, self._radius)


@lru_cache(maxsize=8)
def _shadow(width: int, height: int, edge: int, radius: int) -> QImage:
    solid = np.zeros((height, width), np.uint8)
    cv2.rectangle(solid, (edge + 2, edge + 6), (width - edge - 2, height - edge + 2), 90, -1)
    soft = cv2.GaussianBlur(solid, (0, 0), edge / 3.5)
    pixels = np.zeros((height, width, 4), np.uint8)
    pixels[..., 3] = soft
    return QImage(pixels.data, width, height, width * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
