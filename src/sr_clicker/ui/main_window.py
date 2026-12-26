# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ventana principal. @spec REQ-06, REQ-08, REQ-10, REQ-15, RNF-12"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent, QCloseEvent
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
from PySide6.QtCore import Qt

from ..application.control_loop import ControlLoop, UiSnapshot
from ..domain.control import ControlState
from ..domain.geometry import MAX_ZONE_SIDE, MIN_ZONE_SIDE, ActiveZone, ImagePoint
from .preview import PreviewView
from .theme import LOOKS

VISIBLE_MS, HIDDEN_MS = 33, 250


class MainWindow(QMainWindow):
    """Pregunta al bucle cómo va; nunca trabaja en los hilos de la cámara o del modelo."""

    refreshed = Signal(object)  # UiSnapshot
    hide_requested = Signal()
    quit_requested = Signal()

    def __init__(self, loop: ControlLoop, warning: str = "") -> None:
        super().__init__()
        self._loop, self._warning = loop, warning
        self._announced: tuple[str, str] = ("", "")
        self._borrowed_focus: QWidget | None = None
        self.setWindowTitle("SR Clicker")
        self.setMinimumWidth(780)  # la altura mínima la pone el contenido
        self.resize(1000, 540)
        self.preview = PreviewView()
        self.preview.zone_dragged.connect(self._show_zone)
        self.preview.zone_edited.connect(self._set_zone)
        self.state = self._label("state")
        self.notice = self._label("")
        self.numbers = self._label("secondary")
        self.toggle = QPushButton()
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        self.clicks = self._check("&Clics con los dedos", True, self._loop.set_clicks)
        self.clicks.setToolTip("Levantar el pulgar es el botón izquierdo; el meñique, el derecho.")
        self.clicks.setAccessibleDescription(self.clicks.toolTip())
        self.mirror = self._check("Imagen en &espejo", True, lambda _on: self._set_zone(self.preview.zone))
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
        for widget in (
            self.toggle, self.clicks, self.mirror,
            size_label, self.size_slider, x_label, self.x_slider, y_label, self.y_slider,
        ):  # fmt: skip
            column.addWidget(widget)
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
        for before, after in zip(
            (self.toggle, self.clicks, self.mirror, self.size_slider, self.x_slider, self.y_slider, self.preview),
            (self.clicks, self.mirror, self.size_slider, self.x_slider, self.y_slider, self.preview, self.hide_button),
        ):
            self.setTabOrder(before, after)
        self.toggle.setFocus()
        self._set_zone(self.preview.zone)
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
        box = QCheckBox(text)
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
        self._loop.set_zone(zone, self.mirror.isChecked())
        self._show_zone(zone)

    def _show_zone(self, zone: ActiveZone) -> None:
        """Un solo sitio para los tres modos de cambiarla: arrastrar, teclas y deslizadores."""
        mirror = self.mirror.isChecked()
        self.preview.show_zone(zone, mirror)
        x = 1 - zone.center.x if mirror else zone.center.x
        margin = round(zone.width * 50)
        for slider, value in ((self.size_slider, zone.width), (self.x_slider, x), (self.y_slider, zone.center.y)):
            slider.blockSignals(True)
            if slider is not self.size_slider:
                slider.setRange(margin, 100 - margin)
            slider.setValue(round(value * 100))
            slider.blockSignals(False)

    # --- Pintar ---

    def refresh(self) -> None:
        self._timer.setInterval(VISIBLE_MS if self.isVisible() and not self.isMinimized() else HIDDEN_MS)
        snapshot = self._loop.snapshot()
        look = LOOKS[snapshot.state]
        notice = snapshot.notice or self._warning
        if snapshot.clicks_blocked and not notice:
            notice = "Baja el pulgar y el meñique para poder hacer clic."
        if (look.text, notice) != self._announced:
            self._announced = (look.text, notice)
            self.state.setText(look.text)
            self.state.setStyleSheet(f"color: {look.color}")
            self.notice.setText(notice)
            self._announce(f"{look.text} {notice}")
        running = snapshot.state not in (ControlState.PAUSED, ControlState.FAILED)
        self.toggle.setText("Pausar (F8)" if running else "Activar (F8)")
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

    def _announce(self, text: str) -> None:
        """Para lectores de pantalla: el estado cambia sin que el foco se mueva (WCAG 4.1.3)."""
        if QAccessible.isActive():
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self.state, text))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """La X cierra del todo: la cámara no puede quedarse encendida sin que se note. @spec RNF-08"""
        event.accept()
        self.quit_requested.emit()
