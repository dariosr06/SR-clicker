# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El puntero completo, con manos inventadas y sin cámara ni ratón. @spec RNF-13"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from sr_clicker.domain.control import ControlEvent, ControlState, ControlStateMachine, CursorReading
from sr_clicker.domain.control import CursorVerdict
from sr_clicker.domain.geometry import (
    ImagePoint,
    ScreenNorm,
    ScreenPx,
    ScreenSize,
    WorldPoint,
)
from sr_clicker.domain.mapping import HomographyMapper
from sr_clicker.domain.pointer import Hold, MoveTo, PointerController
from sr_clicker.domain.smoothing import PointSmoother

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30
CENTER = ScreenPx(960, 540)


class Desk:
    """Un escritorio de mentira: el puntero obedece y el tiempo avanza por fotogramas."""

    def __init__(self, active: bool = True) -> None:
        self.controller = PointerController(
            PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=True)
        )
        self.cursor, self.now, self.button = CENTER, 100.0, False
        if active:
            self.controller.handle(ControlEvent.ACTIVATE)

    @property
    def state(self) -> ControlState:
        return self.controller.state

    def frame(self, hand, dt: float = FRAME):
        self.now += dt
        command = self.controller.update(hand, CursorReading(self.cursor, self.button), self.now)
        if isinstance(command, MoveTo):
            self.cursor = command.target
        return command

    def frames(self, hand, n: int) -> list[ScreenPx]:
        return [self.frame(hand) and self.cursor for _ in range(n)]


def test_arranca_en_pausa_y_no_mueve(hand) -> None:
    """@spec REQ-06"""
    desk = Desk(active=False)
    desk.frames(hand(0.3, 0.3), 30)
    assert desk.state is ControlState.PAUSED
    assert desk.cursor == CENTER


@pytest.mark.parametrize(
    ("x", "y", "corner"),
    [(0.75, 0.25, (0, 0)), (0.25, 0.25, (1919, 0)), (0.25, 0.75, (1919, 1079)), (0.75, 0.75, (0, 1079))],
)
def test_llega_a_las_cuatro_esquinas(hand, x, y, corner) -> None:
    """@spec REQ-03"""
    desk = Desk()
    desk.frames(hand(0.5, 0.5), 10)
    desk.frames(hand(x, y), 60)
    assert (desk.cursor.x, desk.cursor.y) == corner


def test_empieza_al_tercer_fotograma_y_sin_saltar(hand) -> None:
    """@spec REQ-05"""
    desk = Desk()
    path = [CENTER, *desk.frames(hand(0.7, 0.3), 12)]
    assert path[1:4] == [CENTER] * 3  # dos esperando y el tercero sale de donde está
    steps = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(path, path[1:])]
    total = math.dist((path[0].x, path[0].y), (path[-1].x, path[-1].y))
    assert total > 800
    assert max(steps) < total / 4


def test_una_perdida_breve_no_interrumpe(hand) -> None:
    """@spec REQ-05"""
    desk = Desk()
    desk.frames(hand(), 20)
    reference = PointSmoother(SCREEN)
    for i in range(40):
        x = 0.5 - i * 0.005
        lost = i in (20, 21, 22)  # vuelve a los 133 ms, con el dedo en marcha
        if lost:
            assert isinstance(desk.frame(None), Hold)
        else:
            desk.frame(hand(x))
            expected = reference.filter(ScreenNorm((0.5 - x) / 0.5 + 0.5, 0.5), i * FRAME)
        assert desk.state is ControlState.TRACKING
        if i > 12 and not lost:  # el filtro sigue como si nada, no empieza de cero
            assert abs(desk.cursor.x - expected.to_px(SCREEN).x) <= 3


def test_una_perdida_larga_lo_deja_quieto_y_vuelve_con_suavidad(hand) -> None:
    """@spec REQ-05"""
    desk = Desk()
    desk.frames(hand(0.6, 0.6), 20)
    resting = desk.cursor
    desk.frames(None, 10)
    assert desk.state is ControlState.SEARCHING
    assert desk.cursor == resting
    path = [resting, *desk.frames(hand(0.35, 0.35), 15)]
    assert path[3] == resting
    steps = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(path, path[1:])]
    assert max(steps) < math.dist((path[0].x, path[0].y), (path[-1].x, path[-1].y)) / 4


def test_si_la_camara_se_corta_con_la_mano_puesta_tambien_reinicia(hand) -> None:
    """@spec REQ-05"""
    desk = Desk()
    desk.frames(hand(0.6, 0.6), 20)
    resting = desk.cursor
    assert isinstance(desk.frame(hand(0.3, 0.3), dt=1.0), Hold)
    assert isinstance(desk.frame(hand(0.3, 0.3)), Hold)  # vuelve a pedir tres seguidos
    assert desk.state is ControlState.SEARCHING
    assert desk.cursor == resting


def test_levantar_pulgar_y_menique_no_corta_el_control(hand) -> None:
    """@spec REQ-12"""
    desk = Desk()
    desk.frames(hand(), 10)
    for pose in ({"thumb": 0.9}, {"pinky": 1.8}, {"thumb": 0.9, "pinky": 1.8}):
        for _ in range(10):
            desk.frame(hand(0.5 - 0.01 * len(pose), **pose))
            assert desk.state is ControlState.TRACKING


def test_senalar_de_pasada_no_mueve_el_puntero(hand) -> None:
    """Dedos curvados, extendidos y ratos de uno o dos fotogramas señalando de verdad.

    No sustituye a la prueba de teclear 60 s ante la cámara. @spec REQ-05, REQ-12
    """
    desk = Desk()
    rng = np.random.default_rng(4)
    poses = [hand(0.4, 0.6, 70, 60, 60), hand(0.4, 0.6, 175, 172, 170), hand(0.4, 0.6, 110, 90, 95)]
    for _ in range(400):
        desk.frames(poses[rng.integers(3)], int(rng.integers(1, 6)))
        desk.frames(hand(0.4, 0.6), int(rng.integers(1, 3)))
    assert desk.cursor == CENTER


def test_cede_al_raton_y_vuelve_un_segundo_despues(hand) -> None:
    """@spec REQ-07"""
    desk = Desk()
    desk.frames(hand(), 20)
    desk.cursor = ScreenPx(desk.cursor.x + 40, desk.cursor.y)
    assert isinstance(desk.frame(hand()), Hold)
    assert desk.state is ControlState.YIELDED_TO_MOUSE
    assert all(isinstance(desk.frame(hand()), Hold) for _ in range(28))
    moved = desk.cursor
    assert any(isinstance(desk.frame(hand()), MoveTo) for _ in range(4))
    assert math.dist((desk.cursor.x, desk.cursor.y), (moved.x, moved.y)) < 40
    assert desk.state is ControlState.TRACKING


def test_cinco_minutos_sin_ceder_por_error(hand) -> None:
    """Windows redondea hasta un píxel en cada movimiento. @spec REQ-07"""
    desk = Desk()
    rng = np.random.default_rng(2)
    desk.frames(hand(), 5)
    for i in range(9000):
        command = desk.frame(hand(0.5 + 0.2 * math.sin(i / 20), 0.5 + 0.1 * math.cos(i / 33)))
        assert desk.state is ControlState.TRACKING
        if isinstance(command, MoveTo):
            dx, dy = rng.integers(-1, 2, 2)
            desk.cursor = ScreenPx(int(desk.cursor.x + dx), int(desk.cursor.y + dy))


def test_ventana_de_administrador_se_reconoce_y_no_es_el_raton(hand) -> None:
    """@spec REQ-07"""
    desk = Desk()
    verdicts = set()
    for i in range(40):
        desk.frame(hand(0.6 - i * 0.005, 0.5))
        desk.cursor = CENTER  # Windows no lo mueve
        verdicts.add(desk.controller.verdict)
    assert CursorVerdict.BLOCKED in verdicts
    assert CursorVerdict.MOVED_BY_MOUSE not in verdicts


@pytest.mark.parametrize("speed", [1, 2, 3])
@pytest.mark.parametrize("blocked", [False, True])
def test_un_raton_lento_recupera_el_mando_con_el_dedo_quieto(hand, speed, blocked) -> None:
    """También sobre una ventana de administrador. @spec REQ-07, RNF-09"""
    desk = Desk()
    desk.frames(hand(0.45 if blocked else 0.5), 0 if blocked else 20)
    start = desk.cursor
    seen = []
    for i in range(1, 21):
        desk.frame(hand(0.45 if blocked else 0.5))
        if blocked:
            desk.cursor = ScreenPx(start.x, start.y + speed * i)
        else:
            desk.cursor = ScreenPx(desk.cursor.x, desk.cursor.y + speed)
        seen.append(desk.state)
    assert ControlState.YIELDED_TO_MOUSE in seen


def test_al_cerrar_la_ventana_de_administrador_no_salta(hand) -> None:
    """El dedo se ha ido lejos mientras Windows no dejaba mover. @spec REQ-05, REQ-07"""
    desk = Desk()
    desk.frames(hand(), 20)
    stuck = desk.cursor
    for i in range(60):
        desk.frame(hand(0.5 + min(i, 30) * 0.007, 0.5 - min(i, 30) * 0.007))
        desk.cursor = stuck
    path = [stuck, *desk.frames(hand(0.71, 0.29), 20)]
    steps = [math.dist((a.x, a.y), (b.x, b.y)) for a, b in zip(path, path[1:])]
    total = math.dist((path[0].x, path[0].y), (path[-1].x, path[-1].y))
    assert total > 700
    assert max(steps) < total / 3


def test_un_movimiento_tarde_con_otro_ya_pedido_no_cede(hand) -> None:
    """Windows aplica cada orden un fotograma después. @spec REQ-07"""
    desk = Desk()
    desk.frames(hand(), 10)
    pending = desk.cursor
    for i in range(30):
        applied = pending
        desk.frame(hand(0.5 - i * 0.01))
        pending, desk.cursor = desk.cursor, applied
        assert desk.state is ControlState.TRACKING


def test_puntos_3d_imposibles_cuentan_como_que_no_hay_mano(hand) -> None:
    """@spec REQ-02, REQ-12"""
    good = hand(0.3, 0.3)
    world = list(good.world)
    world[8] = WorldPoint(math.nan, 0, 0)
    desk = Desk()
    desk.frames(dataclasses.replace(good, world=tuple(world)), 20)
    assert desk.cursor == CENTER
    assert desk.state is ControlState.SEARCHING


@pytest.mark.parametrize(
    ("event", "state"),
    [
        (ControlEvent.PAUSE, ControlState.PAUSED),
        (ControlEvent.FAILURE, ControlState.FAILED),
    ],
)
def test_pausa_y_fallos_paran_al_momento(hand, event, state) -> None:
    """@spec REQ-06, RNF-09"""
    desk = Desk()
    desk.frames(hand(), 10)
    desk.controller.handle(event)
    assert isinstance(desk.frame(hand(0.3, 0.3)), Hold)
    assert desk.state is state


def test_al_reactivar_no_recuerda_nada(hand) -> None:
    """Ni la mano ni el ratón que se movió en la pausa. @spec REQ-05, REQ-06"""
    desk = Desk()
    desk.frames(hand(0.7, 0.7), 20)
    desk.controller.handle(ControlEvent.PAUSE)
    desk.cursor = ScreenPx(100, 100)
    desk.controller.handle(ControlEvent.ACTIVATE)
    assert desk.frames(hand(0.5, 0.5), 3) == [ScreenPx(100, 100)] * 3
    assert desk.state is ControlState.TRACKING


def test_fuera_de_la_calibracion_se_queda_quieto(hand) -> None:
    """@spec REQ-09"""
    corners = [ImagePoint(0.42, 0.4), ImagePoint(0.58, 0.4), ImagePoint(0.98, 0.9), ImagePoint(0.02, 0.9)]
    targets = [ScreenNorm(0, 0), ScreenNorm(1, 0), ScreenNorm(1, 1), ScreenNorm(0, 1)]
    desk = Desk()
    desk.controller.mapper = HomographyMapper.from_corners(corners, targets).value
    desk.frames(hand(0.5, 0.7), 20)
    resting = desk.cursor
    desk.frames(hand(0.0, 0.0), 10)
    assert desk.cursor == resting
    assert desk.state is ControlState.SEARCHING
