# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cómo se usa: todos los gestos con su dibujo, y lo demás que conviene saber. @spec REQ-23"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QShowEvent
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from ..application.settings import Settings
from ..domain.gestures import Finger, FingerAction
from .hand_art import CHAINS, INDEX, PINKY, Pose
from .texts import ACTIONS, FINGERS, HELP, SCROLL, TASK_VIEW, TASK_VIEW_HOW, scroll_way
from .widgets import Button, HandPicture, text

PICTURE = (84, 110)
READING = 1216  # más ancho, las líneas se hacen largas de leer
MOVE, MOVE_HOW = "Mover el puntero", "Levanta el índice y recoge el corazón y el anular. El puntero sigue la punta."
OFF = "Ahora está apagado. Se enciende en Gestos."
NOTHING = "Ahora no hace nada. Se elige en Gestos."
CLICK_HOW = {
    Finger.THUMB: "Sin bajar el índice, levanta el pulgar y vuelve a bajarlo.",
    Finger.MIDDLE: "Sin bajar el índice, levanta el corazón y vuelve a bajarlo.",
    Finger.PINKY: "Sin bajar el índice, levanta el meñique y vuelve a bajarlo.",
}
SCROLL_HOW = "Cierra el puño con la palma hacia la cámara y muévelo. Cuanto más lo alejes, más rápido va. Ábrelo para parar."
MORE = (
    ("Doble clic", "Dos clics seguidos en menos de un segundo. También puedes dárselo a un dedo en Gestos."),
    ("Arrastrar", "Deja levantado el dedo que hace clic, mueve la mano y bájalo para soltar."),
    ("Activar y pausar", "Pulsa F8 desde cualquier programa, aunque no veas esta ventana."),
    ("Usar el ratón", "Muévelo cuando quieras. Tu mano vuelve a mandar un segundo después de soltarlo."),
    ("Llegar a toda la pantalla", "El recuadro de la cámara es tu pantalla entera. Muévelo o cambia su tamaño en Zona."),
    ("Ajustarlo a tu sitio", "En Zona, «Calibrar» te pide señalar las cuatro esquinas de la pantalla."),
)


class HelpView(QWidget):
    closed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("help")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.names: dict[Pose, QLabel] = {}
        self.ways: dict[Pose, QLabel] = {}
        self.leave = Button("Volver")
        self.leave.setToolTip("Volver (Esc)")
        self.leave.clicked.connect(self.closed)
        top = QWidget()
        top.setMaximumWidth(READING)
        head = QHBoxLayout(top)
        head.setContentsMargins(40, 24, 40, 16)
        head.addWidget(text(HELP, "page"), 1)
        head.addWidget(self.leave)
        inner = QWidget()
        inner.setMaximumWidth(READING)
        body = QVBoxLayout(inner)
        body.setContentsMargins(40, 8, 40, 40)
        body.setSpacing(28)
        body.addLayout(self._gestures())
        body.addWidget(QFrame(objectName="rule"))
        body.addLayout(self._more())
        body.addStretch()
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.area.setAccessibleName(HELP)  # con el foco, las flechas la desplazan
        self.area.setWidget(inner)
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addWidget(top)
        page.addWidget(self.area, 1)
        self.show_settings(Settings())

    def _gestures(self) -> QGridLayout:
        fingers = {Pose.THUMB: Finger.THUMB, Pose.PINKY: Finger.PINKY, Pose.MIDDLE: Finger.MIDDLE}
        pictures = {Pose.POINT: (INDEX,), **{pose: (CHAINS[finger],) for pose, finger in fingers.items()}}
        pictures |= {Pose.FIST: (), Pose.ROCK: (INDEX, PINKY)}
        grid = _two_columns(28)
        for place, (pose, active) in enumerate(pictures.items()):
            self.names[pose], self.ways[pose] = text("", "heading"), text("")
            row = QHBoxLayout()
            row.setSpacing(20)
            row.addWidget(HandPicture(pose, active, PICTURE), 0, Qt.AlignmentFlag.AlignTop)
            row.addLayout(_words(self.names[pose], self.ways[pose]), 1)
            grid.addLayout(row, place // 2, place % 2)
        return grid

    def _more(self) -> QGridLayout:
        grid = _two_columns(20)
        for place, (name, how) in enumerate(MORE):
            grid.addLayout(_words(text(name, "subtitle"), text(how)), place // 2, place % 2)
        return grid

    def show_settings(self, settings: Settings) -> None:
        """Lo que hace cada gesto ahora mismo, no lo que hacía al instalarlo. @spec REQ-18, REQ-23"""
        self._tell(Pose.POINT, MOVE, MOVE_HOW)
        for pose, finger in ((Pose.THUMB, Finger.THUMB), (Pose.PINKY, Finger.PINKY), (Pose.MIDDLE, Finger.MIDDLE)):
            action: FingerAction | None = settings.bindings.get(finger)
            name = ACTIONS[action] if action else FINGERS[finger]
            how = NOTHING if action is None else CLICK_HOW[finger]
            self._tell(pose, name, how if settings.clicks or action is None else f"{how} {OFF}")
        way = f"{SCROLL_HOW} {scroll_way(settings.scroll_inverted)}"
        self._tell(Pose.FIST, SCROLL, way if settings.scroll else f"{way} {OFF}")
        rock = f"{TASK_VIEW_HOW} Es como pulsar Windows+Tab, una vez por gesto."
        self._tell(Pose.ROCK, TASK_VIEW, rock if settings.task_view else f"{rock} {OFF}")

    def _tell(self, pose: Pose, name: str, how: str) -> None:
        self.names[pose].setText(name)
        self.ways[pose].setText(how)

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        """Qt pone la letra al enseñarla y guarda los altos de antes: sin esto, la primera vez cortaba texto."""
        super().showEvent(event)
        body = self.area.widget().layout()
        body.invalidate()
        body.activate()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.closed.emit()
        else:
            super().keyPressEvent(event)


def _two_columns(gap: int) -> QGridLayout:
    grid = QGridLayout()
    grid.setHorizontalSpacing(40)
    grid.setVerticalSpacing(gap)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    return grid


def _words(name: QLabel, how: QLabel) -> QVBoxLayout:
    column = QVBoxLayout()
    column.setSpacing(4)
    column.addWidget(name)
    column.addWidget(how)
    column.addStretch()
    return column
