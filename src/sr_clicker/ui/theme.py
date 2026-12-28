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
    QImage,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

from ..application.settings import Appearance
from ..domain.control import ControlState
from .hand_art import Ink, Pose, paint_hand

ASSETS = Path(__file__).parent / "assets"


@dataclass(frozen=True, slots=True)
class Palette:
    """Neutros y un solo verde: el color lo pone la imagen de la cámara."""

    name: str  # también el de sus iconos en assets/
    ground: str
    surface: str  # tarjetas que flotan
    soft: str  # relleno de botones y listas
    stage: str  # detrás de la cámara
    text: str
    muted: str
    line: str  # bordes de controles: 3:1 sobre ground y surface
    accent: str
    on_accent: str
    accent_over: str  # el principal, con el ratón encima
    error: str
    hand: str  # las manos dibujadas y sus líneas
    bones: str
    hero: str  # el lado ilustrado del inicio
    hero_hand: str
    hero_tip: str


LIGHT = Palette(
    "claro", "#F7F7F5", "#FFFFFF", "#EDEFED", "#DDDFDC", "#1B1D1C", "#5C615E", "#7F8582",
    "#1F5C44", "#FFFFFF", "#174935", "#B3261E", "#D3DED8", "#5F7A6D", "#1F5C44", "#3B7A60", "#A8F0CB",
)  # fmt: skip
DARK = Palette(
    "oscuro", "#1B1D1C", "#262928", "#353938", "#111312", "#F2F4F2", "#A9AFAB", "#858C89",
    "#7FD1AB", "#0E2A1D", "#98DDBD", "#FFB4AB", "#46554E", "#A3BBB0", "#16392B", "#2C5D49", "#A8F0CB",
)  # fmt: skip
# Sobre la cámara, siempre los mismos: la imagen no cambia con el tema.
INK, BONE, LIVE = "#0B1410", "#FFFFFF", "#54E0A0"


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
    arrow = (ASSETS / f"flecha-{p.name}.svg").as_posix()
    return f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 14px; color: {p.text}; }}
QMainWindow, QMessageBox, QDialog, #calibration, #start, #help {{ background: {p.ground}; }}
#state {{ font-size: 16px; font-weight: 600; }}
#state[tone="error"] {{ color: {p.error}; }}
#title, #hero, #page, #heading {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-weight: 600; }}
#title {{ font-size: 20px; }}
#hero {{ font-size: 40px; }}
#page {{ font-size: 28px; }}
#heading {{ font-size: 17px; }}
#rule {{ background: {p.soft}; min-height: 1px; max-height: 1px; }}
#calibration QLabel {{ font-size: 18px; }}
#calibration #title {{ font-size: 36px; }}
#subtitle {{ font-weight: 600; }}
#secondary {{ color: {p.muted}; font-size: 13px; }}
QPushButton {{ background: {p.soft}; border: none; border-radius: 8px; padding: 8px 16px; min-height: 18px; }}
QPushButton:hover {{ background: {_mix(p.soft, p.text, 0.08)}; }}
QPushButton:pressed {{ background: {_mix(p.soft, p.text, 0.14)}; }}
QPushButton:disabled {{ color: {p.muted}; }}
QPushButton#primary {{ font-size: 15px; font-weight: 600; padding: 11px 26px; border-radius: 10px;
    background: {p.accent}; color: {p.on_accent}; }}
QPushButton#primary:hover, QPushButton#primary:pressed {{ background: {p.accent_over}; }}
QPushButton#primary:disabled {{ background: {p.soft}; color: {p.muted}; }}
QPushButton#icon {{ font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; font-size: 20px; background: transparent;
    padding: 0; min-width: 44px; max-width: 44px; min-height: 44px; border-radius: 10px; }}
QPushButton#icon[small="true"] {{ font-size: 13px; min-width: 32px; max-width: 32px; min-height: 32px; }}
QPushButton#icon:hover {{ background: {p.soft}; }}
QPushButton#icon:checked {{ background: {p.accent}; color: {p.on_accent}; }}
QPushButton#link {{ background: transparent; color: {p.accent}; text-decoration: underline; font-size: 15px;
    padding: 5px 4px; margin-left: -4px; border-radius: 6px; }}
QPushButton#link:hover {{ color: {p.text}; }}
#choices {{ background: {p.soft}; border-radius: 9px; }}
QPushButton#choice {{ background: transparent; padding: 7px 10px; border-radius: 7px; }}
QPushButton#choice:checked {{ background: {p.accent}; color: {p.on_accent}; font-weight: 600; }}
QRadioButton {{ background: {p.soft}; border: 2px solid {p.soft}; border-radius: 10px; padding: 13px 16px; spacing: 12px;
    font-size: 15px; }}
QRadioButton:checked {{ background: {p.surface}; border-color: {p.accent}; }}
QRadioButton:focus {{ border-color: {p.text}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border: 2px solid {p.line}; border-radius: 9px; }}
QRadioButton::indicator:checked {{ width: 8px; height: 8px; border: 5px solid {p.accent}; background: {p.on_accent}; }}
QComboBox {{ background: {p.soft}; border: 2px solid {p.soft}; border-radius: 8px; padding: 5px 10px; min-height: 20px; }}
QComboBox:hover {{ background: {_mix(p.soft, p.text, 0.08)}; }}
QComboBox:focus {{ border-color: {p.text}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{arrow}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 1px solid {p.line}; outline: none;
    selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding-left: 8px; }}
QSlider {{ min-height: 28px; border: 2px solid transparent; border-radius: 6px; }}
QSlider:focus {{ border-color: {p.text}; }}
QSlider::groove:horizontal {{ height: 4px; background: {p.line}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 16px; margin: -8px 0; background: {p.accent}; border: 2px solid {p.surface}; border-radius: 10px; }}
QPlainTextEdit {{ background: {p.surface}; color: {p.text}; border: none; border-radius: 8px; padding: 12px; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {p.line}; border-radius: 4px; min-height: 32px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; height: 0; }}
QMenu, QToolTip {{ background: {p.surface}; border: 1px solid {p.line}; padding: 4px; }}
QMenu::item {{ padding: 7px 24px; border-radius: 4px; }}
QMenu::item:selected {{ background: {p.accent}; color: {p.on_accent}; }}
"""


def _mix(a: str, b: str, amount: float) -> str:
    first, second = QColor(a), QColor(b)
    pairs = ((first.red(), second.red()), (first.green(), second.green()), (first.blue(), second.blue()))
    return QColor(*(round(x + (y - x) * amount) for x, y in pairs)).name()


def announce(widget: QWidget, text: str) -> None:
    """Para lectores de pantalla: el texto cambia sin que el foco se mueva (WCAG 4.1.3)."""
    if QAccessible.isActive():
        QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(widget, text))


def state_icon(state: ControlState) -> QIcon:
    """Un dibujo distinto por estado, no solo un color: la mano, dos barras, un aro o un aspa."""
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


def app_image(side: int, filled: float) -> QImage:
    """El icono de la aplicación, centrado y ocupando esa parte del lado."""
    image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        margin = side * (1 - filled) / 2
        painter.translate(margin, margin)
        painter.scale(side * filled / 64, side * filled / 64)
        _paint_icon(painter, ControlState.TRACKING)
    return image


def _paint_icon(painter: QPainter, state: ControlState) -> None:
    """Blanco sobre verde: se ve en una barra clara y en una oscura."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(LIGHT.accent))
    painter.drawRoundedRect(QRectF(1, 1, 62, 62), 14, 14)
    pen = QPen(QColor("#FFFFFF"), 8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if state is ControlState.TRACKING:
        paint_hand(painter, QRectF(8, 7, 48, 52), Pose.POINT, Ink("#FFFFFF"))
    elif state is ControlState.FAILED:
        painter.drawLine(21, 21, 43, 43)
        painter.drawLine(43, 21, 21, 43)
    elif state in (ControlState.PAUSED, ControlState.YIELDED_TO_MOUSE):
        painter.drawLine(24, 21, 24, 43)
        painter.drawLine(40, 21, 40, 43)
    else:
        painter.drawEllipse(QRectF(18, 18, 28, 28))
