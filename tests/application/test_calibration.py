# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La calibración guiada, sin ventana ni cámara. @spec REQ-09"""

from __future__ import annotations

import math

import pytest
from fakes import FRAME, SCREEN, Rig

from sr_clicker.application import calibration as cal
from sr_clicker.application import control_loop as cl
from sr_clicker.application.calibration import CalibrationOutcome, CalibrationSession
from sr_clicker.domain.control import ControlState
from sr_clicker.domain.geometry import ImagePoint
from sr_clicker.domain.gestures import MouseButton
from sr_clicker.domain.mapping import HomographyMapper
from sr_clicker.domain.result import Err, Ok

# En espejo: la izquierda del usuario está a la derecha de la imagen. Un poco inclinado.
HAND = (ImagePoint(0.72, 0.30), ImagePoint(0.30, 0.26), ImagePoint(0.28, 0.68), ImagePoint(0.75, 0.72))


class Person:
    """Señala puntos con un poco de temblor, a 30 imágenes por segundo."""

    def __init__(self) -> None:
        self.session, self.now, self.n = CalibrationSession(SCREEN), 0.0, 0

    def point(self, p: ImagePoint | None, seconds: float, tremble: float = 0.003) -> None:
        for _ in range(round(seconds / FRAME)):
            self.now, self.n = self.now + FRAME, self.n + 1
            shaken = p and ImagePoint(p.x + tremble * math.sin(self.n), p.y + tremble * math.cos(2 * self.n))
            self.session.add(shaken, self.now)

    def corners(self, points=HAND) -> None:
        self.point(points[0], 2)
        for p in points:
            self.point(p, 1.2)


def center_of(session: CalibrationSession) -> ImagePoint:
    """El punto de la imagen que cae en el centro de la pantalla."""
    best = min(
        (ImagePoint(x / 200, y / 200) for x in range(201) for y in range(201)),
        key=lambda p: session.mapper.error_px(p, cal.CENTER, SCREEN),
    )
    return best


def test_cuatro_esquinas_y_el_centro_dan_una_calibracion() -> None:
    person = Person()
    person.corners()
    s = person.session
    assert s.checking and s.outcome is CalibrationOutcome.RUNNING
    for found, real in zip(s.points, HAND):
        assert math.dist((found.x, found.y), (real.x, real.y)) < 0.004
    person.point(center_of(s), 1.2)
    assert s.outcome is CalibrationOutcome.DONE and s.error_px <= 60


def test_no_guarda_dos_esquinas_en_el_mismo_sitio() -> None:
    """Quedarse quieto tras la primera no puede contar como las cuatro."""
    person = Person()
    person.point(HAND[0], 10)
    assert person.session.step == 1 and person.session.hint == cal.MOVE_AWAY


def test_una_esquina_fuera_de_la_imagen_no_vale() -> None:
    """Para llegar a ella habría que sacar la mano de la imagen."""
    person = Person()
    person.point(ImagePoint(0.7, 1.04), 5)
    assert person.session.step == 0 and person.session.hint == cal.OUTSIDE


def test_da_tiempo_a_leer_antes_del_primer_punto() -> None:
    person = Person()
    person.point(HAND[0], 1.9)
    assert person.session.step == 0 and person.session.progress == 0


@pytest.mark.parametrize("tremble", [0.05, 0.03])
def test_un_dedo_que_se_mueve_no_vale_y_a_los_10_s_lo_explica(tremble) -> None:
    person = Person()
    person.point(HAND[0], 11, tremble)
    assert person.session.step == 0 and person.session.hint == cal.RESTLESS


def test_perder_la_mano_empieza_la_cuenta_otra_vez() -> None:
    person = Person()
    person.point(HAND[0], 2.7)
    assert person.session.progress > 0.5
    person.point(None, 0.1)  # un fallo suelto de detección no
    person.point(HAND[0], FRAME)
    assert person.session.progress > 0.5
    person.point(None, 0.5)
    assert person.session.hint == cal.NO_HAND
    person.point(HAND[0], 0.1)
    assert person.session.progress < 0.2 and person.session.step == 0


@pytest.mark.parametrize(
    ("points", "why"),
    [
        ((HAND[0], HAND[2], HAND[1], HAND[3]), "cruzadas"),
        ((ImagePoint(0.2, 0.5), ImagePoint(0.4, 0.5), ImagePoint(0.6, 0.52), ImagePoint(0.8, 0.5)), ""),
    ],
)
def test_una_zona_mala_se_rechaza_con_su_motivo(points, why) -> None:
    person = Person()
    person.corners(points)
    s = person.session
    assert s.outcome is CalibrationOutcome.REJECTED and s.problem and why in s.problem


def test_sin_llegar_al_centro_no_vale() -> None:
    person = Person()
    person.corners()
    person.point(HAND[3], 21)
    assert person.session.outcome is CalibrationOutcome.REJECTED
    assert person.session.problem == cal.CHECK_FAILED


def test_la_misma_respuesta_repetida_no_cuenta_dos_veces() -> None:
    """La ventana pregunta más a menudo de lo que responde el modelo."""
    s = CalibrationSession(SCREEN)
    for _ in range(100):
        s.add(HAND[0], 5.0)
    assert s.progress == 0


# --- En el bucle ---


@pytest.fixture
def rig():
    rig = Rig()
    rig.run(n=3)
    return rig


def test_calibrar_ve_la_mano_sin_mover_ni_pulsar(rig, hand) -> None:
    """@spec REQ-09"""
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.pointer.held.add(MouseButton.LEFT)
    moves = len(rig.pointer.path)
    assert isinstance(rig.loop.start_calibration(), Ok)
    assert rig.pointer.held == set()
    rig.run(hand(0.3, 0.4, thumb=0.9), 10)
    snapshot = rig.loop.snapshot()
    assert snapshot.state is ControlState.CALIBRATING
    assert snapshot.pointing.point == ImagePoint(0.3, 0.4) and snapshot.hand is not None
    assert len(rig.pointer.path) == moves and rig.pointer.pressed == 0
    rig.run(hand(middle=170), 1)
    assert rig.loop.snapshot().pointing.point is None


def test_f8_a_la_vez_que_calibrar_no_deja_las_dos_cosas(rig, hand) -> None:
    """F8 llega a otro hilo justo cuando la ventana empieza a calibrar. @spec REQ-06"""
    release = rig.pointer.release_all

    def press_f8() -> None:
        rig.pointer.release_all = release
        rig.loop.toggle()

    rig.pointer.release_all = press_f8
    rig.loop.start_calibration()
    rig.run(hand(), 5)
    assert rig.loop.snapshot().pointing.point is not None and rig.pointer.path == []
    rig.loop.toggle()
    assert rig.loop.state is ControlState.PAUSED


def test_f8_cancela_la_calibracion_y_no_activa(rig, hand) -> None:
    """@spec REQ-06"""
    rig.loop.start_calibration()
    rig.loop.toggle()
    assert rig.loop.state is ControlState.PAUSED
    received = rig.tracker.received
    rig.run(hand(), 5)
    assert rig.tracker.received == received  # en pausa el modelo no trabaja
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is ControlState.TRACKING


@pytest.mark.parametrize("failure", ["frozen", "stuck"])
def test_un_fallo_termina_la_calibracion(rig, hand, failure) -> None:
    """@spec RNF-09"""
    rig.loop.start_calibration()
    rig.run(hand(), 5)
    rig.source.frozen, rig.tracker.stuck = failure == "frozen", failure == "stuck"
    rig.run(hand(), 60)
    assert rig.loop.state is not ControlState.CALIBRATING
    assert rig.notice == (cl.FROZEN if failure == "frozen" else cl.MODEL_SILENT)


def test_sin_camara_no_se_puede_calibrar(hand) -> None:
    rig = Rig()
    assert rig.loop.start_calibration() == Err(cl.OPENING)
    rig.source.available = False
    rig.run()
    assert rig.loop.start_calibration() == Err("sin cámara")


def test_con_calibracion_el_puntero_llega_a_las_esquinas(rig, hand) -> None:
    """@spec REQ-09"""
    rig.loop.set_calibration(HomographyMapper.from_corners(HAND, cal.CORNERS).value)
    rig.loop.toggle()
    for corner, (x, y) in zip(HAND, ((0, 0), (1919, 0), (1919, 1079), (0, 1079))):
        rig.run(hand(corner.x, corner.y), 40)
        assert (rig.pointer.at.x, rig.pointer.at.y) == (x, y)
