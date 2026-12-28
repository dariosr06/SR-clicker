# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Lo que se abre a la derecha: gestos, zona y ajustes. Solo muestran y avisan; decide la ventana.
@spec REQ-08, REQ-18, REQ-19, REQ-20, REQ-21, REQ-22"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..application.settings import Appearance, Settings
from ..domain.geometry import MAX_ZONE_SIDE, MIN_ZONE_SIDE, ActiveZone, ImagePoint
from ..domain.gestures import DEFAULT_BINDINGS, Bindings, Finger
from .hand_art import CHAINS, INDEX, PINKY, Pose
from .licenses import LicensesDialog
from .texts import ACTIONS, FINGERS, HELP, SCROLL, SCROLL_HOW, TASK_VIEW, TASK_VIEW_HOW, advice, scroll_way
from .widgets import Button, Card, Choice, HandPicture, Link, Slider, Switch, text

WIDTH = 340
THEMES = {Appearance.SYSTEM: "Predeterminado", Appearance.LIGHT: "Claro", Appearance.DARK: "Oscuro"}
_POSES = {Finger.THUMB: Pose.THUMB, Finger.MIDDLE: Pose.MIDDLE, Finger.PINKY: Pose.PINKY}
PRIVACY_URL = "https://dariosr06engineering-eng.github.io/sr-clicker/privacidad.html"
INVERT = "Invertir el sentido"


class GesturesPanel(QWidget):
    """@spec REQ-18, REQ-19, REQ-20"""

    clicks_changed = Signal(bool)
    bindings_changed = Signal(object)  # Bindings
    whole_changed = Signal(bool, bool, bool)  # desplazar, vista de tareas e invertir el desplazamiento
    help_requested = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(6)
        self.clicks = Switch("Clics con los dedos", settings.clicks)
        self.clicks.toggled.connect(self.clicks_changed)
        page.addWidget(self.clicks)
        self.help = Link(HELP)
        self.help.clicked.connect(self.help_requested)
        page.addWidget(self.help, 0, Qt.AlignmentFlag.AlignLeft)
        self.choices: dict[Finger, QComboBox] = {}
        for finger, name in FINGERS.items():
            self.choices[finger] = self._finger(page, finger, name)
        self.advice = text("", "secondary")
        page.addWidget(self.advice)
        page.addSpacing(6)
        self.scroll = self._whole(page, Pose.FIST, (), SCROLL, SCROLL_HOW, settings.scroll)
        self.invert = self._invert(page, settings.scroll_inverted)
        self.task_view = self._whole(page, Pose.ROCK, (INDEX, PINKY), TASK_VIEW, TASK_VIEW_HOW, settings.task_view)
        page.addSpacing(6)
        self.reset = Button("Como al principio", described="Volver a los gestos del principio")
        self.reset.clicked.connect(self._restore)
        page.addWidget(self.reset)
        page.addStretch()
        for switch in (self.scroll, self.task_view, self.invert):
            switch.toggled.connect(self._whole_chosen)
        self._explain_scroll()
        self._show(settings.bindings)
        for choice in self.choices.values():
            choice.currentIndexChanged.connect(self._chosen)

    def _finger(self, page: QVBoxLayout, finger: Finger, name: str) -> QComboBox:
        choice = Choice()
        for action, words in ACTIONS.items():
            choice.addItem(words, action)
        choice.setAccessibleName(name)
        choice.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        label = QLabel(name)
        label.setObjectName("subtitle")
        label.setBuddy(choice)
        words = QVBoxLayout()
        words.setSpacing(4)
        words.addStretch()
        words.addWidget(label)
        words.addWidget(choice)
        words.addStretch()
        page.addLayout(self._row(HandPicture(_POSES[finger], (CHAINS[finger],)), words))
        return choice

    def _whole(
        self, page: QVBoxLayout, pose: Pose, active: tuple[tuple[int, ...], ...], name: str, how: str, on: bool
    ) -> Switch:
        switch = Switch(name, on)
        switch.setAccessibleDescription(how)
        words = QVBoxLayout()
        words.setSpacing(0)
        words.addStretch()
        words.addWidget(switch)
        words.addWidget(text(how, "secondary"))
        words.addStretch()
        page.addLayout(self._row(HandPicture(pose, active), words))
        return switch

    def _invert(self, page: QVBoxLayout, on: bool) -> Switch:
        """@spec REQ-19"""
        switch, self.way = Switch(INVERT, on), text("", "secondary")
        words = QVBoxLayout()
        words.setContentsMargins(68, 0, 0, 0)  # bajo el texto de «Desplazar», no bajo el dibujo
        words.setSpacing(0)
        words.addWidget(switch)
        words.addWidget(self.way)
        page.addLayout(words)
        return switch

    def _explain_scroll(self) -> None:
        way = scroll_way(self.invert.isChecked())
        self.way.setText(way)
        self.invert.setAccessibleDescription(way)
        self.invert.setEnabled(self.scroll.isChecked())

    def _whole_chosen(self) -> None:
        self._explain_scroll()
        self.whole_changed.emit(self.scroll.isChecked(), self.task_view.isChecked(), self.invert.isChecked())

    def _row(self, picture: QWidget, words: QVBoxLayout) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(picture, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(words, 1)
        return row

    def _show(self, bindings: Bindings) -> None:
        order = list(ACTIONS)
        for finger, choice in self.choices.items():
            choice.blockSignals(True)
            choice.setCurrentIndex(order.index(bindings.get(finger)))
            choice.blockSignals(False)
        self._advise(bindings)

    def _advise(self, bindings: Bindings) -> None:
        words = advice(bindings)
        self.advice.setText(words)
        self.advice.setVisible(bool(words))

    def _chosen(self) -> None:
        # Por posición: Qt no garantiza devolver el mismo objeto que se guardó en la lista.
        order = list(ACTIONS)
        bindings = {finger: order[choice.currentIndex()] for finger, choice in self.choices.items()}
        self._advise(bindings)
        self.bindings_changed.emit(bindings)

    def _restore(self) -> None:
        self.clicks.setChecked(True)
        self.scroll.setChecked(True)
        self.task_view.setChecked(True)
        self.invert.setChecked(False)
        self._show(DEFAULT_BINDINGS)
        self.bindings_changed.emit(dict(DEFAULT_BINDINGS))


class ZonePanel(QWidget):
    """@spec REQ-08, REQ-09"""

    zone_dragged = Signal(object)  # ActiveZone, a medio mover
    zone_edited = Signal(object)  # ActiveZone, la definitiva
    calibrate_requested = Signal()
    forget_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._zone, self._mirror = ActiveZone(), True
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(10)
        self.by_hand, self.calibrated = QWidget(), QWidget()
        sliders = QVBoxLayout(self.by_hand)
        sliders.setContentsMargins(0, 0, 0, 0)
        sliders.setSpacing(2)
        sliders.addWidget(text("Lo que cabe en el recuadro es toda tu pantalla. También puedes arrastrarlo.", "secondary"))
        sliders.addSpacing(10)
        self.size_slider = self._slider(sliders, "Tamaño", MIN_ZONE_SIDE, MAX_ZONE_SIDE)
        self.x_slider = self._slider(sliders, "Posición horizontal", 0, 1)
        self.y_slider = self._slider(sliders, "Posición vertical", 0, 1)
        page.addWidget(self.by_hand)
        known = QVBoxLayout(self.calibrated)
        known.setContentsMargins(0, 0, 0, 0)
        known.setSpacing(10)
        known.addWidget(text("Uso las cuatro esquinas que señalaste al calibrar."))
        self.forget = Button("Quitar la calibración")
        self.forget.clicked.connect(self.forget_requested)
        known.addWidget(self.forget)
        page.addWidget(self.calibrated)
        page.addSpacing(6)
        page.addWidget(text("Calibrar", "subtitle"))
        page.addWidget(text("Señala las cuatro esquinas de la pantalla desde donde te sientas.", "secondary"))
        self.calibrate = Button("Calibrar…")
        self.calibrate.clicked.connect(self.calibrate_requested)
        page.addWidget(self.calibrate)
        page.addStretch()

    def _slider(self, page: QVBoxLayout, name: str, low: float, high: float) -> QSlider:
        slider = Slider(Qt.Orientation.Horizontal)
        slider.setRange(round(low * 100), round(high * 100))
        slider.setSingleStep(2)
        slider.setAccessibleName(f"{name} de la zona")
        slider.valueChanged.connect(lambda _value: self._moved(slider))
        slider.sliderReleased.connect(lambda: self.zone_edited.emit(self._zone))
        label = QLabel(name)
        label.setBuddy(slider)
        page.addWidget(label)
        page.addWidget(slider)
        return slider

    def show_zone(self, zone: ActiveZone, mirror: bool) -> None:
        self._zone, self._mirror = zone, mirror
        x = 1 - zone.center.x if mirror else zone.center.x
        margin = round(zone.width * 50)
        for slider, value in ((self.size_slider, zone.width), (self.x_slider, x), (self.y_slider, zone.center.y)):
            slider.blockSignals(True)
            if slider is not self.size_slider:
                slider.setRange(margin, 100 - margin)
            slider.setValue(round(value * 100))
            slider.blockSignals(False)

    def show_calibrated(self, on: bool) -> None:
        self.by_hand.setVisible(not on)
        self.calibrated.setVisible(on)

    def _moved(self, slider: QSlider) -> None:
        value, zone = slider.value() / 100, self._zone
        if slider is self.size_slider:
            zone = zone.resized(value, value)
        elif slider is self.x_slider:
            zone = zone.moved_to(ImagePoint(1 - value if self._mirror else value, zone.center.y))
        else:
            zone = zone.moved_to(ImagePoint(zone.center.x, value))
        (self.zone_dragged if slider.isSliderDown() else self.zone_edited).emit(zone)


class SettingsPanel(QWidget):
    camera_changed = Signal(str)
    mirror_changed = Signal(bool)
    appearance_changed = Signal(object)  # Appearance
    hide_requested = Signal()

    def __init__(self, settings: Settings, cameras: Callable[[], tuple[str, ...]]) -> None:
        super().__init__()
        self._cameras = cameras
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(8)
        title = QLabel("Cámara")
        title.setObjectName("subtitle")
        self.camera = Choice()
        self.camera.setAccessibleName("Cámara")
        self.camera.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.camera.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)  # un nombre largo no ensancha
        self.camera.textActivated.connect(self.camera_changed)
        title.setBuddy(self.camera)
        self.mirror = Switch("Imagen en espejo", settings.mirror)
        self.mirror.toggled.connect(self.mirror_changed)
        self.numbers = text("", "secondary")
        for widget in (title, self.camera, self.numbers, self.mirror):
            page.addWidget(widget)
        page.addSpacing(14)
        page.addWidget(text("Tema", "subtitle"))
        self.themes = self._themes(settings.appearance)
        page.addWidget(self._together(self.themes))
        self.background = QWidget()  # sin bandeja no hay dónde ocultarla
        hidden = QVBoxLayout(self.background)
        hidden.setContentsMargins(0, 14, 0, 0)
        hidden.setSpacing(8)
        hidden.addWidget(text("Segundo plano", "subtitle"))
        hidden.addWidget(text("Sigue funcionando sin ventana. Su icono está junto al reloj.", "secondary"))
        self.hide_button = Button("Ocultar la ventana")
        self.hide_button.clicked.connect(self.hide_requested)
        hidden.addWidget(self.hide_button)
        page.addWidget(self.background)
        page.addSpacing(14)
        page.addWidget(text(f"SR Clicker {__version__}", "subtitle"))
        self.licenses, self.privacy = Link("Licencias"), Link("Privacidad")
        self.licenses.clicked.connect(lambda: LicensesDialog(self.window()).exec())
        self.privacy.clicked.connect(_open_privacy)
        about = QHBoxLayout()
        about.setSpacing(12)
        about.addWidget(self.licenses)
        about.addWidget(self.privacy)
        about.addStretch()
        page.addLayout(about)
        page.addStretch()

    def _themes(self, current: Appearance) -> dict[Appearance, Button]:
        """@spec REQ-21"""
        group, buttons = QButtonGroup(self), {}
        for appearance, name in THEMES.items():
            button = Button(name, "choice", f"Tema: {name}")
            button.setCheckable(True)
            button.setChecked(appearance is current)
            button.clicked.connect(lambda _on, chosen=appearance: self.appearance_changed.emit(chosen))
            group.addButton(button)
            buttons[appearance] = button
        return buttons

    def _together(self, buttons: dict[Appearance, Button]) -> QWidget:
        box = QFrame()
        box.setObjectName("choices")
        row = QHBoxLayout(box)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        for button in buttons.values():
            row.addWidget(button, len(button.text()) + 4)
        return box

    def show_cameras(self, current: str) -> None:
        """Las de ahora mismo; si la elegida no está, se sigue viendo cuál es. @spec REQ-22"""
        names = self._cameras()
        self.camera.clear()
        self.camera.addItems(names if current in names else (current, *names))
        self.camera.setCurrentIndex(self.camera.findText(current, Qt.MatchFlag.MatchExactly))


def _open_privacy() -> None:
    """La abre el navegador del usuario: esta aplicación no usa la red. @spec RNF-08"""
    QDesktopServices.openUrl(QUrl(PRIVACY_URL))


class SidePanel(Card):
    """Una tarjeta con título, botón de cerrar y el contenido elegido."""

    closed = Signal()

    def __init__(self, parent: QWidget, pages: dict[str, QWidget]) -> None:
        super().__init__(parent, 16)
        self._pages = {}
        self.title = QLabel()
        self.title.setObjectName("title")
        self.leave = Button("\uE711", "icon", "Cerrar el panel")
        self.leave.setProperty("small", True)
        self.leave.setToolTip("Cerrar (Esc)")
        self.leave.clicked.connect(self.closed)
        head = QHBoxLayout()
        head.setContentsMargins(20, 14, 12, 6)
        head.addWidget(self.title, 1)
        head.addWidget(self.leave)
        self.body.addLayout(head)
        for name, page in pages.items():
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            page.layout().setContentsMargins(20, 4, 20, 20)
            area.setWidget(page)
            self.body.addWidget(area, 1)
            self._pages[name] = area
        self.hide()

    def open(self, name: str) -> None:
        self.title.setText(name)
        for other, area in self._pages.items():
            area.setVisible(other == name)
        self.show()

    def wanted_height(self) -> int:
        """Lo que ocupa la página abierta, sin barra de desplazamiento."""
        inner = self._pages[self.title.text()].widget()
        layout = inner.layout()
        tall = layout.heightForWidth(WIDTH) if layout.hasHeightForWidth() else layout.sizeHint().height()
        return tall + self.body.itemAt(0).sizeHint().height()
