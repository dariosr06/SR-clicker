# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Qué hace cada dedo al levantarlo. Se aplica al momento. @spec REQ-18"""

from __future__ import annotations

from collections import Counter

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..domain.gestures import DEFAULT_BINDINGS, Bindings, Finger, FingerAction
from .glove import GlovePose
from .glove_view import ACTIONS, FINGERS, GloveView

EXPLANATION = "Con el índice extendido, levanta otro dedo para hacer clic. Si lo mantienes levantado, arrastras."
SCROLL = "&Desplazar con el puño"
SCROLL_HOW = "Cierra el puño con la palma hacia la cámara y súbelo o bájalo. Ábrelo para parar."
TASK_VIEW = "Ver todas las &ventanas"
TASK_VIEW_HOW = "Levanta índice y meñique enseñando el dorso de la mano. Hace Windows+Tab una vez."
MIDDLE_WARNING = "Con el corazón es más fácil que otro gesto, como teclear, parezca que señalas."


def advice(bindings: Bindings) -> str:
    """Lo que conviene saber de esa elección. Nada de esto la impide."""
    count = Counter(action for action in bindings.values() if action)
    lines = [f"Dos dedos hacen lo mismo: {ACTIONS[action].lower()}." for action, n in count.items() if n > 1]
    if not count:
        lines.append("Ningún dedo hace clic.")
    elif FingerAction.LEFT_CLICK not in count:
        lines.append("Ningún dedo hace el clic izquierdo.")
    if bindings.get(Finger.MIDDLE):
        lines.append(MIDDLE_WARNING)
    return "\n".join(lines)


class FingersDialog(QDialog):
    changed = Signal(object)  # Bindings
    gestures_changed = Signal(bool, bool)  # desplazar y vista de tareas

    def __init__(
        self, bindings: Bindings, parent: QWidget | None = None, scroll: bool = True, task_view: bool = True
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Qué hace cada gesto")
        self.setMinimumWidth(560)
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(12)
        page.addWidget(self._text("Dedos", "subtitle"))
        page.addWidget(self._text(EXPLANATION))
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.setColumnStretch(1, 1)
        self.choices: dict[Finger, QComboBox] = {}
        for row, (finger, name) in enumerate(FINGERS.items()):
            choice = QComboBox()
            for action, text in ACTIONS.items():
                choice.addItem(text, action)
            choice.setAccessibleName(name)
            choice.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            label = QLabel(name)
            label.setBuddy(choice)
            grid.addWidget(label, row, 0)
            grid.addWidget(choice, row, 1)
            self.choices[finger] = choice
        self.glove = GloveView()
        fingers = QHBoxLayout()
        fingers.setSpacing(16)
        fingers.addLayout(grid, 1)
        fingers.addWidget(self.glove)
        page.addLayout(fingers)
        self.advice = self._text("", "secondary")
        self.advice.setMinimumHeight(2 * self.advice.fontMetrics().lineSpacing())  # sin saltos al cambiar
        page.addWidget(self.advice)
        page.addWidget(self._text("Mano entera", "subtitle"))
        self.scroll = self._gesture(page, SCROLL, SCROLL_HOW, GlovePose(), scroll)
        self.task_view = self._gesture(page, TASK_VIEW, TASK_VIEW_HOW, GlovePose(index=1, pinky=1, back=True), task_view)
        page.addSpacing(8)
        self.reset = QPushButton("Valores &por defecto")
        self.reset.setAutoDefault(False)
        self.reset.clicked.connect(self._restore)
        done = QPushButton("&Cerrar")
        done.setObjectName("primary")
        done.setDefault(True)
        done.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addWidget(self.reset)
        buttons.addStretch()
        buttons.addWidget(done)
        page.addLayout(buttons)
        self._show(bindings)
        for choice in self.choices.values():
            choice.currentIndexChanged.connect(self._chosen)

    def _gesture(self, page: QVBoxLayout, name: str, how: str, pose: GlovePose, on: bool) -> QCheckBox:
        """Un dibujo de la postura, la casilla y cómo se hace."""
        picture = GloveView(labelled=False)
        picture.show_pose(pose)
        picture.setAccessibleName("")
        box = QCheckBox(name)
        box.setAccessibleName(name.replace("&", ""))
        box.setAccessibleDescription(how)
        box.setChecked(on)
        box.toggled.connect(self._gestures_chosen)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addStretch()
        words.addWidget(box)
        words.addWidget(self._text(how, "secondary"))
        words.addStretch()
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(picture)
        row.addLayout(words, 1)
        page.addLayout(row)
        return box

    def _text(self, text: str, name: str = "") -> QLabel:
        label = QLabel(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        return label

    def _show(self, bindings: Bindings) -> None:
        order = list(ACTIONS)
        for finger, choice in self.choices.items():
            choice.blockSignals(True)
            choice.setCurrentIndex(order.index(bindings.get(finger)))
            choice.blockSignals(False)
        self.advice.setText(advice(bindings))
        self.glove.show_bindings(bindings)

    def _chosen(self) -> None:
        # Por posición: Qt no garantiza devolver el mismo objeto que se guardó en la lista.
        order = list(ACTIONS)
        bindings = {finger: order[choice.currentIndex()] for finger, choice in self.choices.items()}
        self.advice.setText(advice(bindings))
        self.glove.show_bindings(bindings)
        self.changed.emit(bindings)

    def _gestures_chosen(self) -> None:
        self.gestures_changed.emit(self.scroll.isChecked(), self.task_view.isChecked())

    def _restore(self) -> None:
        self.scroll.setChecked(True)
        self.task_view.setChecked(True)
        self._show(DEFAULT_BINDINGS)
        self.changed.emit(dict(DEFAULT_BINDINGS))
