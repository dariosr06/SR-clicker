# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Colores, textos y estilo de docs/DESIGN.md. @spec REQ-10, RNF-12"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent, QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from ..domain.control import ControlState

NEUTRAL, SURFACE = "#14171A", "#1E2328"
ON_SURFACE, ON_NEUTRAL = "#E8ECEF", "#A7B0B8"
ACCENT, SUCCESS, WARNING, ERROR = "#4CC2FF", "#5BD68A", "#F2C14E", "#FF8A80"
CHECK = (Path(__file__).parent / "assets" / "check.svg").as_posix()
OUTLINE = "#7C8791"  # bordes de controles: 3:1 sobre los dos fondos


@dataclass(frozen=True, slots=True)
class StateLook:
    """`name` es corto, para la bandeja; `text` dice qué hacer."""

    name: str
    text: str
    color: str


LOOKS = {
    ControlState.PAUSED: StateLook("En pausa", "En pausa. Pulsa F8 para activar.", WARNING),
    ControlState.SEARCHING: StateLook(
        "Buscando la mano", "Muestra la mano a la cámara y señala con el índice.", ON_SURFACE
    ),
    ControlState.TRACKING: StateLook("Controlando", "Controlando el puntero.", SUCCESS),
    ControlState.YIELDED_TO_MOUSE: StateLook(
        "Cedido al ratón", "Has movido el ratón. Vuelvo cuando lo sueltes.", WARNING
    ),
    ControlState.CALIBRATING: StateLook("Calibrando", "Calibrando la zona.", ACCENT),
    ControlState.FAILED: StateLook("Error", "No puedo usar la cámara.", ERROR),
}

SCROLLING = StateLook("Desplazando", "Desplazando. Sube o baja el puño; ábrelo para parar.", SUCCESS)

STYLE = f"""
* {{ font-family: "Segoe UI"; font-size: 14px; color: {ON_SURFACE}; }}
QMainWindow, QMessageBox, QDialog, #calibration {{ background: {NEUTRAL}; }}
#panel {{ background: {SURFACE}; border-radius: 8px; }}
#state {{ font-size: 20px; font-weight: 600; }}
#secondary {{ color: {ON_NEUTRAL}; }}
QPushButton {{ background: {SURFACE}; border: 2px solid {OUTLINE}; border-radius: 6px; padding: 8px 12px; }}
QPushButton:hover {{ border-color: {ON_SURFACE}; }}
QPushButton:disabled {{ color: {ON_NEUTRAL}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: {NEUTRAL}; font-weight: 600; }}
QPushButton#primary:disabled {{ background: {SURFACE}; border-color: {OUTLINE}; color: {ON_NEUTRAL}; }}
QPushButton:focus, QPushButton#primary:focus {{ border-color: {ON_SURFACE}; }}
QComboBox {{ background: {SURFACE}; border: 2px solid {OUTLINE}; border-radius: 6px; padding: 6px 12px; min-height: 20px; }}
QComboBox:focus {{ border-color: {ON_SURFACE}; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {ACCENT}; selection-color: {NEUTRAL}; }}
QCheckBox {{ spacing: 8px; padding: 4px; border: 2px solid transparent; border-radius: 4px; }}
QCheckBox:focus, QSlider:focus {{ border: 2px solid {ACCENT}; border-radius: 4px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {OUTLINE}; border-radius: 4px; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{CHECK}"); }}
QSlider {{ min-height: 28px; border: 2px solid transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {OUTLINE}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 24px; margin: -10px 0; background: {ACCENT}; border-radius: 12px; }}
QMenu, QToolTip {{ background: {SURFACE}; border: 1px solid {OUTLINE}; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {ACCENT}; color: {NEUTRAL}; }}
"""


def announce(widget: QWidget, text: str) -> None:
    """Para lectores de pantalla: el texto cambia sin que el foco se mueva (WCAG 4.1.3)."""
    if QAccessible.isActive():
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, text))


def state_icon(state: ControlState) -> QIcon:
    """Un dibujo distinto por estado, no solo un color: dos barras, un aro, un punto o un aspa."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    with QPainter(pixmap) as painter:  # si algo falla dentro, sin cerrarlo Qt tumba el proceso
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(OUTLINE), 2))
        painter.setBrush(QColor(NEUTRAL))
        painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
        color = QColor(LOOKS[state].color)
        pen = QPen(color, 8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if state is ControlState.TRACKING:
            painter.setBrush(color)
            painter.drawEllipse(QPointF(32, 32), 13, 13)
        elif state is ControlState.FAILED:
            painter.drawLine(21, 21, 43, 43)
            painter.drawLine(43, 21, 21, 43)
        elif state in (ControlState.PAUSED, ControlState.YIELDED_TO_MOUSE):
            painter.drawLine(24, 20, 24, 44)
            painter.drawLine(40, 20, 40, 44)
        else:
            painter.drawEllipse(QPointF(32, 32), 15, 15)
    return QIcon(pixmap)
