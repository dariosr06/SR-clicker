# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Prueba guiada de pulgar y meñique, con manos inventadas y sin cámara."""

from __future__ import annotations

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "lab"))

import comun  # noqa: E402, F401
import dedos_calculo as d  # noqa: E402
import medir_dedos as prueba  # noqa: E402

FASES = prueba.guion()


def mano(clase: str, azar, ruido: float, distingue: bool = True, arrastre: float = 0):
    """Mano de frente: cada dedo es una columna y al recogerse la punta vuelve a la palma."""
    doblez = {5: 172, 9: 50, 13: 50 + arrastre * (clase == d.MENIQUE), 17: 50}
    if clase == d.MENIQUE and distingue:
        doblez[17] = 165
    p = np.zeros((21, 3))
    p[1], p[2], p[3] = (0.02, 0.02, 0), (0.035, 0.045, 0), (0.03, 0.07, -0.01)
    p[4] = (0.07, 0.10, 0) if clase == d.PULGAR and distingue else (0.005, 0.075, -0.02)
    for base, x in ((5, 0.025), (9, 0.005), (13, -0.015), (17, -0.035)):
        giro = math.radians(180 - doblez[base])
        p[base], p[base + 1] = (x, 0.09, 0), (x, 0.125, 0)
        for paso, largo in ((2, 0.02), (3, 0.04)):
            p[base + paso] = (x, 0.125 + largo * math.cos(giro), -largo * math.sin(giro))
    p += azar.normal(0, ruido, p.shape)
    imagen = [(0.5 + q[0] * 9 / 16 * 2, 0.8 - q[1] * 2) for q in p]
    return imagen, [tuple(q) for q in p]


def grabacion(ruido=0.002, **extra) -> list[d.Muestra]:
    azar = np.random.default_rng(1)
    return [
        d.Muestra(i, f.clase, f.intento, t, *mano(f.clase, azar, ruido, **extra))
        for i, f in enumerate(FASES)
        for t in np.arange(0, f.dura, 1 / 30)
    ]


def test_guion_dura_poco_mas_de_un_minuto_y_equilibra_los_dedos() -> None:
    clases = [f.clase for f in FASES]
    assert clases.count(d.PULGAR) == clases.count(d.MENIQUE) == 8
    assert 60 < sum(f.dura for f in FASES) < 75
    assert prueba.situar(FASES, 1.7) == (1, pytest.approx(0.1))
    assert prueba.situar(FASES, 1000) is None


@pytest.mark.parametrize("dedo", [d.PULGAR, d.MENIQUE])
def test_dedos_que_se_distinguen_salen_todos_y_sin_falsos(dedo: str) -> None:
    """@spec REQ-15"""
    r = d.evaluar_dedo(dedo, d.recortar(grabacion()))
    assert (r.detectados, r.intentos) == (8, 8)
    assert (r.falsos_quieto, r.falsos_moviendo) == (0, 0)


@pytest.mark.parametrize("dedo", [d.PULGAR, d.MENIQUE])
def test_si_no_se_distinguen_el_analisis_lo_dice(dedo: str) -> None:
    """Con dedos que no se mueven no puede salir un buen resultado."""
    r = d.evaluar_dedo(dedo, d.recortar(grabacion(distingue=False)))
    assert r.detectados < 7 or r.falsos_quieto + r.falsos_moviendo > 3


@pytest.mark.parametrize("dedo", [d.PULGAR, d.MENIQUE])
def test_reaccionar_tarde_no_estropea_el_umbral(dedo: str) -> None:
    """En la mitad de los intentos el dedo sube 0,3 s tarde, como en la prueba de Dario. @spec REQ-15"""
    azar = np.random.default_rng(5)
    tarde = [
        d.Muestra(m.fase, m.clase, m.intento, m.t, *mano(d.REPOSO, azar, 0.002))
        if m.clase in (d.PULGAR, d.MENIQUE) and m.t < 1.2 - 0.3 * (m.intento % 2)
        else m
        for m in grabacion()
    ]
    r = d.evaluar_dedo(dedo, d.recortar(tarde))
    assert (r.detectados, r.falsos_quieto, r.falsos_moviendo) == (8, 0, 0)


def test_retroceder_quita_el_desvio_que_causa_el_gesto() -> None:
    """El dedo empieza a desviar el índice 0,1 s antes de confirmarse. @spec REQ-15"""
    regla = d.Regla("punta-corazon 3D", 0.7, 1, 1.0)
    azar = np.random.default_rng(6)
    muestras, tiempos = [], [k / 30 for k in range(60)]
    for t in tiempos:
        imagen, mundo = mano(d.PULGAR if t >= 1.5 else d.REPOSO, azar, 0)
        imagen = [(x + (0.02 if t >= 1.45 else 0), y) for x, y in imagen]
        muestras.append(d.Muestra(0, d.PULGAR, 0, t, imagen, mundo))
    sin_mover, atras = (
        d.desvios_al_retroceder(muestras, tiempos, d.PULGAR, regla, s) for s in (0.0, 0.25)
    )
    assert sin_mover[0] > 60
    assert atras == [0]


def test_ve_que_el_menique_arrastra_al_anular() -> None:
    """@spec REQ-12"""
    normal = d.recortar(grabacion())
    assert d.pose_mantenida(normal)[d.MENIQUE] == 1
    arrastrado = d.recortar(grabacion(arrastre=100))
    assert d.pose_mantenida(arrastrado)[d.MENIQUE] == 0
    assert d.angulo_anular(arrastrado)[d.MENIQUE] > d.angulo_anular(arrastrado)[d.REPOSO] + 80


def test_mide_el_desvio_del_puntero() -> None:
    muestras = []
    for m in grabacion(ruido=0):
        corre = 0.01 if m.clase == d.PULGAR else 0.0
        imagen = [(x + corre, y) for x, y in m.imagen]
        muestras.append(d.Muestra(m.fase, m.clase, m.intento, m.t, imagen, m.mundo))
    assert d.desvios(muestras, d.PULGAR) == pytest.approx([0.02 * 1919] * 8, abs=1.5)
    assert max(d.desvios(muestras, d.MENIQUE)) < 1


def test_graba_etiquetado_guarda_y_vuelve_a_leer(tmp_path, monkeypatch, capsys) -> None:
    """Recorre la prueba entera con respuestas como las de MediaPipe. @spec RNF-08"""
    azar = np.random.default_rng(3)
    g = prueba.Grabadora(FASES)
    total = sum(f.dura for f in FASES)
    for k in range(int((total + 3) * 30)):
        t = 100 + k / 30
        sitio = prueba.situar(FASES, t - g.inicio) if g.inicio is not None else None
        clase = FASES[sitio[0]].clase if sitio else d.REPOSO
        imagen, mundo = mano(clase, azar, 0.002)
        r = SimpleNamespace(
            hand_landmarks=[[SimpleNamespace(x=x, y=y) for x, y in imagen]],
            hand_world_landmarks=[[SimpleNamespace(x=x, y=y, z=z) for x, y, z in mundo]],
        )
        g.capturas[k] = t
        g.respuesta(r, None, k)
    assert g.inicio == pytest.approx(101.5, abs=0.1)
    assert len(g.muestras) == pytest.approx(total * 30, abs=3)
    vista = prueba.dibujar(np.zeros((720, 1280, 3), np.uint8), g, g.inicio + 2)
    assert vista.shape == (450, 800, 3)

    monkeypatch.setattr(prueba, "RESULTADOS", tmp_path)
    monkeypatch.setattr(comun, "RESULTADOS", tmp_path)
    prueba.guardar(g.muestras)
    leidas = prueba.cargar()
    assert len(leidas) == len(g.muestras)
    assert leidas[50].mundo[20] == pytest.approx(g.muestras[50].mundo[20], abs=1e-4)
    prueba.informar(leidas)
    assert "PULGAR: detectado 8 de 8" in capsys.readouterr().out
