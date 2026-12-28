# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La mano detectada y qué dedos tiene levantados. @spec REQ-02, REQ-12"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from enum import Enum

from .geometry import ImagePoint, WorldPoint

LANDMARKS = 21
# Numeración de MediaPipe.
WRIST, THUMB_TIP, INDEX_TIP, MIDDLE_PIP, MIDDLE_MCP, RING_PIP = 0, 4, 8, 10, 9, 14
PINKY_MCP, PINKY_TIP = 17, 20
INDEX, MIDDLE, RING = (5, 6, 8), (9, 10, 12), (13, 14, 16)  # nudillo, articulación media y punta


class Handedness(Enum):
    LEFT = "izquierda"
    RIGHT = "derecha"


@dataclass(frozen=True, slots=True)
class HandObservation:
    """Una mano en un fotograma. `world` son los mismos 21 puntos en 3D."""

    landmarks: tuple[ImagePoint, ...]
    world: tuple[WorldPoint, ...]
    handedness: Handedness
    confidence: float

    def __post_init__(self) -> None:
        if len(self.landmarks) != LANDMARKS or len(self.world) != LANDMARKS:
            raise ValueError(f"Una mano tiene {LANDMARKS} puntos")

    def index_tip(self) -> ImagePoint:
        return self.landmarks[INDEX_TIP]

    def is_finite(self) -> bool:
        return all(math.isfinite(v) for p in self.world for v in (p.x, p.y, p.z))

    def distance(self, a: int, b: int) -> float:
        p, q = self.world[a], self.world[b]
        return math.dist((p.x, p.y, p.z), (q.x, q.y, q.z))

    def straightness(self, finger: tuple[int, int, int]) -> float:
        """Ángulo del dedo en grados: 180 es recto. Con puntos repetidos devuelve 180."""
        a, b, c = (self.distance(i, j) for i, j in zip(finger, (*finger[1:], finger[0])))
        cosine = (a * a + b * b - c * c) / (2 * a * b) if a * b else -1.0
        return math.degrees(math.acos(min(1.0, max(-1.0, cosine))))

    def ratio(self, a: int, b: int, c: int, d: int) -> float:
        """Distancia a-b en proporción a la distancia c-d."""
        size = self.distance(c, d)
        return self.distance(a, b) / size if size else 0.0

    def thumb_gap(self) -> float:
        """Lo que se separa el pulgar, en palmas. Al levantar el corazón, su articulación se aleja del
        pulgar y parecería que sube él: solo está arriba si se separa también del anular."""
        return min(self.ratio(THUMB_TIP, joint, WRIST, MIDDLE_MCP) for joint in (MIDDLE_PIP, RING_PIP))

    def facing(self) -> float:
        """Hacia dónde miran los nudillos, sin saber qué mano es: cambia de signo al girarla y es 0 de canto."""
        o, a, b = (self.world[k] for k in (WRIST, INDEX[0], PINKY_MCP))
        u, v = (a.x - o.x, a.y - o.y, a.z - o.z), (b.x - o.x, b.y - o.y, b.z - o.z)
        x, y, z = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
        size = math.hypot(x, y, z)
        return z / size if size else 0.0

    def palm_to_camera(self) -> float:
        """1 si la palma mira a la cámara, 0 de canto y -1 si se ve el dorso."""
        return self.facing() if self.handedness is Handedness.LEFT else -self.facing()


@dataclass(frozen=True, slots=True)
class FingerState:
    """Qué dedos están levantados."""

    thumb: bool
    index: bool
    middle: bool
    ring: bool
    pinky: bool

    def is_pointing(self, middle_free: bool = False) -> bool:
        """Índice arriba, corazón y anular abajo. @spec REQ-12

        No mira pulgar ni meñique: son los clics de v0.2 y cada uno pararía el puntero. Con
        `middle_free` tampoco el corazón, porque el usuario le ha dado una acción (REQ-18).
        """
        return self.index and (middle_free or not self.middle) and not self.ring


@dataclass(slots=True)
class _Switch:
    """Sube por encima de `up` y baja por debajo de `down`: entre medias no parpadea.

    Con `swing` también cuenta un cambio rápido de ese tamaño, aunque no llegue al umbral: en un
    doble clic el dedo no baja del todo entre un toque y el siguiente.
    """

    down: float
    up: float
    initial: bool
    swing: float = math.inf
    raised: bool = field(init=False)
    _recent: deque[float] = field(default_factory=lambda: deque(maxlen=8), init=False)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.raised = self.initial
        self._recent.clear()

    def update(self, value: float) -> bool:
        was = self.raised
        self._recent.append(value)
        if was:
            falling = max(self._recent) - value >= self.swing
            self.raised = value > self.up or (value >= self.down and not falling)
        else:
            rising = value >= self.down and value - min(self._recent) > self.swing
            self.raised = value > self.up or rising
        if self.raised is not was:
            self._recent.clear()
            self._recent.append(value)
        return self.raised


@dataclass(slots=True)
class FingerReader:
    """De los 21 puntos a dedos levantados, en 3D y con margen para no parpadear.

    En 3D porque al señalar a la pantalla el dedo apunta a la cámara y en la imagen parece
    corto. Umbrales medidos en F0.5 y F0.7 (docs/MEDICIONES.md); el índice relajado se queda en 139°. Corazón y anular cuentan como
    levantados mientras no se vean recogidos: ante la duda, no se controla.

    El corazón tiene dos listones. Si corta el control, alto, para no cortarlo por nada. Si hace
    clic, bajo: señalando se queda en 80° como mucho, y de frente a la cámara parece más doblado.
    """

    _thumb: _Switch = field(default_factory=lambda: _Switch(0.45, 0.60, False, 0.25))
    _index: _Switch = field(default_factory=lambda: _Switch(120, 135, False))
    _middle: _Switch = field(default_factory=lambda: _Switch(115, 135, True))
    _middle_click: _Switch = field(default_factory=lambda: _Switch(90, 105, True))
    _ring: _Switch = field(default_factory=lambda: _Switch(115, 135, True))
    _pinky: _Switch = field(default_factory=lambda: _Switch(1.05, 1.20, False, 0.35))

    def reset(self) -> None:
        for finger in (self._thumb, self._index, self._middle, self._middle_click, self._ring, self._pinky):
            finger.reset()

    def read(self, hand: HandObservation, middle_free: bool = False) -> FingerState:
        """`middle_free`: el corazón tiene una acción (REQ-18)."""
        middle, middle_click = (s.update(hand.straightness(MIDDLE)) for s in (self._middle, self._middle_click))
        return FingerState(
            thumb=self._thumb.update(hand.thumb_gap()),
            index=self._index.update(hand.straightness(INDEX)),
            middle=middle_click if middle_free else middle,
            ring=self._ring.update(hand.straightness(RING)),
            pinky=self._pinky.update(hand.ratio(PINKY_TIP, WRIST, PINKY_MCP, WRIST)),
        )
