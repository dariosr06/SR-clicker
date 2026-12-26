# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Calibración guiada: cuatro esquinas y una comprobación. @spec REQ-09"""

from __future__ import annotations

import math
import statistics
from collections import deque
from dataclasses import dataclass, field
from enum import Enum, auto

from ..domain.geometry import ImagePoint, ScreenNorm, ScreenSize
from ..domain.mapping import MIN_CALIBRATED_SIDE, HomographyMapper
from ..domain.result import Ok

# Recorriendo el borde: así los lados no se cruzan.
CORNERS = (ScreenNorm(0, 0), ScreenNorm(1, 0), ScreenNorm(1, 1), ScreenNorm(0, 1))
CENTER = ScreenNorm(0.5, 0.5)

NO_HAND = "No veo tu mano señalando. Levanta el índice y dobla el corazón y el anular."
MOVE_AWAY = "Punto guardado. Mueve la mano hacia la esquina siguiente."
OUTSIDE = "El dedo se sale de la imagen. Elige un sitio más hacia dentro."
RESTLESS = "Se mueve un poco. Apoya el codo y quédate quieto un segundo."
CHECK_FAILED = "No has llegado al centro con esa zona. Repite con las esquinas más separadas."


class CalibrationOutcome(Enum):
    RUNNING = auto()
    DONE = auto()
    REJECTED = auto()


@dataclass(slots=True)
class CalibrationSession:
    """Recibe dónde está el índice y decide cuándo un punto vale. No sabe de ventanas ni de hilos.

    En la comprobación el usuario ve dónde caería el puntero y tiene que llevarlo al centro y
    mantenerlo a `max_error_px` o menos: prueba que con esa zona se llega y se está quieto.
    """

    screen: ScreenSize
    steady_s: float = 1.0
    spread: float = 0.02  # en F0.7 el dedo quieto se apartó hasta 0,0145 en un segundo
    lead_s: float = 2.0  # para leer el primer aviso
    gap_s: float = 0.3  # perder la mano más que esto empieza la cuenta otra vez
    restless_s: float = 10.0
    check_s: float = 20.0
    max_error_px: float = 60.0
    points: list[ImagePoint] = field(default_factory=list, init=False)
    mapper: HomographyMapper | None = field(default=None, init=False)
    outcome: CalibrationOutcome = field(default=CalibrationOutcome.RUNNING, init=False)
    problem: str = field(default="", init=False)
    hint: str = field(default="", init=False)
    error_px: float = field(default=math.inf, init=False)
    pointer: ScreenNorm | None = field(default=None, init=False)
    progress: float = field(default=0.0, init=False)
    _samples: deque[tuple[float, ImagePoint]] = field(default_factory=deque, init=False)
    _step_at: float = field(default=math.nan, init=False)
    _last_at: float = field(default=-math.inf, init=False)

    @property
    def step(self) -> int:
        """De 0 a 3, la esquina; 4 es la comprobación."""
        return len(self.points)

    @property
    def checking(self) -> bool:
        return self.mapper is not None

    @property
    def target(self) -> ScreenNorm:
        return CENTER if self.step == len(CORNERS) else CORNERS[self.step]

    def add(self, point: ImagePoint | None, at: float) -> None:
        """Una respuesta del modelo. Repetir la misma no cuenta dos veces."""
        if self.outcome is CalibrationOutcome.RUNNING and at > self._last_at:
            self._last_at = at
            self._step_at = at if math.isnan(self._step_at) else self._step_at
            if self._samples and at - self._samples[-1][0] > self.gap_s:
                self._samples.clear()
            self.hint = NO_HAND if point is None else ""
            if point is not None and self.mapper is not None:
                self._check(self.mapper, point, at)
            elif point is not None:
                self._corner(point, at)
            # Hasta la última vez que se vio el dedo: sin él delante no se avanza.
            held = self._samples[-1][0] - self._samples[0][0] if self._samples else 0.0
            self.progress = min(1.0, held / self.steady_s)
            if self.progress >= 1:
                self._accept(at)
            elif self.checking and at - self._step_at > self.check_s:
                self._reject(CHECK_FAILED)

    def _corner(self, p: ImagePoint, at: float) -> None:
        waited = at - self._step_at
        if not (0 <= p.x <= 1 and 0 <= p.y <= 1):  # el modelo adivina puntos fuera de la imagen
            self._samples.clear()
            self.hint = OUTSIDE
        elif self.points and _distance(p, self.points[-1]) < MIN_CALIBRATED_SIDE:
            self._samples.clear()
            self.hint = MOVE_AWAY
        elif self.points or waited >= self.lead_s:
            self._samples.append((at, p))
            while max(_distance(q, self._middle()) for _, q in self._samples) > self.spread:
                self._samples.popleft()
            self.hint = RESTLESS if waited > self.restless_s else ""

    def _check(self, mapper: HomographyMapper, p: ImagePoint, at: float) -> None:
        self.pointer = mapper.map(p)
        if mapper.error_px(p, CENTER, self.screen) <= self.max_error_px:
            self._samples.append((at, p))
        else:
            self._samples.clear()

    def _accept(self, at: float) -> None:
        middle = self._middle()
        self._samples.clear()
        self._step_at, self.progress = at, 0.0
        if self.mapper is not None:
            self.error_px = self.mapper.error_px(middle, CENTER, self.screen)
            self.outcome = CalibrationOutcome.DONE
        else:
            self.points.append(middle)
            if len(self.points) == len(CORNERS):
                self._solve()

    def _solve(self) -> None:
        solved = HomographyMapper.from_corners(self.points, CORNERS)
        if isinstance(solved, Ok):
            self.mapper = solved.value
        else:
            self._reject(solved.message)

    def _reject(self, problem: str) -> None:
        self.outcome, self.problem = CalibrationOutcome.REJECTED, problem

    def _middle(self) -> ImagePoint:
        """La mediana: un punto mal visto no la mueve."""
        return ImagePoint(
            statistics.median(p.x for _, p in self._samples), statistics.median(p.y for _, p in self._samples)
        )


def _distance(a: ImagePoint, b: ImagePoint) -> float:
    return math.dist((a.x, a.y), (b.x, b.y))
