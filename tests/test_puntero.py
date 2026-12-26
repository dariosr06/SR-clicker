# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ensayo completo con el modelo real y ratón falso, y las llamadas a Windows."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "lab"))

from comun import MODELO  # isort: skip  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402

import entrada_windows as win  # noqa: E402
from puntero import Puntero, dibujar  # noqa: E402
from puntero_calculo import Control, Estado  # noqa: E402

FOTO = RAIZ / "data" / "pointing_up.jpg"


class RatonFalso:
    def __init__(self) -> None:
        self.actual = (960, 540)
        self.recorrido: list[tuple[int, int]] = []

    def posicion(self) -> tuple[int, int]:
        return self.actual

    def boton_pulsado(self) -> bool:
        return False

    def mover(self, x: int, y: int) -> bool:
        self.actual = (x, y)
        self.recorrido.append(self.actual)
        return True


@pytest.mark.skipif(not (FOTO.exists() and MODELO.exists()), reason="faltan foto o modelo")
def test_mano_que_se_mueve_lleva_el_puntero_y_la_pausa_lo_para() -> None:
    """@spec REQ-02, REQ-03, REQ-06, RNF-13"""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    raton = RatonFalso()
    p = Puntero(Control((1920, 1080)), raton)
    opciones = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=MODELO.read_bytes()),
        running_mode=vision.RunningMode.LIVE_STREAM,
        num_hands=1,
        result_callback=p.respuesta,
    )
    foto = cv2.imread(str(FOTO))
    escala = 600 / foto.shape[0]
    ultimo = None
    with vision.HandLandmarker.create_from_options(opciones) as modelo:
        def enviar(i: int) -> np.ndarray:
            m = np.float32([[escala, 0, 200 + 6 * min(i, 60)], [0, escala, 60]])
            img = cv2.warpAffine(foto, m, (1280, 720), borderValue=(90, 90, 90))
            p.capturas[i * 33] = time.perf_counter()
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            modelo.detect_async(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), i * 33)
            time.sleep(0.033)
            return img

        p.alternar()
        for i in range(75):
            ultimo = enviar(i)
        time.sleep(0.15)
        assert p.control.estado is Estado.CONTROLANDO
        assert len(raton.recorrido) > 55
        # La mano va a la derecha de la imagen, que en espejo es la izquierda del usuario.
        assert raton.recorrido[-1][0] < raton.recorrido[5][0] - 200
        p.alternar()
        time.sleep(0.05)
        movimientos = len(raton.recorrido)
        for i in range(75, 90):
            enviar(i)
        assert len(raton.recorrido) == movimientos
    assert dibujar(ultimo, p, 30, "").shape == (360, 640, 3)


@pytest.mark.parametrize("total", [1920, 1080, 2560, 1366])
def test_cada_pixel_vuelve_a_si_mismo(total: int) -> None:
    """Windows convierte con n * total / 65536. @spec REQ-03"""
    assert all(win.normalizar(x, total) * total // 65536 == x for x in range(total))


def test_sendinput_funciona_sin_mover_el_raton_de_sitio() -> None:
    """Pide la posición en la que ya está: valida la llamada real sin que se note."""
    win.usar_pixeles_reales()
    desvios = []
    for _ in range(15):  # si alguien usa el ratón durante el test, algún intento lo pilla quieto
        antes = win.posicion()
        assert win.mover(*antes)
        time.sleep(0.004)
        desvios.append(max(abs(a - b) for a, b in zip(antes, win.posicion())))
        time.sleep(0.05)
    assert min(desvios) == 0


def test_tecla_global_avisa_y_se_suelta() -> None:
    """Simula el aviso de Windows, sin pulsar teclas. @spec REQ-06"""
    aviso = threading.Event()
    F24 = 0x87  # no está en los teclados normales
    tecla = win.TeclaGlobal(aviso.set, F24)
    assert tecla.iniciar()
    segunda = win.TeclaGlobal(aviso.set, F24)
    assert not segunda.iniciar()  # ocupada: el programa no permitirá activar
    win.user32.PostThreadMessageW(tecla._id, win.WM_HOTKEY, 1, 0)
    assert aviso.wait(1)
    tecla.parar()
    otra = win.TeclaGlobal(aviso.set, F24)
    assert otra.iniciar()
    otra.parar()
