# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ensayo completo: modelo real, ventana provisional, cámara y ratón falsos."""

from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "lab"))

from comun import MODELO  # isort: skip  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402

from puntero import ESTADOS, Banco, dibujar  # noqa: E402
from sr_clicker.application.ports import Frame  # noqa: E402
from sr_clicker.domain.control import ControlState  # noqa: E402
from sr_clicker.domain.geometry import ScreenPx, ScreenSize  # noqa: E402
from sr_clicker.domain.gestures import MouseButton  # noqa: E402
from sr_clicker.domain.result import Ok  # noqa: E402
from sr_clicker.infrastructure.hand_tracker import MediaPipeHandTracker  # noqa: E402

FOTO = RAIZ / "data" / "pointing_up.jpg"
PANTALLA = ScreenSize(1920, 1080)


class RatonFalso:
    def __init__(self) -> None:
        self.actual = ScreenPx(960, 540)
        self.recorrido: list[ScreenPx] = []
        self.pulsados: set[MouseButton] = set()
        self.botones: list = []

    def screen_size(self):
        return Ok(PANTALLA)

    def position(self):
        return Ok(self.actual)

    def any_button_down(self) -> bool:
        return False

    def move_to(self, p):
        self.actual = p
        self.recorrido.append(p)
        return Ok(None)

    def button(self, accion):
        self.botones.append(accion)
        (self.pulsados.add if accion.pressed else self.pulsados.discard)(accion.button)
        return Ok(None)

    def confirm_releases(self) -> None: ...

    def release_all(self) -> None:
        self.pulsados.clear()


class CamaraFalsa:
    """La foto de una mano que se desplaza a la derecha de la imagen, a 30 por segundo."""

    def __init__(self) -> None:
        self.foto = cv2.imread(str(FOTO))
        self.i = 0

    def open(self):
        return Ok(None)

    def next_frame(self):
        time.sleep(1 / 30)
        self.i += 1
        escala = 600 / self.foto.shape[0]
        m = np.float32([[escala, 0, 200 + 6 * min(self.i, 70)], [0, escala, 60]])
        imagen = cv2.warpAffine(self.foto, m, (1280, 720), borderValue=(90, 90, 90))
        imagen[0, 0] = self.i % 250  # el ruido que tiene cualquier cámara
        return Ok(Frame(imagen, time.perf_counter()))

    def close(self) -> None: ...


@pytest.mark.skipif(not (FOTO.exists() and MODELO.exists()), reason="faltan foto o modelo")
def test_mano_que_se_mueve_lleva_el_puntero_y_la_pausa_lo_para() -> None:
    """@spec REQ-02, REQ-03, REQ-06, REQ-10, RNF-13"""
    raton = RatonFalso()
    b = Banco(CamaraFalsa(), MediaPipeHandTracker(MODELO), raton, PANTALLA, tecla_lista=True)
    assert isinstance(b.bucle.start(), Ok)
    time.sleep(0.4)
    b.bucle.toggle()
    time.sleep(2.2)
    foto = b.bucle.snapshot()
    assert foto.state is ControlState.TRACKING and foto.hand is not None
    assert len(raton.recorrido) > 25
    # La mano va a la derecha de la imagen, que en espejo es la izquierda del usuario.
    assert raton.recorrido[-1].x < raton.recorrido[3].x - 200
    assert raton.botones == []  # señalar no es hacer clic
    assert dibujar(b, foto, "").shape == (360, 640, 3)
    b.bucle.toggle()
    movimientos = len(raton.recorrido)
    time.sleep(0.4)
    assert len(raton.recorrido) == movimientos
    b.bucle.stop()
    assert b.registro and len(b.registro[0]) == 11


def test_todos_los_estados_tienen_texto() -> None:
    """@spec REQ-10"""
    assert set(ESTADOS) == set(ControlState)
    assert len({texto for texto, _ in ESTADOS.values()}) == len(ESTADOS)
