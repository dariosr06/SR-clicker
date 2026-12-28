# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El guante en la ventana, con lo que hace cada dedo escrito al lado. @spec REQ-10, REQ-18"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from ..domain.gestures import Bindings, Finger, FingerAction
from ..domain.hand import INDEX, PINKY_MCP, FingerState, HandObservation
from .glove import PINE, YELLOW, GlovePose, fingertip, glove_transform, paint_glove
from .theme import palette

FINGERS = {Finger.THUMB: "Pulgar", Finger.MIDDLE: "Corazón", Finger.PINKY: "Meñique"}
ACTIONS: dict[FingerAction | None, str] = {
    None: "Nada",
    FingerAction.LEFT_CLICK: "Clic izquierdo",
    FingerAction.DOUBLE_CLICK: "Doble clic",
    FingerAction.RIGHT_CLICK: "Clic derecho",
    FingerAction.MIDDLE_CLICK: "Botón central",
}
_NAMES = {Finger.THUMB: "thumb", Finger.MIDDLE: "middle", Finger.PINKY: "pinky"}
_SIDE, _ABOVE, _WIDEST = 50.0, 20.0, 172.0  # sitio para los letreros, y hasta dónde crece el guante
_LINE, _GAP, _THUMB_WIDE = 18.0, 13.0, 74.0


def describe(bindings: Bindings) -> str:
    """«Pulgar: clic izquierdo», una línea por dedo que hace algo."""
    used = [f"{name}: {ACTIONS[bindings[f]].lower()}" for f, name in FINGERS.items() if bindings.get(f)]
    return "\n".join(used) or "Ningún dedo hace clic."


class GloveView(QWidget):
    """Sin mano a la vista enseña qué se puede hacer; con ella, la imita."""

    def __init__(self, labelled: bool = True, live: bool = False) -> None:
        super().__init__()
        self._labelled, self._follows = labelled, live  # el de la ventana: está en el panel y se anima
        self._bindings: Bindings = {}
        self._pose = self._goal = GlovePose.pointing()
        self.live = False
        self.setAccessibleName("Qué hace cada dedo")
        self.setMinimumSize(272, 200) if labelled else self.setFixedSize(64, 80)

    def show_bindings(self, bindings: Bindings) -> None:
        self._bindings = bindings
        self.setAccessibleDescription(describe(bindings))
        self._aim(self._goal if self.live else self._legend(), self.live)

    def show_hand(
        self, fingers: FingerState | None, hand: HandObservation | None, mirror: bool, back: bool = False
    ) -> None:
        if fingers is None or hand is None:
            self._aim(self._legend(), False)
        else:
            thumb_right = (hand.landmarks[INDEX[0]].x > hand.landmarks[PINKY_MCP].x) is not mirror
            self._aim(GlovePose.seen(fingers, thumb_right, back), True)

    def show_pose(self, pose: GlovePose) -> None:
        self._pose = pose
        self._aim(pose, True)

    def _legend(self) -> GlovePose:
        raised = {_NAMES[finger]: 1.0 for finger in _NAMES if self._bindings.get(finger)}
        return GlovePose(index=1.0, thumb_right=self._goal.thumb_right, **raised)

    def _aim(self, goal: GlovePose, live: bool) -> None:
        changed = live is not self.live or goal != self._goal or self._pose != goal
        self._goal, self.live = goal, live
        self._pose = self._pose.toward(goal, 0.6 if self._follows else 1.0)
        if changed:
            self.update()

    # --- Pintar ---

    def _area(self) -> QRectF:
        area = QRectF(self.rect())
        if self._labelled:
            width = min(area.width() - 2 * _SIDE, _WIDEST)
            area = QRectF(area.center().x() - width / 2, _ABOVE, width, area.height() - _ABOVE)
        return area

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = palette()
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            behind = p.surface if self._follows else p.ground
            fill, gap = (YELLOW, PINE) if self.live else (p.rest, behind)
            paint_glove(painter, self._area(), self._pose, fill, gap)
            if self._labelled:
                self._paint_labels(painter)

    def _paint_labels(self, painter: QPainter) -> None:
        words = {"index": "Mueve"}
        words |= {_NAMES[f]: ACTIONS[a] for f, a in self._bindings.items() if a is not None and f in _NAMES}
        flipped = self._goal.thumb_right
        place = glove_transform(self._area(), flipped)
        for name, text in words.items():
            box, left = self._label_box(name, place.map(fingertip(name)), flipped)
            self._paint_label(painter, box, text, left, self.live and getattr(self._goal, name) > 0.5)

    def _label_box(self, name: str, tip: QPointF, flipped: bool) -> tuple[QRectF, bool]:
        """Al lado de cada punta, hacia fuera. True si queda pegado a la izquierda de su sitio."""
        left = (name in ("thumb", "index")) is not flipped  # a qué lado de la mano cae
        width, tall = float(self.width()), _LINE * 2
        if name == "thumb":  # encima de su punta, donde no hay más dedos
            box = QRectF(0.0 if left else width - _THUMB_WIDE, tip.y() - tall - 14, _THUMB_WIDE, tall)
            hug = left
        else:
            top = tip.y() - (_LINE + 4 if name in ("index", "middle") else tall / 2)
            high = tall if name == "pinky" else _LINE
            box = QRectF(0.0, top, tip.x() - _GAP, high) if left else QRectF(tip.x() + _GAP, top, width - tip.x() - _GAP, high)
            hug = not left
        return box, hug

    def _paint_label(self, painter: QPainter, box: QRectF, text: str, left: bool, on: bool) -> None:
        p = palette()
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Bold if on else QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(p.text if on else p.muted))
        side = Qt.AlignmentFlag.AlignLeft if left else Qt.AlignmentFlag.AlignRight
        painter.drawText(box, side | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap, text)
