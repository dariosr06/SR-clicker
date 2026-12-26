# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Une las piezas y arranca la aplicación."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from ..application.control_loop import ControlLoop, UiSnapshot
from ..application.ports import FrameSource, HandTracker, PointerDevice
from ..domain.control import ControlState, ControlStateMachine
from ..domain.geometry import ScreenSize
from ..domain.gestures import GestureInterpreter
from ..domain.pointer import PointerController
from ..domain.result import Err, Ok, Result
from ..domain.smoothing import PointSmoother
from ..infrastructure.camera import OpenCvCamera
from ..infrastructure.hand_tracker import MediaPipeHandTracker
from ..infrastructure.windows_input import GlobalHotkey, WindowsPointer
from .main_window import MainWindow
from .theme import STYLE, state_icon
from .tray import Tray

MODEL = Path(__file__).resolve().parents[3] / "models" / "hand_landmarker.task"


class SrClickerApp(QObject):
    """La ventana, la bandeja, la tecla y el bucle, con un solo camino para salir."""

    def __init__(
        self, source: FrameSource, tracker: HandTracker, pointer: PointerDevice, screen: ScreenSize
    ) -> None:
        super().__init__()
        self.loop: ControlLoop | None = None  # F8 puede llegar antes de tenerlo
        self.hotkey = GlobalHotkey(self._hotkey_pressed)
        registered = self.hotkey.start()
        self.loop = ControlLoop(
            source, tracker, pointer,
            PointerController(
                PointSmoother(screen),
                ControlStateMachine(hotkey_ready=isinstance(registered, Ok)),
                gestures=GestureInterpreter(),
            ),
        )  # fmt: skip
        self.window = MainWindow(self.loop, registered.message if isinstance(registered, Err) else "")
        self.tray = Tray(self)
        self._closed = False
        self.window.refreshed.connect(self._refreshed)
        self.window.hide_requested.connect(self.hide_window)
        self.window.quit_requested.connect(self.quit)
        self.tray.toggle_requested.connect(self.loop.toggle)
        self.tray.show_requested.connect(self.show_window)
        self.tray.quit_requested.connect(self.quit)

    def start(self) -> Result[None]:
        started = self.loop.start()
        if isinstance(started, Ok):
            has_tray = QSystemTrayIcon.isSystemTrayAvailable()
            self.window.hide_button.setVisible(has_tray)
            self.window.show()
            self.window.refresh()
            self.tray.icon.setVisible(has_tray)
        return started

    def _hotkey_pressed(self) -> None:
        """En el hilo de la tecla: no pasa por la ventana, que puede estar atascada. @spec REQ-06"""
        if self.loop is not None:
            self.loop.toggle()

    def _refreshed(self, snapshot: UiSnapshot) -> None:
        seen = self.window.isActiveWindow() and self.window.isVisible() and not self.window.isMinimized()
        self.tray.show_snapshot(snapshot, seen)

    def hide_window(self) -> None:
        self.window.hide()
        self.tray.tell("SR Clicker sigue funcionando", "La cámara sigue encendida. F8 activa y pausa.")

    def show_window(self) -> None:
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def quit(self) -> None:
        self.close()
        QApplication.quit()

    def close(self) -> None:
        """Una sola vez. El icono sigue a la vista hasta que la cámara se ha cerrado."""
        if not self._closed:
            self._closed = True
            self.loop.stop()
            self.hotkey.stop()
            self.tray.icon.hide()


def main() -> int:
    qt = QApplication(sys.argv[:1])  # también pide a Windows píxeles reales, sin escalar
    qt.setApplicationName("SR Clicker")
    qt.setStyle("Fusion")
    qt.setStyleSheet(STYLE)
    qt.setQuitOnLastWindowClosed(False)
    qt.setWindowIcon(state_icon(ControlState.TRACKING))
    pointer = WindowsPointer()
    screen = pointer.screen_size()
    code = 0
    if isinstance(screen, Ok):
        app = SrClickerApp(OpenCvCamera(), MediaPipeHandTracker(MODEL), pointer, screen.value)
        started = app.start()
        code = qt.exec() if isinstance(started, Ok) else 1
        problem = started.message if isinstance(started, Err) else ""
        app.close()
    else:
        code, problem = 1, screen.message
    if problem:
        QMessageBox.critical(None, "SR Clicker", problem)
    return code
