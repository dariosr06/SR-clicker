# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La cámara a toda la ventana, con la barra y el panel flotando encima. @spec REQ-06, REQ-10"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QKeyEvent, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .panels import WIDTH, SidePanel
from .preview import PreviewView
from .widgets import Card, OnceButton

GAP, WORDS = 24, 300
GESTURES, ZONE, SETTINGS = "Gestos", "Zona", "Ajustes"
_ICONS = {GESTURES: "\uE815", ZONE: "\uE7A8", SETTINGS: "\uE713"}  # Segoe Fluent Icons, de Windows


class Stage(QWidget):
    panel_opened = Signal(str)

    def __init__(self, pages: dict[str, QWidget]) -> None:
        super().__init__()
        self.setMinimumSize(780, 520)
        self.bar = Card(self, 16)
        self.state, self.hint, self.notice = self._label("state"), self._label("secondary"), self._label("secondary")
        self.toggle = OnceButton("", "primary")
        self.toggle.setMinimumWidth(116)  # «Activar» y «Pausar» ocupan lo mismo
        self.openers = {name: self._opener(name) for name in pages}
        self._fill_bar()
        self.panel = SidePanel(self, pages)
        self.panel.closed.connect(self.close_panel)
        self.preview = PreviewView()
        self.preview.setParent(self)
        self.preview.lower()

    def _label(self, name: str) -> QLabel:
        label = QLabel()
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setFixedWidth(WORDS)
        return label

    def _opener(self, name: str) -> OnceButton:
        button = OnceButton(_ICONS[name], "icon", name)
        button.setToolTip(name)
        button.setCheckable(True)
        button.clicked.connect(lambda on: self.open_panel(name) if on else self.close_panel())
        return button

    def _fill_bar(self) -> None:
        words = QVBoxLayout()
        words.setSpacing(1)
        for label in (self.state, self.hint, self.notice):
            words.addWidget(label)
        row = QHBoxLayout()
        row.setContentsMargins(20, 11, 11, 11)
        row.setSpacing(4)
        row.addLayout(words)
        row.addSpacing(20)
        for opener in self.openers.values():
            row.addWidget(opener)
        row.addSpacing(8)
        row.addWidget(self.toggle)
        self.bar.body.addLayout(row)

    # --- El panel ---

    def open_panel(self, name: str) -> None:
        for other, opener in self.openers.items():
            opener.setChecked(other == name)
        self.panel_opened.emit(name)
        self.panel.open(name)
        self.arrange()

    def close_panel(self) -> None:
        """El foco vuelve al botón que lo abrió, si estaba dentro. @spec RNF-12"""
        used = next((opener for opener in self.openers.values() if opener.isChecked()), None)
        inside = self.panel.isAncestorOf(self.focusWidget()) if self.focusWidget() is not None else False
        for opener in self.openers.values():
            opener.setChecked(False)
        self.panel.hide()
        if inside and used is not None:
            used.setFocus(Qt.FocusReason.OtherFocusReason)
        self.arrange()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and not self.panel.isHidden():
            self.close_panel()
        else:
            super().keyPressEvent(event)

    # --- Colocar ---

    def arrange(self) -> None:
        """La barra, abajo y centrada en lo que deja libre el panel. Si no caben juntos, el panel se
        queda encima de la barra."""
        self.preview.setGeometry(self.rect())
        width = self.bar.body.sizeHint().width()
        height = self.bar.body.heightForWidth(width) - 2 * Card.EDGE  # un aviso largo ocupa más líneas
        width -= 2 * Card.EDGE
        opened = not self.panel.isHidden()
        beside = self.width() - WIDTH - 2 * GAP
        room = beside if opened and beside >= width + GAP else self.width()
        self.bar.place(QRect((room - width) // 2, self.height() - height - GAP, width, height))
        if opened:
            below = GAP if room == beside else height + 2 * GAP
            tall = min(self.height() - GAP - below, self.panel.wanted_height())
            self.panel.place(QRect(self.width() - WIDTH - GAP, GAP, WIDTH, tall))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.arrange()
