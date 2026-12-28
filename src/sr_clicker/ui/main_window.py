# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ventana principal: el inicio y, después, la cámara con sus mandos.
@spec REQ-06, REQ-08, REQ-10, REQ-15, REQ-22, RNF-12"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QWidget

from ..application.control_loop import ControlLoop, UiSnapshot
from ..application.settings import Appearance, CalibrationProfile, Settings
from ..domain.control import ControlState
from ..domain.geometry import ActiveZone
from ..domain.gestures import Bindings, Finger
from ..domain.result import Err, Ok
from .calibration_view import CalibrationView
from .help_view import HelpView
from .panels import GesturesPanel, SettingsPanel, ZonePanel
from .stage import GESTURES, SETTINGS, ZONE, Stage
from .start_view import StartView
from .texts import FINGERS, describe
from .theme import LOOKS, SCROLLING, announce, set_appearance

VISIBLE_MS, HIDDEN_MS = 33, 250
OTHER_CAMERA = "La calibración es de otra cámara o resolución: uso la zona. Vuelve a calibrar."
FIRST_CAMERA = "0"  # así se guardaba la cámara de una calibración antes de saber su nombre


class MainWindow(QMainWindow):
    """Pregunta al bucle cómo va; nunca trabaja en los hilos de la cámara o del modelo."""

    refreshed = Signal(object)  # UiSnapshot
    settings_changed = Signal(object)  # Settings
    hide_requested = Signal()
    quit_requested = Signal()

    def __init__(
        self,
        loop: ControlLoop,
        warning: str = "",
        settings: Settings | None = None,
        cameras: Callable[[], tuple[str, ...]] = tuple,
    ) -> None:
        super().__init__()
        self._loop, self._warning, self._cameras = loop, warning, cameras
        self.settings = settings or Settings()
        self.unsaved = ""  # por qué no se han guardado los ajustes
        self.remark = ""  # algo que conviene saber y no impide seguir
        self._frame_size: tuple[int, int] | None = None
        self.calibration: CalibrationView | None = None
        self._announced: tuple[str, str] = ("", "")
        self._borrowed_focus: QWidget | None = None
        self.setWindowTitle("SR Clicker")
        self.resize(1216, 684)
        self.gestures = GesturesPanel(self.settings)
        self.zone, self.options = ZonePanel(), SettingsPanel(self.settings, cameras)
        self.stage = Stage({GESTURES: self.gestures, ZONE: self.zone, SETTINGS: self.options})
        self.start_view = StartView(cameras, self.settings.camera)
        self.help = HelpView()
        self.started = False  # ya se ha elegido una cámara
        self.pages = QStackedWidget()
        for page in (self.start_view, self.stage, self.help):
            self.pages.addWidget(page)
        self.setCentralWidget(self.pages)
        self._connect()
        self._apply_clicks()
        self._apply_gestures()
        self._apply_mapping()
        self.start_view.begin.setFocus()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(HIDDEN_MS)
        self.refresh()

    def _connect(self) -> None:
        self.start_view.chosen.connect(self._begin)
        self.start_view.help_requested.connect(self._open_help)
        self.gestures.help_requested.connect(self._open_help)
        self.help.closed.connect(self._close_help)
        self.stage.toggle.clicked.connect(self._toggle)
        self.stage.panel_opened.connect(self._panel_opened)
        self.stage.preview.zone_dragged.connect(self._show_zone)
        self.stage.preview.zone_edited.connect(self._set_zone)
        self.gestures.clicks_changed.connect(self._set_clicks)
        self.gestures.bindings_changed.connect(self._set_bindings)
        self.gestures.whole_changed.connect(self._set_gestures)
        self.zone.zone_dragged.connect(self._show_zone)
        self.zone.zone_edited.connect(self._set_zone)
        self.zone.calibrate_requested.connect(self._calibrate)
        self.zone.forget_requested.connect(lambda: self._set_calibration(None))
        self.options.camera_changed.connect(self._set_camera)
        self.options.mirror_changed.connect(self._set_mirror)
        self.options.appearance_changed.connect(self._set_appearance)
        self.options.hide_requested.connect(self.hide_requested)

    # --- La cámara ---

    def _begin(self, camera: str) -> None:
        """Enciende la cámara elegida. @spec REQ-22, RNF-08"""
        self._loop.use_camera(camera)
        started = self._loop.start()
        if isinstance(started, Err):
            self.start_view.show_problem(started.message)
        else:
            self.enter(camera)

    def enter(self, camera: str) -> None:
        self._name_old_calibration(camera)
        if camera != self.settings.camera:
            self._change(camera=camera)
        self._apply_mapping()
        self.started = True
        self.pages.setCurrentWidget(self.stage)
        self.stage.toggle.setFocus()
        self.refresh()

    def _name_old_calibration(self, camera: str) -> None:
        """Las de antes eran de «la primera cámara»: si es esta, siguen valiendo. @spec REQ-09"""
        old = self.settings.calibration
        if old is not None and old.camera == FIRST_CAMERA and self._cameras()[:1] == (camera,):
            self._change(calibration=replace(old, camera=camera))

    def _set_camera(self, camera: str) -> None:
        """@spec REQ-22"""
        if camera != self.settings.camera:
            self._loop.use_camera(camera)
            self._name_old_calibration(camera)
            self._frame_size = None
            self._change(camera=camera)
            self._apply_mapping()
            self.refresh()

    def _panel_opened(self, name: str) -> None:
        if name == SETTINGS:
            self.options.show_cameras(self.settings.camera)

    # --- La ayuda ---

    def _open_help(self) -> None:
        """Si se está controlando el puntero, sigue: así se prueba cada gesto leyéndolo. @spec REQ-23"""
        self.help.show_settings(self.settings)
        self.pages.setCurrentWidget(self.help)
        self.help.leave.setFocus()

    def _close_help(self) -> None:
        """Se vuelve a donde se estaba, con el foco en el texto que la abrió."""
        self.pages.setCurrentWidget(self.stage if self.started else self.start_view)
        (self.gestures if self.started else self.start_view).help.setFocus()

    # --- Órdenes ---

    def _toggle(self) -> None:
        self._loop.toggle()  # como F8: si se acaba de parar solo, no lo vuelve a activar
        self.refresh()

    def _set_zone(self, zone: ActiveZone) -> None:
        """La aplica. Mientras se arrastra solo se dibuja: si se arrastra con el propio dedo, mover
        la zona movería el puntero, y el puntero otra vez la zona."""
        self._change(zone=zone)
        self._apply_mapping()

    def _show_zone(self, zone: ActiveZone) -> None:
        """Un solo sitio para los tres modos de cambiarla: arrastrar, teclas y deslizadores."""
        profile = self._profile()
        self.stage.preview.show_zone(zone, self.settings.mirror, profile.corners if profile else ())
        self.zone.show_zone(zone, self.settings.mirror)

    def _change(self, **fields: Any) -> None:
        self.settings = replace(self.settings, **fields)
        self.settings_changed.emit(self.settings)

    def _set_mirror(self, on: bool) -> None:
        self._change(mirror=on)
        self._apply_mapping()

    def _set_clicks(self, on: bool) -> None:
        self._change(clicks=on)
        self._apply_clicks()

    def _set_bindings(self, bindings: Bindings) -> None:
        """@spec REQ-18"""
        self._change(bindings=bindings)
        self._apply_clicks()

    def _apply_clicks(self) -> None:
        self._loop.set_clicks(self.settings.clicks, self.settings.bindings)
        used = self.settings.bindings if self.settings.clicks else {}
        self.stage.preview.show_bindings(used)
        self.stage.openers[GESTURES].setAccessibleDescription(describe(used))

    def _set_gestures(self, scroll: bool, task_view: bool, inverted: bool) -> None:
        self._change(scroll=scroll, task_view=task_view, scroll_inverted=inverted)
        self._apply_gestures()

    def _apply_gestures(self) -> None:
        """@spec REQ-19, REQ-20"""
        self._loop.set_gestures(self.settings.scroll, self.settings.task_view, self.settings.scroll_inverted)

    def _set_appearance(self, appearance: Appearance) -> None:
        """@spec REQ-21"""
        self._change(appearance=appearance)
        set_appearance(appearance)

    # --- Calibración ---

    def _profile(self) -> CalibrationProfile | None:
        """La calibración, solo si es de esta cámara y con este tamaño de imagen. @spec REQ-09"""
        profile = self.settings.calibration
        same = profile is not None and profile.camera == self.settings.camera and profile.size == self._frame_size
        return profile if same else None

    def _set_calibration(self, profile: CalibrationProfile | None) -> None:
        self._change(calibration=profile)
        self._apply_mapping()
        if profile is None:
            self.zone.calibrate.setFocus()

    def _apply_mapping(self) -> None:
        profile = self._profile()
        mapper = profile.mapper() if profile else None
        if isinstance(mapper, Ok):
            self._loop.set_calibration(mapper.value)
        else:
            self._loop.set_zone(self.settings.zone, self.settings.mirror)
        self.zone.show_calibrated(profile is not None)
        self.stage.arrange()  # el panel cambia de alto
        other = self.settings.calibration is not None and self._frame_size is not None and profile is None
        self.remark = OTHER_CAMERA if other else ""
        self._show_zone(self.settings.zone)

    def _calibrate(self) -> None:
        """@spec REQ-09"""
        self.remark = ""
        started = self._loop.start_calibration()
        self.zone.calibrate.setEnabled(False)  # una sola a la vez; `refresh` lo vuelve a habilitar
        if isinstance(started, Err):
            self.remark = started.message
        elif self._frame_size is not None:
            self.calibration = CalibrationView(
                self._loop, self.settings.mirror, self.settings.camera, self._frame_size
            )
            self.calibration.calibrated.connect(self._set_calibration)
            self.calibration.closed.connect(self._calibration_closed)
            self.calibration.showFullScreen()
            self.calibration.activateWindow()

    def _calibration_closed(self) -> None:
        if self.calibration is not None:
            self.calibration.deleteLater()
            self.calibration = None
            self.activateWindow()

    # --- Pintar ---

    def refresh(self) -> None:
        self._timer.setInterval(VISIBLE_MS if self.isVisible() and not self.isMinimized() else HIDDEN_MS)
        snapshot = self._loop.snapshot()
        size = snapshot.frame.image.shape[1::-1] if snapshot.frame else None
        if size is not None and size != self._frame_size:
            self._frame_size = size
            self._apply_mapping()
        self._tell(snapshot)
        running = snapshot.state not in (ControlState.PAUSED, ControlState.FAILED)
        self.stage.toggle.setText("Pausar" if running else "Activar")
        busy = snapshot.state in (ControlState.FAILED, ControlState.CALIBRATING) or self.calibration is not None
        self.zone.calibrate.setEnabled(snapshot.frame is not None and not busy)
        self._enable_toggle(snapshot.state is not ControlState.FAILED and not self._warning)
        self.options.numbers.setText(self._numbers(snapshot))
        if self.stage.isVisible():
            self.stage.preview.show_snapshot(snapshot)
        self.refreshed.emit(snapshot)

    def _tell(self, snapshot: UiSnapshot) -> None:
        """El estado y, debajo, qué hacer o qué pasa."""
        stage, look = self.stage, SCROLLING if snapshot.scrolling else LOOKS[snapshot.state]
        notice = snapshot.notice or self._warning or _lower(snapshot.clicks_blocked) or self.unsaved or self.remark
        if (look.name, notice) != self._announced:
            self._announced = (look.name, notice)
            stage.state.setText(look.name)
            stage.state.setProperty("tone", look.tone)
            stage.state.style().polish(stage.state)  # Qt no repasa el estilo al cambiar una propiedad
            stage.hint.setText(look.hint)
            stage.hint.setVisible(not notice)
            stage.notice.setText(notice)
            stage.notice.setVisible(bool(notice))
            stage.arrange()
            if self.started:
                announce(stage.state, f"{look.name}. {notice or look.hint}")

    def _enable_toggle(self, on: bool) -> None:
        """Qt pasa el foco al siguiente control al deshabilitar el botón: se lo devuelve después."""
        toggle = self.stage.toggle
        if toggle.isEnabled() and not on and self.focusWidget() is toggle:
            toggle.setEnabled(False)
            self._borrowed_focus = self.focusWidget()
        elif not toggle.isEnabled() and on:
            toggle.setEnabled(True)
            if self._borrowed_focus is not None and self.focusWidget() is self._borrowed_focus:
                toggle.setFocus()
            self._borrowed_focus = None
        toggle.setEnabled(on)

    def _numbers(self, snapshot: UiSnapshot) -> str:
        parts = []
        if snapshot.state is not ControlState.FAILED and snapshot.fps:
            parts.append(f"{snapshot.fps:.0f} imágenes por segundo")
        if snapshot.hand is not None and snapshot.own_ms:
            parts.append(f"{snapshot.own_ms:.0f} ms de proceso")
        if snapshot.hand is not None:
            parts.append(f"mano {snapshot.hand.handedness.value}")
        return ", ".join(parts)

    def bring_back(self) -> None:
        """Delante y como estaba: si llenaba la pantalla, la sigue llenando. @spec REQ-24"""
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """La X cierra del todo: la cámara no puede quedarse encendida sin que se note. @spec RNF-08"""
        event.accept()
        self.quit_requested.emit()


def _lower(blocked: tuple[Finger, ...]) -> str:
    names = " y ".join(f"el {FINGERS[finger].lower()}" for finger in blocked)
    return f"Baja {names} para poder hacer clic." if blocked else ""
