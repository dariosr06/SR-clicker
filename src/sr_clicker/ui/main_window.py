# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ventana principal. @spec REQ-06, REQ-08, REQ-10, REQ-15, RNF-12"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QMouseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..application.control_loop import ControlLoop, UiSnapshot
from ..application.settings import CalibrationProfile, Settings
from ..domain.control import ControlState
from ..domain.geometry import MAX_ZONE_SIDE, MIN_ZONE_SIDE, ActiveZone, ImagePoint
from ..domain.gestures import Bindings, Finger
from ..domain.result import Err, Ok
from .calibration_view import CalibrationView
from .fingers_dialog import FINGERS, FingersDialog, describe
from .preview import PreviewView
from .theme import LOOKS, SCROLLING, announce

VISIBLE_MS, HIDDEN_MS = 33, 250
OTHER_CAMERA = "La calibración es de otra cámara o resolución: uso la zona. Vuelve a calibrar."


class _Once:
    """Un doble clic cuenta como uno solo: si un dedo hace doble clic, «Pausar» pausaría y
    volvería a activar. @spec REQ-06, REQ-18"""

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        event.accept()


class OnceButton(_Once, QPushButton): ...


class OnceCheckBox(_Once, QCheckBox): ...


class MainWindow(QMainWindow):
    """Pregunta al bucle cómo va; nunca trabaja en los hilos de la cámara o del modelo."""

    refreshed = Signal(object)  # UiSnapshot
    settings_changed = Signal(object)  # Settings
    hide_requested = Signal()
    quit_requested = Signal()

    def __init__(
        self, loop: ControlLoop, warning: str = "", settings: Settings | None = None, camera: str = "0"
    ) -> None:
        super().__init__()
        self._loop, self._warning = loop, warning
        self.settings, self._camera = settings or Settings(), camera
        self.unsaved = ""  # por qué no se han guardado los ajustes
        self.remark = ""  # algo que conviene saber y no impide seguir
        self._frame_size: tuple[int, int] | None = None
        self.calibration: CalibrationView | None = None
        self._announced: tuple[str, str] = ("", "")
        self._borrowed_focus: QWidget | None = None
        self.setWindowTitle("SR Clicker")
        self.setMinimumWidth(780)  # la altura mínima la pone el contenido
        self.resize(1000, 540)
        self.preview = PreviewView()
        self.preview.show_zone(self.settings.zone, self.settings.mirror)
        self.preview.zone_dragged.connect(self._show_zone)
        self.preview.zone_edited.connect(self._set_zone)
        self.state = self._label("state")
        self.notice = self._label("")
        self.numbers = self._label("secondary")
        self.toggle = OnceButton()
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        self.clicks = self._check("&Clics con los dedos", self.settings.clicks, self._set_clicks)
        self.fingers_text = self._label("secondary")
        self.fingers = QPushButton("&Gestos…")
        self.fingers.setAccessibleName("Elegir qué hace cada gesto")
        self.fingers.clicked.connect(self._choose_fingers)
        self.calibrate = QPushButton("Cali&brar…")
        self.calibrate.clicked.connect(self._calibrate)
        self.forget = QPushButton("&Quitar la calibración")
        self.forget.clicked.connect(lambda: self._set_calibration(None))
        self.mirror = self._check("Imagen en &espejo", self.settings.mirror, self._set_mirror)
        self.size_slider, size_label = self._slider("&Tamaño de la zona", MIN_ZONE_SIDE, MAX_ZONE_SIDE)
        self.x_slider, x_label = self._slider("&Posición horizontal", 0, 1)
        self.y_slider, y_label = self._slider("Posición &vertical", 0, 1)
        self.hide_button = QPushButton("&Ocultar en la bandeja")
        self.hide_button.clicked.connect(self.hide_requested)

        panel = QWidget()
        panel.setObjectName("panel")
        panel.setFixedWidth(300)
        column = QVBoxLayout(panel)
        column.setContentsMargins(16, 16, 16, 16)
        column.setSpacing(8)
        choices = QHBoxLayout()
        choices.addWidget(self.fingers)
        choices.addWidget(self.calibrate)
        self.zone_box, self.calibrated_box = QWidget(), QWidget()
        calibrated_text = self._label("")
        calibrated_text.setText("Zona calibrada con tus cuatro esquinas.")
        for box, widgets in (
            (self.zone_box, (size_label, self.size_slider, x_label, self.x_slider, y_label, self.y_slider)),
            (self.calibrated_box, (calibrated_text, self.forget)),
        ):
            inner = QVBoxLayout(box)
            inner.setContentsMargins(0, 0, 0, 0)
            inner.setSpacing(8)
            for widget in widgets:
                inner.addWidget(widget)
        for widget in (self.toggle, self.clicks, self.fingers_text, self.mirror):
            column.addWidget(widget)
        column.addLayout(choices)
        column.addWidget(self.zone_box)
        column.addWidget(self.calibrated_box)
        column.addStretch()
        column.addWidget(self.hide_button)

        body = QHBoxLayout()
        body.setSpacing(16)
        left = QVBoxLayout()
        left.addWidget(self.preview, 1)
        left.addWidget(self.numbers)
        body.addLayout(left, 1)
        body.addWidget(panel)
        central = QWidget()
        page = QVBoxLayout(central)
        page.setContentsMargins(16, 16, 16, 16)
        page.setSpacing(8)
        page.addWidget(self.state)
        page.addWidget(self.notice)
        page.addLayout(body, 1)
        self.setCentralWidget(central)
        order = (
            self.toggle, self.clicks, self.mirror, self.fingers, self.calibrate, self.size_slider,
            self.x_slider, self.y_slider, self.forget, self.preview, self.hide_button,
        )  # fmt: skip
        for before, after in zip(order, order[1:]):
            self.setTabOrder(before, after)
        self.toggle.setFocus()
        self._apply_clicks()
        self._apply_gestures()
        self._apply_mapping()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(HIDDEN_MS)
        self.refresh()

    # --- Piezas ---

    def _label(self, name: str) -> QLabel:
        label = QLabel()
        label.setObjectName(name)
        label.setWordWrap(True)
        return label

    def _check(self, text: str, on: bool, changed: Callable[[bool], None]) -> QCheckBox:
        box = OnceCheckBox(text)
        box.setAccessibleName(text.replace("&", ""))
        box.setChecked(on)
        box.toggled.connect(changed)
        return box

    def _slider(self, text: str, low: float, high: float) -> tuple[QSlider, QLabel]:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(round(low * 100), round(high * 100))
        slider.setSingleStep(2)
        slider.setAccessibleName(text.replace("&", ""))
        slider.valueChanged.connect(lambda _value: self._slider_moved(slider))
        slider.sliderReleased.connect(lambda: self._set_zone(self.preview.zone))
        label = QLabel(text)
        label.setBuddy(slider)
        return slider, label

    # --- Órdenes ---

    def _toggle(self) -> None:
        self._loop.toggle()  # como F8: si se acaba de parar solo, no lo vuelve a activar
        self.refresh()

    def _slider_moved(self, slider: QSlider) -> None:
        value, zone = slider.value() / 100, self.preview.zone
        if slider is self.size_slider:
            zone = zone.resized(value, value)
        elif slider is self.x_slider:
            zone = zone.moved_to(ImagePoint(1 - value if self.mirror.isChecked() else value, zone.center.y))
        else:
            zone = zone.moved_to(ImagePoint(zone.center.x, value))
        (self._show_zone if slider.isSliderDown() else self._set_zone)(zone)

    def _set_zone(self, zone: ActiveZone) -> None:
        """La aplica. Mientras se arrastra solo se dibuja: si se arrastra con el propio dedo, mover
        la zona movería el puntero, y el puntero otra vez la zona."""
        self._change(zone=zone)
        self._apply_mapping()

    def _show_zone(self, zone: ActiveZone) -> None:
        """Un solo sitio para los tres modos de cambiarla: arrastrar, teclas y deslizadores."""
        mirror = self.mirror.isChecked()
        profile = self._profile()
        self.preview.show_zone(zone, mirror, profile.corners if profile else ())
        x = 1 - zone.center.x if mirror else zone.center.x
        margin = round(zone.width * 50)
        for slider, value in ((self.size_slider, zone.width), (self.x_slider, x), (self.y_slider, zone.center.y)):
            slider.blockSignals(True)
            if slider is not self.size_slider:
                slider.setRange(margin, 100 - margin)
            slider.setValue(round(value * 100))
            slider.blockSignals(False)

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
        self.fingers_text.setText(describe(self.settings.bindings))

    def _set_gestures(self, scroll: bool, task_view: bool) -> None:
        self._change(scroll=scroll, task_view=task_view)
        self._apply_gestures()

    def _apply_gestures(self) -> None:
        """@spec REQ-19, REQ-20"""
        self._loop.set_gestures(self.settings.scroll, self.settings.task_view)

    def _choose_fingers(self) -> None:
        dialog = FingersDialog(self.settings.bindings, self, self.settings.scroll, self.settings.task_view)
        dialog.changed.connect(self._set_bindings)
        dialog.gestures_changed.connect(self._set_gestures)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    # --- Calibración ---

    def _profile(self) -> CalibrationProfile | None:
        """La calibración, solo si es de esta cámara y con este tamaño de imagen. @spec REQ-09"""
        profile = self.settings.calibration
        same = profile is not None and profile.camera == self._camera and profile.size == self._frame_size
        return profile if same else None

    def _set_calibration(self, profile: CalibrationProfile | None) -> None:
        self._change(calibration=profile)
        self._apply_mapping()
        if profile is None:
            self.calibrate.setFocus()

    def _apply_mapping(self) -> None:
        profile = self._profile()
        mapper = profile.mapper() if profile else None
        if isinstance(mapper, Ok):
            self._loop.set_calibration(mapper.value)
        else:
            self._loop.set_zone(self.settings.zone, self.settings.mirror)
        self.zone_box.setVisible(profile is None)
        self.calibrated_box.setVisible(profile is not None)
        other = self.settings.calibration is not None and self._frame_size is not None and profile is None
        self.remark = OTHER_CAMERA if other else ""
        self._show_zone(self.settings.zone)

    def _calibrate(self) -> None:
        """@spec REQ-09"""
        self.remark = ""
        started = self._loop.start_calibration()
        self.calibrate.setEnabled(False)  # una sola a la vez; `refresh` lo vuelve a habilitar
        if isinstance(started, Err):
            self.remark = started.message
        elif self._frame_size is not None:
            self.calibration = CalibrationView(self._loop, self.settings.mirror, self._camera, self._frame_size)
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
        look = SCROLLING if snapshot.scrolling else LOOKS[snapshot.state]
        notice = snapshot.notice or self._warning or _lower(snapshot.clicks_blocked) or self.unsaved or self.remark
        if (look.text, notice) != self._announced:
            self._announced = (look.text, notice)
            self.state.setText(look.text)
            self.state.setStyleSheet(f"color: {look.color}")
            self.notice.setText(notice)
            announce(self.state, f"{look.text} {notice}")
        running = snapshot.state not in (ControlState.PAUSED, ControlState.FAILED)
        self.toggle.setText("Pausar (F8)" if running else "Activar (F8)")
        busy = snapshot.state in (ControlState.FAILED, ControlState.CALIBRATING) or self.calibration is not None
        self.calibrate.setEnabled(snapshot.frame is not None and not busy)
        self._enable_toggle(snapshot.state is not ControlState.FAILED and not self._warning)
        self.numbers.setText(self._numbers(snapshot))
        if self.isVisible():
            self.preview.show_snapshot(snapshot)
        self.refreshed.emit(snapshot)

    def _enable_toggle(self, on: bool) -> None:
        """Qt pasa el foco al siguiente control al deshabilitar el botón: se lo devuelve después."""
        if self.toggle.isEnabled() and not on and self.focusWidget() is self.toggle:
            self.toggle.setEnabled(False)
            self._borrowed_focus = self.focusWidget()
        elif not self.toggle.isEnabled() and on:
            self.toggle.setEnabled(True)
            if self._borrowed_focus is not None and self.focusWidget() is self._borrowed_focus:
                self.toggle.setFocus()
            self._borrowed_focus = None
        self.toggle.setEnabled(on)

    def _numbers(self, snapshot: UiSnapshot) -> str:
        parts = []
        if snapshot.state is not ControlState.FAILED and snapshot.fps:
            parts.append(f"{snapshot.fps:.0f} imágenes por segundo")
        if snapshot.hand is not None and snapshot.own_ms:
            parts.append(f"{snapshot.own_ms:.0f} ms de proceso")
        if snapshot.hand is not None:
            parts.append(f"Mano {snapshot.hand.handedness.value}")
        return "  ·  ".join(parts)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """La X cierra del todo: la cámara no puede quedarse encendida sin que se note. @spec RNF-08"""
        event.accept()
        self.quit_requested.emit()


def _lower(blocked: tuple[Finger, ...]) -> str:
    names = " y ".join(f"el {FINGERS[finger].lower()}" for finger in blocked)
    return f"Baja {names} para poder hacer clic." if blocked else ""
