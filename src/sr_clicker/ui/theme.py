# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Colores, letra y textos de docs/DESIGN.md, en claro y en oscuro. @spec REQ-10, REQ-21, RNF-12"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QAccessible,
    QAccessibleAnnouncementEvent,
    QColor,
    QGuiApplication,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

from ..application.settings import Appearance
from ..domain.control import ControlState
from .glove import PINE, YELLOW, GlovePose, paint_glove

ASSETS = Path(__file__).parent / "assets"


@dataclass(frozen=True, slots=True)
class Palette:
    """Verde pino y amarillo guante; de un tema a otro se intercambian los papeles."""

    name: str  # también el de sus iconos en assets/
    ground: str
    surface: str
    stage: str  # detrás de la cámara
    text: str
    muted: str
    line: str  # bordes de controles: 3:1 sobre ground y surface
    accent: str
    on_accent: str
    accent_over: str  # el principal, con el ratón encima
    error: str
    rest: str  # el guante cuando no se ve la mano


DARK = Palette(
    "oscuro", "#10302A", "#173D35", "#0A211D", "#EEF4EC", "#A9C2B6", "#7FA294", YELLOW, PINE, "#FFE87A", "#FFA899", "#3A6B5E"
)
LIGHT = Palette(
    "claro", "#E3ECE6", "#F6F9F6", "#CBD9D0", PINE, "#46625A", "#64807A", "#155347", "#FBE871", "#0E3F36", "#A32E1C", "#B4C9BE"
)


@dataclass(frozen=True, slots=True)
class StateLook:
    """`name` es el titular y lo que dice la bandeja; `hint`, qué hacer."""

    name: str
    hint: str
    tone: str = ""  # "error" lo pone en rojo; el resto se distingue por el texto


LOOKS = {
    ControlState.PAUSED: StateLook("En pausa", "Pulsa F8 para activar."),
    ControlState.SEARCHING: StateLook("Buscando la mano", "Levántala ante la cámara y señala con el índice."),
    ControlState.TRACKING: StateLook("Controlando el puntero", "Sigue a tu índice. F8 lo pausa."),
    ControlState.YIELDED_TO_MOUSE: StateLook("Cedido al ratón", "Vuelvo cuando lo sueltes."),
    ControlState.CALIBRATING: StateLook("Calibrando", "Sigue los círculos de la pantalla."),
    ControlState.FAILED: StateLook("No puedo usar la cámara", "", "error"),
}
SCROLLING = StateLook("Desplazando", "Sube o baja el puño. Ábrelo para parar.")


@dataclass(slots=True)
class _Theme:
    palette: Palette = DARK
    wanted: Appearance = Appearance.SYSTEM


_theme = _Theme()


def palette() -> Palette:
    """La que está puesta. Se pregunta al pintar, para que un cambio de tema llegue a todo."""
    return _theme.palette


def follow_system(app: QApplication) -> None:
    """Si Windows cambia de tema con la aplicación abierta, cambia con él. @spec REQ-21"""
    app.styleHints().colorSchemeChanged.connect(lambda _scheme: _restyle())


def set_appearance(wanted: Appearance) -> None:
    """@spec REQ-21"""
    _theme.wanted = wanted
    schemes = {Appearance.LIGHT: Qt.ColorScheme.Light, Appearance.DARK: Qt.ColorScheme.Dark}
    # También cambia la barra de título, los menús y los mensajes de Windows.
    QGuiApplication.styleHints().setColorScheme(schemes.get(wanted, Qt.ColorScheme.Unknown))
    _restyle()


def _restyle() -> None:
    if _theme.wanted is Appearance.SYSTEM:
        dark = QGuiApplication.styleHints().colorScheme() is not Qt.ColorScheme.Light
    else:
        dark = _theme.wanted is Appearance.DARK
    _theme.palette = DARK if dark else LIGHT
    app = QApplication.instance()
    sheet = style(palette())
    if isinstance(app, QApplication) and app.styleSheet() != sheet:
        app.setStyleSheet(sheet)


def style(p: Palette) -> str:
    check = (ASSETS / f"check-{p.name}.svg").as_posix()
    arrow = (ASSETS / f"flecha-{p.name}.svg").as_posix()
    return f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 14px; color: {p.text}; }}
QMainWindow, QMessageBox, QDialog, #calibration {{ background: {p.ground}; }}
#panel {{ background: {p.surface}; }}
#state, #title {{ font-family: "Bahnschrift", "Segoe UI"; font-size: 26px; font-weight: 600; }}
#calibration QLabel {{ font-size: 18px; }}
#calibration #title {{ font-size: 36px; }}
#subtitle {{ font-family: "Bahnschrift", "Segoe UI"; font-size: 18px; font-weight: 600; }}
#state[tone="error"] {{ color: {p.error}; }}
#secondary {{ color: {p.muted}; }}
QPushButton {{ background: transparent; border: 2px solid {p.line}; border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {p.text}; }}
QPushButton:pressed {{ background: {p.stage}; }}
QPushButton:disabled {{ color: {p.muted}; border-style: dashed; }}
QPushButton:focus {{ border-color: {p.text}; background: {p.stage}; }}
QPushButton#primary {{ font-family: "Bahnschrift", "Segoe UI"; font-size: 18px; font-weight: 600; padding: 12px 16px;
    background: {p.accent}; border-color: {p.accent}; color: {p.on_accent}; }}
QPushButton#primary:hover, QPushButton#primary:pressed {{ background: {p.accent_over}; border-color: {p.accent_over}; }}
QPushButton#primary:focus {{ border-color: {p.text}; }}
QPushButton#primary:disabled {{ background: transparent; border-color: {p.line}; color: {p.muted}; }}
QDialog QPushButton#primary {{ font-size: 16px; padding: 7px 20px; }}
QPushButton#choice {{ border-radius: 0; margin-left: -2px; padding: 5px 4px; }}
QPushButton#choice[place="first"] {{ border-top-left-radius: 8px; border-bottom-left-radius: 8px; margin-left: 0; }}
QPushButton#choice[place="last"] {{ border-top-right-radius: 8px; border-bottom-right-radius: 8px; }}
QPushButton#choice:checked {{ background: {p.accent}; color: {p.on_accent}; border-color: {p.accent}; font-weight: 600; }}
QPushButton#choice:focus {{ border-color: {p.text}; }}
QComboBox {{ background: {p.surface}; border: 2px solid {p.line}; border-radius: 8px; padding: 6px 12px; min-height: 20px; }}
QComboBox:hover, QComboBox:focus {{ border-color: {p.text}; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{ image: url("{arrow}"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 2px solid {p.line}; outline: none;
    selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QComboBox QAbstractItemView::item {{ min-height: 30px; padding-left: 10px; }}
QCheckBox {{ spacing: 10px; padding: 4px 2px; border: 2px solid transparent; border-radius: 6px; }}
QCheckBox:focus, QSlider:focus {{ border: 2px solid {p.text}; border-radius: 6px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid {p.line}; border-radius: 5px; }}
QCheckBox::indicator:hover {{ border-color: {p.text}; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; image: url("{check}"); }}
QSlider {{ min-height: 28px; border: 2px solid transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {p.line}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; margin: -9px 0; background: {p.accent}; border: 2px solid {p.ground}; border-radius: 9px; }}
QMenu, QToolTip {{ background: {p.surface}; border: 1px solid {p.line}; }}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
"""


def announce(widget: QWidget, text: str) -> None:
    """Para lectores de pantalla: el texto cambia sin que el foco se mueva (WCAG 4.1.3)."""
    if QAccessible.isActive():
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, text))


def state_icon(state: ControlState) -> QIcon:
    """Un dibujo distinto por estado, no solo un color: el guante, dos barras, un aro o un aspa."""
    icon = QIcon()
    for side in (16, 24, 32, 64, 256):
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        with QPainter(pixmap) as painter:  # si algo falla dentro, sin cerrarlo Qt tumba el proceso
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.scale(side / 64, side / 64)
            _paint_icon(painter, state)
        icon.addPixmap(pixmap)
    return icon


def _paint_icon(painter: QPainter, state: ControlState) -> None:
    painter.setPen(QPen(QColor(YELLOW), 2))  # se tiene que ver en una barra clara y en una oscura
    painter.setBrush(QColor(PINE))
    painter.drawRoundedRect(QRectF(1, 1, 62, 62), 14, 14)
    pen = QPen(QColor(YELLOW), 9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if state is ControlState.TRACKING:
        paint_glove(painter, QRectF(12, 5, 40, 54), GlovePose.pointing(), YELLOW, PINE)
    elif state is ControlState.FAILED:
        painter.drawLine(21, 21, 43, 43)
        painter.drawLine(43, 21, 21, 43)
    elif state in (ControlState.PAUSED, ControlState.YIELDED_TO_MOUSE):
        painter.drawLine(23, 20, 23, 44)
        painter.drawLine(41, 20, 41, 44)
    else:
        painter.drawEllipse(QRectF(17, 17, 30, 30))
