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
    Arbitro,
    Arrastre,
    Control,
    Estado,
    Holgura,
    Pose,
    Suavizador,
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


def imagen_con_indice(x: float, y: float):
    return [(0.5, 0.5)] * 8 + [(x, y)] + [(0.5, 0.5)] * 12


def simular(control: Control, posiciones, real=(960, 540), t=0.0, mundo=None):
    """El puntero real siempre obedece."""
    for x, y in posiciones:
        destino = control.actualizar(imagen_con_indice(x, y), mundo or mano(), real, False, t)
        real = destino or real
        t += DT
    return real, t


def nuevo() -> Control:
    c = Control(PANTALLA)
    c.reiniciar()
    return c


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


def test_suavizador_reduce_temblor_y_sigue_al_dedo() -> None:
    """@spec REQ-04, RNF-01"""
    azar = np.random.default_rng(0)
    s = Suavizador()
    crudos = [(0.5 + e[0], 0.5 + e[1]) for e in azar.normal(0, 0.003, (200, 2))]
    salida = [s.filtrar(p, i * DT) for i, p in enumerate(crudos)]
    assert np.percentile(temblor(salida[30:]), 95) < 0.6 * np.percentile(temblor(crudos[30:]), 95)
    s.reiniciar()
    recorrido = [s.filtrar((min(1.0, i * DT), 0.5), i * DT)[0] for i in range(45)]
    assert recorrido[29] > 0.90  # cruzando la pantalla en 1 s va menos de un 7 % por detrás
    assert recorrido[-1] == pytest.approx(1.0, abs=0.01)


def test_holgura_calla_el_temblor_y_sigue_sin_saltos() -> None:
    """@spec REQ-04"""
    h = Holgura()
    inicio = h.seguir((0.5, 0.5), PANTALLA)
    assert h.seguir((0.5 + 6 / 1919, 0.5), PANTALLA) == inicio
    pasos = [h.seguir((0.5 + i / 1919, 0.5), PANTALLA)[0] for i in range(6, 60)]
    assert max(b - a for a, b in zip(pasos, pasos[1:])) <= 2
    assert pasos[-1] - inicio[0] == pytest.approx(59 - 8, abs=2)


def test_con_filtro_y_holgura_se_llega_a_las_cuatro_esquinas() -> None:
    """@spec REQ-03, REQ-04"""
    c = nuevo()
    real, t = (960, 540), 0.0
    for x, y, esquina in (
        (0.75, 0.25, (0, 0)),
        (0.25, 0.25, (1919, 0)),
        (0.25, 0.75, (1919, 1079)),
        (0.75, 0.75, (0, 1079)),
    ):
        real, t = simular(c, [(0.5, 0.5)] * 20 + [(x, y)] * 60, real, t)
        assert real == esquina


def test_empieza_en_pausa() -> None:
    """@spec REQ-06"""
    assert Control(PANTALLA).estado is Estado.PAUSADO


def test_sin_mano_no_mueve_y_una_perdida_breve_no_corta() -> None:
    """@spec REQ-05"""
    c = nuevo()
    real, t = simular(c, [(0.5, 0.5)] * 5)
    assert c.actualizar(None, None, real, False, t) is None
    assert c.estado is Estado.CONTROLANDO
    assert c.actualizar(None, None, real, False, t + 0.3) is None
    assert c.estado is Estado.BUSCANDO


def test_cede_al_raton_y_vuelve_al_segundo() -> None:
    """@spec REQ-07"""
    c = nuevo()
    real, t = simular(c, [(0.5, 0.5)] * 5)
    movido = (real[0] + 40, real[1])
    señal = imagen_con_indice(0.5, 0.5)
    assert c.actualizar(señal, mano(), movido, False, t) is None
    assert c.estado is Estado.CEDIDO
    assert c.actualizar(señal, mano(), (movido[0] + 30, movido[1]), False, t + 0.8) is None
    assert c.actualizar(señal, mano(), (movido[0] + 30, movido[1]), False, t + 1.5) is None
    assert c.actualizar(señal, mano(), (movido[0] + 30, movido[1]), False, t + 1.9) is not None


def test_no_retoma_con_un_boton_pulsado() -> None:
    """@spec REQ-07"""
    a = Arbitro()
    assert not a.podemos_mover((10, 10), True, 0.0)
    assert not a.podemos_mover((10, 10), True, 0.9)
    assert not a.podemos_mover((10, 10), False, 1.5)
    assert a.podemos_mover((10, 10), False, 2.0)


def test_cinco_minutos_sin_cesiones_falsas_aunque_windows_redondee() -> None:
    """@spec REQ-07"""
    c = nuevo()
    azar = np.random.default_rng(2)
    real, t = (960, 540), 0.0
    for i in range(9000):
        x = 0.5 + 0.3 * math.sin(i / 20)
        destino = c.actualizar(imagen_con_indice(x, 0.5), mano(), real, False, t)
        assert destino is not None
        real = tuple(int(v + azar.integers(-1, 2)) for v in destino)
        t += DT


def test_ventana_de_administrador_no_se_confunde_con_el_raton() -> None:
    """El puntero no se mueve de donde estaba. @spec REQ-07"""
    c = nuevo()
    for i in range(30):
        x = 0.4 + i * 0.005
        assert c.actualizar(imagen_con_indice(x, 0.5), mano(), (5, 5), False, i * DT) is not None
    assert c.arbitro.bloqueos > 20
