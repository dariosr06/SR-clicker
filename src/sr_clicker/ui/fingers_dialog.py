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

FINGERS = {Finger.THUMB: "Pulgar", Finger.MIDDLE: "Corazón", Finger.PINKY: "Meñique"}
ACTIONS: dict[FingerAction | None, str] = {
    None: "Nada",
    FingerAction.LEFT_CLICK: "Clic izquierdo",
    FingerAction.DOUBLE_CLICK: "Doble clic",
    FingerAction.RIGHT_CLICK: "Clic derecho",
    FingerAction.MIDDLE_CLICK: "Botón central",
}
EXPLANATION = (
    "Levantar el dedo hace la acción y mantenerlo levantado sirve para arrastrar. El índice siempre "
    "mueve el puntero y el anular tiene que estar doblado. Un dedo con «Doble clic» "
    "lo hace de una vez, sin dar dos toques."
)
SCROLL = "&Puño cerrado: desplazar al subirlo o bajarlo"
TASK_VIEW = "Gesto de &rock: ver todas las ventanas (Windows+Tab)"
HAND_HINT = (
    "Los dos se hacen con la palma hacia la cámara. Para el de rock, saca el índice y el meñique a la vez, "
    "desde el puño: si ya estabas señalando, levantar el meñique es su clic."
)
MIDDLE_WARNING = "Con el corazón es más fácil que otro gesto, como teclear, parezca que señalas."


def describe(bindings: Bindings) -> str:
    """«Pulgar: clic izquierdo», una línea por dedo que hace algo."""
    used = [f"{name}: {ACTIONS[bindings[f]].lower()}" for f, name in FINGERS.items() if bindings.get(f)]
    return "\n".join(used) or "Ningún dedo hace clic."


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
        self.setMinimumWidth(460)
        page = QVBoxLayout(self)
        page.setContentsMargins(24, 24, 24, 24)
        page.setSpacing(16)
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
        page.addLayout(grid)
        self.advice = self._text("")
        self.advice.setMinimumHeight(3 * self.advice.fontMetrics().lineSpacing())  # sin saltos al cambiar
        page.addWidget(self.advice)
        self.scroll, self.task_view = QCheckBox(SCROLL), QCheckBox(TASK_VIEW)
        for box, on in ((self.scroll, scroll), (self.task_view, task_view)):
            box.setAccessibleName(box.text().replace("&", ""))
            box.setChecked(on)
            box.toggled.connect(self._gestures_chosen)
            page.addWidget(box)
        page.addWidget(self._text(HAND_HINT))
        self.reset = QPushButton("&Valores por defecto")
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

    def _text(self, text: str) -> QLabel:
        label = QLabel(text)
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

    def _chosen(self) -> None:
        # Por posición: Qt no garantiza devolver el mismo objeto que se guardó en la lista.
        order = list(ACTIONS)
        bindings = {finger: order[choice.currentIndex()] for finger, choice in self.choices.items()}
        self.advice.setText(advice(bindings))
        self.changed.emit(bindings)

    def _gestures_chosen(self) -> None:
        self.gestures_changed.emit(self.scroll.isChecked(), self.task_view.isChecked())

    def _restore(self) -> None:
        self.scroll.setChecked(True)
        self.task_view.setChecked(True)
        self._show(DEFAULT_BINDINGS)
        self.changed.emit(dict(DEFAULT_BINDINGS))
