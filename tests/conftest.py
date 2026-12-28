# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Manos inventadas, compartidas por los tests del dominio."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from sr_clicker.domain.geometry import ImagePoint, ScreenSize, WorldPoint
from sr_clicker.domain.hand import Handedness, HandObservation

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30


def make_hand(
    x: float = 0.5,
    y: float = 0.5,
    index: float = 170,
    middle: float = 50,
    ring: float = 50,
    thumb: float = 0.2,
    pinky: float = 0.8,
) -> HandObservation:
    """Mano con esos ángulos de dedo, y pulgar y meñique a esas distancias (F0.7).

    Muñeca en el origen y palma de 10 cm hacia arriba.
    """
    world = [WorldPoint(0, 0, 0)] * 21
    for (base, joint, tip), angle, side in (
        ((5, 6, 8), index, 0.03),
        ((9, 10, 12), middle, 0.0),
        ((13, 14, 16), ring, -0.03),
    ):
        turn = math.radians(180 - angle)
        world[base] = WorldPoint(side, 0.10, 0)
        world[joint] = WorldPoint(side, 0.14, 0)
        world[tip] = WorldPoint(side, 0.14 + 0.04 * math.cos(turn), -0.04 * math.sin(turn))
    world[4] = WorldPoint(0.1 * thumb, 0.14, 0)
    world[17] = WorldPoint(0, 0.08, 0)
    world[20] = WorldPoint(0, 0.08 * pinky, 0)
    image = [ImagePoint(0.5, 0.5)] * 21
    image[8] = ImagePoint(x, y)
    return HandObservation(tuple(image), tuple(world), Handedness.RIGHT, 0.9)


def make_fist(y: float = 0.5) -> HandObservation:
    """Puño con la palma a la cámara y los nudillos a esa altura de la imagen."""
    made = make_hand(0.5, y, index=40)
    image = [ImagePoint(0.5, y)] * 21
    image[0] = ImagePoint(0.5, y + 0.2)
    return replace(made, landmarks=tuple(image), handedness=Handedness.LEFT)


@pytest.fixture
def hand():
    return make_hand


@pytest.fixture
def closed():
    return make_fist
