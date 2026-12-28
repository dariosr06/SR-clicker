# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Une las piezas y arranca la aplicación."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from ..application.control_loop import ControlLoop, UiSnapshot
from ..application.ports import FrameSource, HandTracker, PointerDevice, SettingsStore
from ..application.settings import Appearance, Settings
from ..domain.control import ControlState, ControlStateMachine
from ..domain.geometry import ScreenSize
from ..domain.gestures import GestureInterpreter
from ..domain.pointer import PointerController
from ..domain.result import Err, Ok
from ..domain.smoothing import PointSmoother
from ..infrastructure.camera import OpenCvCamera
from ..infrastructure.camera_names import camera_names
from ..infrastructure.hand_tracker import MediaPipeHandTracker
from ..infrastructure.packaged import SingleInstance, resource
from ..infrastructure.settings_store import JsonSettingsStore, default_path
from ..infrastructure.windows_input import GlobalHotkey, WindowsPointer
from .check import OPTION, check
from .main_window import MainWindow
from .theme import follow_system, set_appearance, state_icon
from .tray import Tray

MODEL = resource("models", "hand_landmarker.task")
CALLED_MS = 300  # cada cuánto se mira si han intentado abrirla otra vez
SAVE_MS = 500  # mover la zona cambia los ajustes muchas veces seguidas


class SrClickerApp(QObject):
    """La ventana, la bandeja, la tecla y el bucle, con un solo camino para salir."""

    def __init__(
        self,
        source: FrameSource,
        tracker: HandTracker,
        pointer: PointerDevice,
        screen: ScreenSize,
        store: SettingsStore,
        cameras: Callable[[], tuple[str, ...]] = tuple,
    ) -> None:
        super().__init__()
        self._store = store
        self._unsaved: Settings | None = None
        self._saving = QTimer(self, singleShot=True, interval=SAVE_MS)
        self._saving.timeout.connect(self._save)
        self.loop: ControlLoop | None = None  # F8 puede llegar antes de tenerlos
        self.window: MainWindow | None = None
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
        warning = registered.message if isinstance(registered, Err) else ""
        settings = store.load()
        set_appearance(settings.appearance)
        self.window = MainWindow(self.loop, warning, settings, cameras)
        self.window.settings_changed.connect(self._settings_changed)
        self.tray = Tray(self)
        self._closed = False
        self.window.refreshed.connect(self._refreshed)
        self.window.hide_requested.connect(self.hide_window)
        self.window.quit_requested.connect(self.quit)
        self.tray.toggle_requested.connect(self._tray_toggled)
        self.tray.show_requested.connect(self.show_window)
        self.tray.quit_requested.connect(self.quit)

    def show(self) -> None:
        """La cámara sigue apagada hasta que se elige una. @spec REQ-22, RNF-08"""
        has_tray = QSystemTrayIcon.isSystemTrayAvailable()
        self.window.options.background.setVisible(has_tray)
        self.window.show()
        self.tray.icon.setVisible(has_tray)

    def _hotkey_pressed(self) -> None:
        """En el hilo de la tecla: no pasa por la ventana, que puede estar atascada. @spec REQ-06"""
        if self.loop is not None and self.window is not None and self.window.started:
            self.loop.toggle()

    def _tray_toggled(self) -> None:
        if self.window.started:
            self.loop.toggle()
        else:
            self.show_window()  # antes hay que elegir la cámara

    def _refreshed(self, snapshot: UiSnapshot) -> None:
        """Con la ayuda delante no se ve el estado: avisa la bandeja, como sin ventana."""
        shown = self.window.stage.isVisible() and not self.window.isMinimized()
        seen = shown and self.window.isActiveWindow()
        self.tray.show_snapshot(snapshot, seen)

    def _settings_changed(self, settings: Settings) -> None:
        """@spec REQ-13"""
        self._unsaved = settings
        self._saving.start()

    def _save(self) -> None:
        if self._unsaved is not None:
            saved = self._store.save(self._unsaved)
            if isinstance(saved, Ok):
                self._unsaved = None
            self.window.unsaved = saved.message if isinstance(saved, Err) else ""

    def hide_window(self) -> None:
        self.window.hide()
        self.tray.tell("SR Clicker sigue funcionando", "La cámara sigue encendida. F8 activa y pausa.")

    def show_window(self) -> None:
        self.window.bring_back()

    def quit(self) -> None:
        self.close()
        QApplication.quit()

    def close(self) -> None:
        """Una sola vez. El icono sigue a la vista hasta que la cámara se ha cerrado."""
        if not self._closed:
            self._closed = True
            self._save()
            self.loop.stop()
            self.hotkey.stop()
            self.tray.icon.hide()


def main() -> int:
    if sys.argv[1:2] == [OPTION] and len(sys.argv) == 4:
        return check(Path(sys.argv[2]), Path(sys.argv[3]))
    instance = SingleInstance()
    if not instance.claim():
        return 0

    qt = QApplication(sys.argv[:1])  # también pide a Windows píxeles reales, sin escalar
    qt.setApplicationName("SR Clicker")
    qt.setStyle("Fusion")
    follow_system(qt)
    set_appearance(Appearance.SYSTEM)
    qt.setQuitOnLastWindowClosed(False)
    qt.setWindowIcon(state_icon(ControlState.TRACKING))
    pointer = WindowsPointer()
    screen = pointer.screen_size()
    code = 0
    if isinstance(screen, Ok):
        app = SrClickerApp(
            OpenCvCamera(), MediaPipeHandTracker(MODEL), pointer, screen.value,
            JsonSettingsStore(default_path()), camera_names,
        )  # fmt: skip
        app.show()
        calls = QTimer(app, interval=CALLED_MS)
        calls.timeout.connect(lambda: app.show_window() if instance.called() else None)
        calls.start()
        code = qt.exec()
        app.close()
    else:
        code = 1
        QMessageBox.critical(None, "SR Clicker", screen.message)
    return code
