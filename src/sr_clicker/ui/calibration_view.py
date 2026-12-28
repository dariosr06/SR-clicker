# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Calibración a pantalla completa: un objetivo cada vez. @spec REQ-09, RNF-12"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QColor, QGuiApplication, QKeyEvent, QPainter, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..application.calibration import CORNERS, CalibrationOutcome, CalibrationSession
from ..application.control_loop import ControlLoop
from ..application.settings import CalibrationProfile
from ..domain.control import ControlState
from ..domain.geometry import ScreenNorm
from ..domain.result import Err
from .preview import PreviewView
from .theme import BONE, INK, LIVE, announce, palette
from .widgets import Button

NAMES = ("arriba a la izquierda", "arriba a la derecha", "abajo a la derecha", "abajo a la izquierda")
CORNER_TEXT = "Mueve la mano hasta el sitio cómodo que será esta esquina y mantén el dedo quieto."
CHECK_TEXT = "Lleva el punto al círculo del centro y mantenlo dentro un segundo."
MARGIN, RADIUS, TICK_MS = 72, 36, 33


class CalibrationView(QWidget):
    calibrated = Signal(object)  # CalibrationProfile
    closed = Signal()

    def __init__(self, loop: ControlLoop, mirror: bool, camera: str, size: tuple[int, int]) -> None:
        super().__init__()
        self._loop, self._camera, self._size = loop, camera, size
        self.session = CalibrationSession(loop.screen)
        self._said, self._ended = "", False
        self.setObjectName("calibration")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("Calibrar SR Clicker")
        self.setGeometry(QGuiApplication.primaryScreen().geometry())  # la que controla el puntero
        self.title, self.text, self.hint = self._label("title"), self._label(""), self._label("secondary")
        self.preview = PreviewView()
        self.preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.preview.setAccessibleDescription("")
        self.preview.setFixedSize(480, 270)
        self.preview.shows_zone = False
        self.preview.show_zone(self.preview.zone, mirror)
        self.again = Button("Empezar otra vez")
        self.again.clicked.connect(self._restart)
        self.leave = Button("")
        self.leave.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(self.again)
        buttons.addWidget(self.leave)
        buttons.addStretch()
        self._block = QWidget(self)
        column = QVBoxLayout(self._block)
        column.setSpacing(16)
        for widget in (self.title, self.text, self.hint):
            column.addWidget(widget)
        column.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addLayout(buttons)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._timer.start(TICK_MS)
        self._describe()
        self.leave.setFocus()

    def _label(self, name: str) -> QLabel:
        label = QLabel()
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMinimumHeight(28 if name == "title" else 56)  # dos líneas: el aviso cambia a mitad de esquina
        return label

    # --- Avanzar ---

    def tick(self) -> None:
        """Si el bucle ya no calibra (F8, cámara perdida), se cierra: la ventana dice por qué."""
        if self.session.outcome is CalibrationOutcome.RUNNING:
            snapshot = self._loop.snapshot()
            if snapshot.state is ControlState.CALIBRATING:
                self.session.add(snapshot.pointing.point, snapshot.pointing.at)
                self.preview.show_zone(self.preview.zone, self.preview.mirror, tuple(self.session.points))
                self.preview.show_snapshot(snapshot)
                self._describe()
                if self.session.outcome is not CalibrationOutcome.RUNNING:
                    self._finish()
            else:
                self.close()

    def _finish(self) -> None:
        self._loop.stop_calibration()
        if self.session.outcome is CalibrationOutcome.DONE:
            self.calibrated.emit(CalibrationProfile(tuple(self.session.points), self._camera, self._size))
        self.leave.setFocus()

    def _restart(self) -> None:
        self._loop.stop_calibration()
        started = self._loop.start_calibration()
        if isinstance(started, Err):
            self.close()
        else:
            frame = self._loop.snapshot().frame
            self._size = frame.image.shape[1::-1] if frame else self._size  # la cámara pudo volver con otro
            self.session = CalibrationSession(self._loop.screen)
            self._describe()

    # --- Contar y pintar ---

    def _describe(self) -> None:
        s = self.session
        running = s.outcome is CalibrationOutcome.RUNNING
        if s.outcome is CalibrationOutcome.DONE:
            words = ("Calibración guardada", f"Has llegado al centro con {s.error_px:.0f} px de error.", "")
        elif s.outcome is CalibrationOutcome.REJECTED:
            words = ("Esta calibración no vale", s.problem, "Sigue puesta la zona que tenías.")
        elif s.checking:
            words = ("Comprobación", CHECK_TEXT, s.hint)
        else:
            words = (f"Esquina {s.step + 1} de {len(CORNERS)}: {NAMES[s.step]}", CORNER_TEXT, s.hint)
        for label, text in zip((self.title, self.text, self.hint), words):
            label.setText(text)
        self.leave.setText("Cancelar (Esc)" if running else "Cerrar (Esc)")
        self.preview.setVisible(running and not s.checking)
        if words[0] != self._said:
            self._said = words[0]
            announce(self.title, f"{words[0]}. {words[1]}")
            self._place()
        self.update()

    def _place(self) -> None:
        """En las esquinas, en medio; al comprobar, arriba, para no tapar el centro."""
        width = min(720, self.width() - 4 * MARGIN)
        self._block.setFixedWidth(max(320, width))
        self._block.adjustSize()
        free = self.height() - self._block.height()
        middle = not (self.session.checking and self.session.outcome is CalibrationOutcome.RUNNING)
        self._block.move((self.width() - self._block.width()) // 2, max(0, free // 2 if middle else self.height() // 16))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._place()

    def target_at(self, p: ScreenNorm) -> QPointF:
        """Las esquinas se dibujan un poco hacia dentro, para que se vean enteras."""
        margin = 0 if self.session.checking else MARGIN
        width, height = self.width() - 2 * margin, self.height() - 2 * margin
        return QPointF(margin + p.x * width, margin + p.y * height)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        super().paintEvent(event)
        if self.session.outcome is CalibrationOutcome.RUNNING:
            with QPainter(self) as painter:
                self._paint(painter)

    def _paint(self, painter: QPainter) -> None:
        s = self.session
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = float(RADIUS)
        if s.checking:  # el círculo mide justo lo que se admite de error
            radius = s.max_error_px * self.width() / s.screen.width
        middle = self.target_at(s.target)
        ring = QRectF(middle.x() - radius, middle.y() - radius, 2 * radius, 2 * radius)
        p = palette()
        painter.setPen(QPen(QColor(p.line), 8))
        painter.drawEllipse(ring)
        pen = QPen(QColor(p.accent), 8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        if s.progress > 0:  # con los extremos redondos, un arco de cero pinta un punto
            painter.drawArc(ring, 90 * 16, -round(s.progress * 360 * 16))
        painter.setPen(QPen(QColor(p.ground), 2))
        painter.setBrush(QColor(p.text))
        painter.drawEllipse(middle, 5, 5)
        if s.pointer is not None:
            tip = self.target_at(s.pointer)  # la misma punta que se ve sobre la mano
            painter.setPen(QPen(QColor(INK), 1.5))
            painter.setBrush(QColor(BONE))
            painter.drawEllipse(tip, 13, 13)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(LIVE))
            painter.drawEllipse(tip, 8, 8)

    # --- Salir ---

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        event.accept()
        if not self._ended:
            self._ended = True
            self._timer.stop()
            self._loop.stop_calibration()
            self.closed.emit()
