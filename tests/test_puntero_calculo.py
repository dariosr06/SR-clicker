# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El puntero de prueba, sin cámara y sin mover el ratón real."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "lab"))

from puntero_calculo import (  # noqa: E402
    Arrastre,
    Pose,
    Zona,
    a_pixeles,
    temblor,
)

PANTALLA = (1920, 1080)
DT = 1 / 30


def mano(indice: float = 170, corazon: float = 50, anular: float = 50):
    """21 puntos en 3D con esos ángulos en tres dedos."""
    puntos = [(0.0, 0.0, 0.0)] * 21
    for (a, b, c), grados in (((5, 6, 8), indice), ((9, 10, 12), corazon), ((13, 14, 16), anular)):
        giro = math.radians(grados)
        puntos[a], puntos[b] = (0.0, 1.0, 0.0), (0.0, 0.0, 0.0)
        puntos[c] = (math.sin(giro), math.cos(giro), 0.0)
    return puntos


def test_zona_llega_a_las_cuatro_esquinas_con_espejo() -> None:
    """@spec REQ-03, REQ-08"""
    z = Zona()
    assert a_pixeles(z.a_pantalla((0.75, 0.25)), PANTALLA) == (0, 0)
    assert a_pixeles(z.a_pantalla((0.25, 0.75)), PANTALLA) == (1919, 1079)
    assert z.a_pantalla((0.0, 1.0)) == (1.0, 1.0)  # fuera de la zona se queda en el borde


def test_arrastrar_la_zona_sigue_al_raton_aunque_haya_espejo() -> None:
    """@spec REQ-08"""
    for espejo in (True, False):
        z, a = Zona(espejo=espejo), Arrastre()
        antes = z.a_vista(z.centro)
        a.pulsar(z, (0.6, 0.5))
        z = a.mover(z, (0.7, 0.4))
        despues = z.a_vista(z.centro)
        assert despues == pytest.approx((antes[0] + 0.1, antes[1] - 0.1))
        a.soltar()
        assert a.mover(z, (0.1, 0.1)) == z  # sin botón no se mueve


def test_agarrar_fuera_del_rectangulo_no_lo_mueve() -> None:
    z, a = Zona(), Arrastre()
    a.pulsar(z, (0.05, 0.05))
    assert a.mover(z, (0.5, 0.5)) == z


def test_la_zona_nunca_sale_de_la_imagen_y_sigue_llegando_a_las_esquinas() -> None:
    """@spec REQ-03, REQ-08"""
    z = Zona().ajustada(centro=(5.0, -3.0))
    assert z.centro == (0.75, 0.25)
    assert z.a_pantalla((1.0, 0.0)) == (0.0, 0.0)
    grande = z.ajustada(lado=2.0)
    assert (grande.ancho, grande.centro) == (0.9, pytest.approx((0.55, 0.45)))


def test_pose_ignora_pulgar_y_menique_y_no_parpadea() -> None:
    """@spec REQ-12"""
    p = Pose()
    assert not p.actualizar(mano(corazon=170))
    assert not p.actualizar(mano(indice=135))  # aún no llega para entrar
    assert p.actualizar(mano())
    assert p.actualizar(mano(indice=135))  # ya dentro, aguanta
    assert not p.actualizar(mano(indice=110))
    con_pulgar = mano()
    con_pulgar[4] = con_pulgar[20] = (9.0, 9.0, 9.0)
    assert p.actualizar(con_pulgar)
