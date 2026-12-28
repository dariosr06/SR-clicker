# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cámara, modelo y puntero falsos, compartidos por los tests. @spec RNF-13"""

from __future__ import annotations

import numpy as np

from sr_clicker.application import control_loop as cl
from sr_clicker.application.control_loop import ControlLoop
from sr_clicker.application.ports import Frame
from sr_clicker.application.settings import Settings
from sr_clicker.domain.control import ControlStateMachine
from sr_clicker.domain.geometry import ScreenPx, ScreenSize
from sr_clicker.domain.gestures import ButtonAction, GestureInterpreter, MouseButton
from sr_clicker.domain.pointer import PointerController
from sr_clicker.domain.result import Err, Ok
from sr_clicker.domain.smoothing import PointSmoother

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30


class FakeSource:
    """Cada imagen es distinta, salvo con `frozen`."""

    def __init__(self, clock) -> None:
        self.clock, self.n = clock, 0
        self.available, self.reads, self.frozen = True, True, False
        self.closed, self.wanted = 0, ""

    def choose(self, name: str) -> None:
        self.wanted = name

    def open(self):
        return Ok(None) if self.available else Err("sin cámara")

    def next_frame(self):
        self.n += not self.frozen
        image = np.full((32, 32, 3), self.n % 250, np.uint8)
        return Ok(Frame(image, self.clock())) if self.reads else Err("sin imagen")

    def close(self) -> None:
        self.closed += 1


class FakeTracker:
    """Contesta al momento con `hand`, o nada si está atascado."""

    def __init__(self) -> None:
        self.hand, self.stuck, self.received = None, False, 0
        self.rejects = False

    def start(self, on_hand):
        self.on_hand = on_hand
        return Ok(None)

    def submit(self, frame):
        self.received += 1
        if not self.stuck and not self.rejects:
            self.on_hand(self.hand, frame.captured_at)
        return Err("rechazada") if self.rejects else Ok(None)

    def stop(self) -> None: ...


class FakePointer:
    def __init__(self) -> None:
        self.at, self.path = ScreenPx(960, 540), []
        self.held: set[MouseButton] = set()
        self.pressed = 0
        self.locked = False
        self.confirmed = 0
        self.before_press = lambda: None
        self.wheel: list[int] = []
        self.task_views = 0

    def screen_size(self):
        return Ok(SCREEN)

    def position(self):
        return Err("bloqueado") if self.locked else Ok(self.at)

    def any_button_down(self) -> bool:
        return False

    def move_to(self, p):
        self.at = p
        self.path.append(p)
        return Ok(None)

    def button(self, action: ButtonAction):
        if action.pressed:
            self.before_press()
            self.pressed += 1
        (self.held.add if action.pressed else self.held.discard)(action.button)
        return Ok(None)

    def scroll(self, units: int):
        self.wheel.append(units)
        return Ok(None)

    def task_view(self):
        self.task_views += 1
        return Ok(None)

    def confirm_releases(self) -> None:
        self.confirmed += 1

    def release_all(self) -> None:
        if not self.locked:
            self.held.clear()


class MemoryStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings, self.saves = settings or Settings(), 0
        self.broken = False

    def load(self) -> Settings:
        return self.settings

    def save(self, settings: Settings):
        if not self.broken:
            self.settings, self.saves = settings, self.saves + 1
        return Err("no se puede guardar") if self.broken else Ok(None)


class Rig:
    """Avanza a mano, sin hilos: cada paso es un fotograma y una ronda del vigilante."""

    def __init__(self, hotkey: bool = True) -> None:
        self.now = 100.0
        self.source, self.tracker, self.pointer = FakeSource(lambda: self.now), FakeTracker(), FakePointer()
        controller = PointerController(
            PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=hotkey), gestures=GestureInterpreter()
        )
        self.loop = ControlLoop(
            self.source, self.tracker, self.pointer, controller,
            limits=cl.Limits(retry_s=0), clock=lambda: self.now,
        )
        self.tracker.start(self.loop._on_hand)

    def run(self, hand=None, n: int = 1) -> None:
        self.tracker.hand = hand
        for _ in range(n):
            self.now += FRAME
            self.loop.capture_step()
            self.loop.watch_step()

    @property
    def notice(self) -> str:
        return self.loop.snapshot().notice
