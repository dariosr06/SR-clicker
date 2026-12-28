# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Lo que el bucle de control necesita del exterior. @spec RNF-13"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol, TypeAlias

import numpy as np

from ..domain.geometry import ScreenPx, ScreenSize
from ..domain.gestures import ButtonAction
from ..domain.hand import HandObservation
from ..domain.result import Result
from .settings import Settings


@dataclass(frozen=True, slots=True, eq=False)
class Frame:
    """Imagen BGR sin espejo y el instante en que llegó."""

    image: np.ndarray
    captured_at: float


OnHand: TypeAlias = Callable[[HandObservation | None, float], None]


class FrameSource(Protocol):
    """Se abre, se lee y se cierra siempre desde el mismo hilo."""

    def choose(self, name: str) -> None:
        """Qué cámara abrir la próxima vez; vacío, la primera. Desde cualquier hilo."""
        ...

    def open(self) -> Result[None]: ...

    def next_frame(self) -> Result[Frame]: ...

    def close(self) -> None: ...


class HandTracker(Protocol):
    """Responde cuando puede, desde un hilo suyo, con el instante de captura del fotograma.

    Puede descartar fotogramas si va ocupado.
    """

    def start(self, on_hand: OnHand) -> Result[None]: ...

    def submit(self, frame: Frame) -> Result[None]: ...

    def stop(self) -> None: ...


class PointerDevice(Protocol):
    """Se usa desde varios hilos a la vez."""

    def screen_size(self) -> Result[ScreenSize]: ...

    def position(self) -> Result[ScreenPx]: ...

    def any_button_down(self) -> bool:
        """Botones del usuario, sin contar los que ha pulsado este programa."""
        ...

    def move_to(self, p: ScreenPx) -> Result[None]: ...

    def button(self, action: ButtonAction) -> Result[None]: ...

    def scroll(self, units: int) -> Result[None]:
        """Gira la rueda: 120 es un paso, positivo hacia arriba."""
        ...

    def task_view(self) -> Result[None]:
        """Abre o cierra la vista con todas las ventanas."""
        ...

    def release_all(self) -> None:
        """Repetible. Lo que no se pueda soltar queda pendiente para la próxima."""
        ...

    def confirm_releases(self) -> None:
        """Vuelve a soltar lo que siga pulsado. El sistema puede ignorar una orden sin avisar."""
        ...


class SettingsStore(Protocol):
    """@spec REQ-13"""

    def load(self) -> Settings: ...

    def save(self, settings: Settings) -> Result[None]: ...
