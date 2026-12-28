# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Lo primero que se ve: elegir cámara y empezar. Hasta entonces la cámara está apagada.
@spec REQ-22, RNF-08"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QScrollArea, QVBoxLayout, QWidget

from .texts import HELP
from .theme import announce
from .widgets import HeroHand, Link, OnceButton, text

LOOK_MS = 2000
NO_CAMERAS = "No encuentro ninguna cámara. Conecta una, o abre Iriun en el móvil y en el PC: aparecerá aquí sola."
PRIVACY = "La cámara se enciende al empezar. Sus imágenes no se guardan ni salen de tu PC."


class StartView(QWidget):
    chosen = Signal(str)  # el nombre de la cámara
    help_requested = Signal()

    def __init__(self, cameras: Callable[[], tuple[str, ...]], favourite: str) -> None:
        super().__init__()
        self._cameras, self._favourite = cameras, favourite
        self._names: tuple[str, ...] | None = None
        self._picked = False  # la ha elegido la persona, no viene marcada
        self.options: list[QRadioButton] = []
        self.setObjectName("start")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.begin = OnceButton("Empezar", "primary")
        self.begin.clicked.connect(self._begin)
        self.help = Link(HELP)
        self.help.clicked.connect(self.help_requested)
        self.problem = text("")
        self.problem.hide()
        self._list = QVBoxLayout()
        self._list.setContentsMargins(0, 0, 0, 0)
        self._list.setSpacing(8)
        self._group = QButtonGroup(self)
        self._group.buttonClicked.connect(self._pick)
        page = QHBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)
        page.addLayout(self._words(), 11)
        page.addWidget(HeroHand(), 9)
        self._timer = QTimer(self, interval=LOOK_MS)
        self._timer.timeout.connect(self.look)
        self.look()

    def _words(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setContentsMargins(64, 40, 56, 40)
        column.setSpacing(0)
        column.addStretch(3)
        column.addWidget(QLabel("Mueve el puntero\ncon la mano", objectName="hero"))  # nunca en más líneas
        column.addSpacing(10)
        column.addWidget(self.help, 0, Qt.AlignmentFlag.AlignLeft)
        column.addSpacing(36)
        column.addWidget(QLabel("¿Qué cámara uso?", objectName="subtitle"))
        column.addSpacing(10)
        inner, area = QWidget(), QScrollArea()
        inner.setLayout(self._list)
        area.setWidget(inner)
        area.setWidgetResizable(True)
        area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._area = area
        column.addWidget(area)
        column.addSpacing(16)
        column.addWidget(self.problem)
        row = QHBoxLayout()
        row.addWidget(self.begin)
        row.addStretch()
        column.addLayout(row)
        column.addStretch(4)
        column.addWidget(text(PRIVACY, "secondary"))
        return column

    # --- Las cámaras ---

    def look(self) -> None:
        """Se repite: al conectar una, aparece sin tocar nada."""
        names = self._cameras()
        if names != self._names:
            preferred = (self.selected(), self._favourite)
            preferred = preferred if self._picked else preferred[::-1]  # la última usada puede llegar tarde
            wanted = next((name for name in (*preferred, *names) if name in names), "")
            focused = any(option.hasFocus() for option in self.options)
            self._names = names
            self._fill(names, wanted)
            if focused and self.options:
                self._group.checkedButton().setFocus()

    def _pick(self) -> None:
        self._picked = True

    def selected(self) -> str:
        """El nombre va aparte: en el texto, un «&» sería un atajo."""
        checked = self._group.checkedButton()
        return checked.property("camera") if checked is not None else ""

    def _fill(self, names: tuple[str, ...], wanted: str) -> None:
        while self._list.count():
            old = self._list.takeAt(0).widget()
            if isinstance(old, QRadioButton):
                self._group.removeButton(old)
            old.hide()
            old.deleteLater()
        self.options = []
        for name in names:
            option = QRadioButton(name.replace("&", "&&"))
            option.setAccessibleName(name)
            option.setProperty("camera", name)
            option.setChecked(name == wanted)
            self._group.addButton(option)
            self._list.addWidget(option)
            self.options.append(option)
        if not names:
            empty = text(NO_CAMERAS)
            self._list.addWidget(empty)
            announce(self, NO_CAMERAS)
        self.begin.setEnabled(bool(names))
        rows = min(3, len(names))
        self._area.setFixedHeight(rows * 58 + 8 if names else 64)

    # --- Empezar ---

    def _begin(self) -> None:
        self.problem.hide()
        self.begin.setText("Abriendo…")
        self.begin.setEnabled(False)
        self.begin.repaint()  # cargar el modelo tarda un momento
        self.chosen.emit(self.selected())
        self.begin.setText("Empezar")
        self.begin.setEnabled(bool(self.options))

    def show_problem(self, message: str) -> None:
        self.problem.setText(message)
        self.problem.show()
        announce(self.problem, message)

    def showEvent(self, event) -> None:  # noqa: N802, ANN001
        super().showEvent(event)
        self.look()
        self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802, ANN001
        super().hideEvent(event)
        self._timer.stop()
