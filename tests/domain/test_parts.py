# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Dedos, suavizado, estados y árbitro, cada uno por separado."""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from sr_clicker.domain.control import (
    ControlEvent,
    ControlState,
    ControlStateMachine,
    CursorArbiter,
    CursorReading,
    CursorVerdict,
    HandPresence,
)
from sr_clicker.domain.geometry import ScreenNorm, ScreenPx, ScreenSize
from sr_clicker.domain.hand import FingerReader, HandObservation
from sr_clicker.domain.smoothing import PointSmoother, Reacquisition

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30
S, E = ControlState, ControlEvent


def test_senalar_no_depende_del_pulgar_ni_del_menique(hand) -> None:
    """@spec REQ-12, REQ-15"""
    reader = FingerReader()
    plain = reader.read(hand())
    clicking = reader.read(hand(thumb=0.9, pinky=1.8))
    assert plain.is_pointing() and not plain.thumb and not plain.pinky
    assert clicking.is_pointing() and clicking.thumb and clicking.pinky


@pytest.mark.parametrize("pose", [{"middle": 170}, {"ring": 170}, {"index": 60}])
def test_otras_poses_no_controlan(hand, pose) -> None:
    """@spec REQ-12"""
    assert not FingerReader().read(hand(**pose)).is_pointing()


def test_en_la_duda_no_empieza_pero_tampoco_corta(hand) -> None:
    """Un valor intermedio no cambia nada: ni entra ni sale. @spec REQ-12"""
    for doubtful in ({"index": 130}, {"middle": 125}, {"ring": 125}):
        assert not FingerReader().read(hand(**doubtful)).is_pointing()
    reader = FingerReader()
    assert reader.read(hand()).is_pointing()
    assert reader.read(hand(index=125, middle=125, ring=125)).is_pointing()
    assert not reader.read(hand(index=115)).is_pointing()


def test_el_indice_relajado_tambien_senala(hand) -> None:
    """En F0.7 se quedó un segundo en 139° y no contaba. @spec REQ-12"""
    assert FingerReader().read(hand(index=139)).is_pointing()


def test_dos_toques_sin_bajar_del_todo_se_distinguen(hand) -> None:
    """El pulgar baja solo a medias entre un toque y otro. @spec REQ-15"""
    reader = FingerReader()
    seen = [reader.read(hand(thumb=v)).thumb for v in (0.25, 0.9, 0.9, 0.55, 0.5, 0.55, 0.8, 0.9)]
    assert seen == [False, True, True, False, False, False, True, True]
    slow = [reader.read(hand(thumb=0.9 - 0.02 * i)).thumb for i in range(15)]
    assert all(slow)  # girar la mano despacio no lo suelta


def test_un_pulgar_muy_abierto_que_cede_un_poco_sigue_arriba(hand) -> None:
    """Contarlo como bajado haría un clic que nadie ha pedido. @spec REQ-15"""
    reader = FingerReader()
    assert all(reader.read(hand(thumb=v)).thumb for v in (1.15, 1.15, 0.88, 0.88))


def test_una_mano_sin_sus_21_puntos_no_se_acepta(hand) -> None:
    """@spec REQ-02"""
    ok = hand()
    with pytest.raises(ValueError):
        HandObservation(ok.landmarks[:20], ok.world, ok.handedness, 0.9)


def test_suavizado_calma_el_temblor() -> None:
    """@spec REQ-04, RNF-01"""
    noise = np.random.default_rng(0).normal(0, 0.003, (300, 2))
    smoother = PointSmoother(SCREEN)
    out = [smoother.filter(ScreenNorm(0.5 + a, 0.5 + b), i * FRAME) for i, (a, b) in enumerate(noise)]

    def p95(xs, ys) -> float:
        d = np.hypot((xs - np.mean(xs)) * 1919, (ys - np.mean(ys)) * 1079)
        return float(np.percentile(d, 95))

    raw = p95(noise[30:, 0], noise[30:, 1])
    smooth = p95(np.array([p.x for p in out[30:]]), np.array([p.y for p in out[30:]]))
    assert smooth < raw / 2


def test_suavizado_no_se_queda_atras_ni_pierde_los_bordes() -> None:
    """@spec REQ-03, REQ-04"""
    smoother = PointSmoother(SCREEN)
    xs = [smoother.filter(ScreenNorm(min(1, i * FRAME), 1), i * FRAME).x for i in range(60)]
    assert xs[30] > 0.95  # cruzando la pantalla en un segundo
    assert ScreenNorm(xs[-1], 1).to_px(SCREEN) == ScreenPx(1919, 1079)


def test_transicion_sale_de_donde_esta_y_llega_en_150_ms() -> None:
    """@spec REQ-05"""
    r = Reacquisition()
    start, end = ScreenNorm(0.1, 0.9), ScreenNorm(0.9, 0.1)
    assert r.apply(end, 0) == end  # sin empezar no altera nada
    r.begin(start, end, 10.0)
    path = [r.apply(end, 10 + i * FRAME) for i in range(6)]
    assert (path[0].x, path[0].y) == pytest.approx((0.1, 0.9))
    assert path[-1] == end
    assert max(abs(b.x - a.x) for a, b in itertools.pairwise(path)) < 0.8 / 4


def test_estados_solo_cambian_como_dice_el_diagrama() -> None:
    """Recorre las 54 combinaciones de estado y suceso. @spec REQ-06, RNF-09"""
    expected = {
        (S.PAUSED, E.ACTIVATE): S.SEARCHING,
        (S.PAUSED, E.CALIBRATE): S.CALIBRATING,
        (S.CALIBRATING, E.PAUSE): S.PAUSED,
        (S.SEARCHING, E.HAND_READY): S.TRACKING,
        (S.TRACKING, E.HAND_LOST): S.SEARCHING,
        (S.SEARCHING, E.MOUSE_USED): S.YIELDED_TO_MOUSE,
        (S.TRACKING, E.MOUSE_USED): S.YIELDED_TO_MOUSE,
        (S.YIELDED_TO_MOUSE, E.MOUSE_IDLE): S.SEARCHING,
        (S.SEARCHING, E.PAUSE): S.PAUSED,
        (S.TRACKING, E.PAUSE): S.PAUSED,
        (S.YIELDED_TO_MOUSE, E.PAUSE): S.PAUSED,
        (S.FAILED, E.RECOVERED): S.PAUSED,
    }
    for state, event in itertools.product(S, E):
        machine = ControlStateMachine(hotkey_ready=True)
        machine.state = state
        default = S.FAILED if event is E.FAILURE else state
        assert machine.on_event(event) is expected.get((state, event), default), (state, event)


def test_sin_tecla_de_pausa_no_se_activa() -> None:
    """@spec REQ-06"""
    assert ControlStateMachine().on_event(E.ACTIVATE) is S.PAUSED
    assert ControlStateMachine(hotkey_ready=True).on_event(E.ACTIVATE) is S.SEARCHING


def test_presencia_pide_tres_fotogramas_y_perdona_150_ms() -> None:
    """@spec REQ-05"""
    p = HandPresence()
    assert [p.update(True, i * FRAME) for i in range(3)] == [E.HAND_LOST, None, E.HAND_READY]
    assert p.update(False, 2 * FRAME + 0.14) is None
    assert p.update(False, 2 * FRAME + 0.16) is E.HAND_LOST
    # La cámara se para y vuelve con la mano puesta: hay que empezar de nuevo.
    assert [p.update(True, 5 + i * FRAME) for i in range(3)] == [E.HAND_LOST, None, E.HAND_READY]


def read(x: int, y: int = 500, button: bool = False) -> CursorReading:
    return CursorReading(ScreenPx(x, y), button)


def test_arbitro_distingue_el_raton_de_una_ventana_bloqueada() -> None:
    """@spec REQ-07"""
    a = CursorArbiter()
    assert a.judge(read(100), 0) is CursorVerdict.OURS
    a.note_request(ScreenPx(100, 500), ScreenPx(200, 500))
    assert a.judge(read(203), 1) is CursorVerdict.OURS  # redondeo de Windows
    a.note_request(ScreenPx(203, 500), ScreenPx(300, 500))
    assert a.judge(read(203), 2) is CursorVerdict.BLOCKED
    a.note_request(ScreenPx(203, 500), ScreenPx(300, 500))
    assert a.judge(read(250), 3) is CursorVerdict.MOVED_BY_MOUSE


def test_un_movimiento_que_llega_tarde_no_parece_el_raton() -> None:
    """Windows lo aplica un fotograma después y entre tanto no se pide otro. @spec REQ-07"""
    a = CursorArbiter()
    a.judge(read(100), 0)
    a.note_request(ScreenPx(100, 500), ScreenPx(200, 500))
    assert a.judge(read(100), 1) is CursorVerdict.BLOCKED
    assert a.judge(read(200), 2) is CursorVerdict.OURS


def test_el_raton_muy_lento_tambien_cuenta_y_el_quieto_no() -> None:
    """Un píxel por fotograma. @spec REQ-07"""
    slow, still = CursorArbiter(), CursorArbiter()
    moving = [slow.judge(read(100 + i), i * FRAME) for i in range(60)]
    assert moving.count(CursorVerdict.MOVED_BY_MOUSE) >= 10
    assert not slow.mouse_idle(60 * FRAME)
    shaking = [still.judge(read(100 + i % 2), i * FRAME) for i in range(9000)]
    assert set(shaking) == {CursorVerdict.OURS}


def test_no_se_retoma_con_un_boton_pulsado() -> None:
    """@spec REQ-07"""
    a = CursorArbiter()
    assert a.judge(read(100, button=True), 0) is CursorVerdict.MOVED_BY_MOUSE
    a.judge(read(100, button=True), 0.9)
    assert not a.mouse_idle(1.5)
    assert a.mouse_idle(2.0)
