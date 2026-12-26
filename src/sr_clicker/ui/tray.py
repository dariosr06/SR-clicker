# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Icono en la bandeja: ver el estado, pausar y salir sin la ventana. @spec REQ-06, REQ-10"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..application.control_loop import UiSnapshot
from ..domain.control import ControlState
from .theme import LOOKS, state_icon

STOPPED = (ControlState.PAUSED, ControlState.FAILED)


class Tray(QObject):
    toggle_requested = Signal()
    show_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._icons = {state: state_icon(state) for state in ControlState}
        self._state: ControlState | None = None
        self._untold = 0  # consultas que quedan para que llegue el motivo de una parada
        self.icon = QSystemTrayIcon(self)
        self.menu = QMenu()
        self.toggle = self.menu.addAction("Activar (F8)")
        self.toggle.triggered.connect(self.toggle_requested)
        self.menu.addAction("Mostrar la ventana").triggered.connect(self.show_requested)
        self.menu.addSeparator()
        self.menu.addAction("Salir").triggered.connect(self.quit_requested)
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._clicked)

    def show_snapshot(self, snapshot: UiSnapshot, window_seen: bool) -> None:
        if snapshot.state is not self._state:
            stopped = self._state not in (None, *STOPPED) and snapshot.state in STOPPED
            self._untold = 3 if stopped else 0
            self._state = snapshot.state
            self.icon.setIcon(self._icons[snapshot.state])
            self.icon.setToolTip(f"SR Clicker: {LOOKS[snapshot.state].name}")
            self.toggle.setText("Activar (F8)" if snapshot.state in STOPPED else "Pausar (F8)")
            self.toggle.setEnabled(snapshot.state is not ControlState.FAILED)
        if self._untold and snapshot.notice:
            self._untold = 0
            if not window_seen:
                self.tell("El control se ha parado", snapshot.notice)
        self._untold = max(0, self._untold - 1)

    def tell(self, title: str, text: str) -> None:
        self.icon.showMessage(title, text, self._icons[self._state or ControlState.PAUSED])

    def _clicked(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_requested.emit()
