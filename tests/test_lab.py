# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Los números de F0 solo valen si el cálculo es correcto: se prueba con datos conocidos."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab"))

from comun import resumir  # noqa: E402
from medir_retardo import Muestra, retardos  # noqa: E402


def camara_simulada(retardo_s: float, fps: float = 30, ve_ventana: bool = True, ruido: float = 2,
                    persona: bool = False):
    """Cambios conocidos y lo que vería una cámara con ese retardo."""
    azar = np.random.default_rng(1)
    cambios = []
    t = 2.0
    blanco = False
    for _ in range(25):
        blanco = not blanco
        cambios.append((t, blanco))
        t += azar.uniform(1.2, 1.8)
    muestras = []
    for llegada in np.arange(0.01, t, 1 / fps):
        estado = False
        for instante, valor in cambios:
            if instante <= llegada - retardo_s:
                estado = valor
        rejilla = np.full((9, 16), 60.0) + azar.normal(0, ruido, (9, 16))
        if ve_ventana:
            rejilla[2:6, 4:10] += 120 if estado else 0
        if persona:  # alguien que se mueve, con más contraste que la ventana
            rejilla[:, 11:] += 170 * (np.sin(llegada * 2.1) > 0)
        muestras.append(Muestra(float(llegada), rejilla.astype(np.float32)))
    return muestras, cambios


@pytest.mark.parametrize("real_ms", [20, 55, 120, 300])
def test_retardo_recupera_el_valor_real(real_ms: int) -> None:
    """@spec RNF-02. A 30 fps el cambio se ve de media medio fotograma (17 ms) más tarde."""
    valores = retardos(*camara_simulada(real_ms / 1000))
    assert len(valores) == 24
    assert resumir(valores).mediana == pytest.approx(real_ms + 17, abs=9)
    assert min(valores) >= real_ms - 1


def test_alguien_moviendose_no_estropea_la_medida() -> None:
    """Fallo real del 26-12-2026: solo se vieron 5 de 24 cambios."""
    valores = retardos(*camara_simulada(0.12, persona=True))
    assert len(valores) >= 22
    assert resumir(valores).mediana == pytest.approx(137, abs=9)


def test_si_la_camara_no_ve_la_ventana_no_inventa_retardo() -> None:
    assert retardos(*camara_simulada(0.05, ve_ventana=False, ruido=4)) == []


def test_resumen_usa_valores_medidos() -> None:
    r = resumir(list(range(1, 101)))
    assert (r.mediana, r.p95, r.maximo) == (50.5, 95, 100)


def test_resumen_vacio_se_rechaza() -> None:
    with pytest.raises(ValueError):
        resumir([])
