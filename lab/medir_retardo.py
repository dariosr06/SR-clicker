# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""F0.2: retardo de pantalla, cámara y transmisión, sin otra cámara.

La ventana cambia de negro a blanco y se mide cuánto tarda la cámara en verlo.
La cámara tiene que apuntar a la ventana. No guarda ninguna imagen.
AVISO: la ventana cambia de brillo cada 1,2-1,8 segundos. Escape cancela.

@spec RNF-02, RNF-08
"""

from __future__ import annotations

import argparse
import ctypes
import random
import sys
import threading
import time
from dataclasses import dataclass

from comun import Resumen, guardar_csv, resumir  # isort: skip  (antes que numpy)

import cv2
import numpy as np

from medir_camara import BACKENDS

VENTANA = "SR Clicker - prueba de retardo (Escape cancela)"
LADO = 900


@dataclass(frozen=True, slots=True)
class Muestra:
    instante: float
    brillo: np.ndarray  # rejilla pequeña de brillo medio, no la imagen


class LectorBrillo(threading.Thread):
    """Lee la cámara sin parar para que la espera de la ventana no cuente como retardo."""

    def __init__(self, camara: cv2.VideoCapture) -> None:
        super().__init__(daemon=True)
        self._camara = camara
        self._parar = threading.Event()
        self.muestras: list[Muestra] = []

    def run(self) -> None:
        while not self._parar.is_set():
            bien, imagen = self._camara.read()
            if bien:
                ahora = time.perf_counter()
                gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
                rejilla = cv2.resize(gris, (16, 9), interpolation=cv2.INTER_AREA)
                self.muestras.append(Muestra(ahora, rejilla.astype(np.float32)))

    def parar(self) -> None:
        self._parar.set()
        self.join(timeout=2)


def parecido(muestras: list[Muestra], cambios: list[tuple[float, bool]]) -> np.ndarray:
    """Cuánto sigue cada celda a la ventana, de 0 a 1, probando retardos de 0 a 600 ms.

    Se compara con la secuencia conocida de cambios: algo que se mueve por su cuenta no la sigue.
    """
    t = np.array([m.instante for m in muestras])
    b = np.stack([m.brillo.ravel() for m in muestras])
    instantes = np.array([c[0] for c in cambios])
    estados = np.array([0.0] + [float(c[1]) for c in cambios])
    dentro = (t > instantes[0]) & (t <= instantes[-1])
    b = b[dentro] - b[dentro].mean(axis=0)
    norma_b = np.sqrt((b**2).sum(axis=0)) + 1e-6
    mejor = np.zeros(b.shape[1])
    for retardo in np.arange(0, 0.601, 0.03):
        s = estados[np.searchsorted(instantes, t[dentro] - retardo, side="right")]
        s = s - s.mean()
        mejor = np.maximum(mejor, (s @ b) / (norma_b * (np.sqrt((s**2).sum()) + 1e-6)))
    return mejor


def retardos(muestras: list[Muestra], cambios: list[tuple[float, bool]]) -> list[float]:
    """Milisegundos desde cada cambio hasta que la cámara cruza el punto medio."""
    if len(muestras) < 10 or len(cambios) < 4:
        return []
    t = np.array([m.instante for m in muestras])
    b = np.stack([m.brillo.ravel() for m in muestras])
    puntos = parecido(muestras, cambios)
    celdas = puntos >= max(0.6, 0.9 * float(puntos.max()))
    salida: list[float] = []
    if celdas.any():
        serie = b[:, celdas].mean(axis=1)
        for (instante, a_blanco), (siguiente, _) in zip(cambios, cambios[1:]):
            antes = serie[(t > instante - 0.25) & (t <= instante)]
            despues = serie[(t > siguiente - 0.25) & (t <= siguiente)]
            ventana = (t > instante) & (t <= siguiente)
            if len(antes) and len(despues) and abs(despues.mean() - antes.mean()) >= 15:
                medio = (antes.mean() + despues.mean()) / 2
                cruza = serie[ventana] >= medio if a_blanco else serie[ventana] <= medio
                if cruza.any():
                    salida.append(float((t[ventana][int(np.argmax(cruza))] - instante) * 1000))
    return salida


def alternar(n: int) -> list[tuple[float, bool]]:
    """Muestra los cambios con esperas irregulares y anota cuándo se pintó cada uno."""
    pantallas = {v: np.full((LADO, LADO, 3), 255 if v else 0, np.uint8) for v in (False, True)}
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setWindowProperty(VENTANA, cv2.WND_PROP_TOPMOST, 1)
    metricas = ctypes.windll.user32.GetSystemMetrics  # 0 y 1: ancho y alto de la pantalla
    cv2.moveWindow(VENTANA, (metricas(0) - LADO) // 2, max(0, (metricas(1) - LADO) // 2 - 40))
    cambios: list[tuple[float, bool]] = []
    blanco = False
    cancelado = False
    cv2.imshow(VENTANA, pantallas[blanco])
    cancelado = cv2.waitKey(2000) == 27
    while len(cambios) < n + 1 and not cancelado:
        blanco = not blanco
        cv2.imshow(VENTANA, pantallas[blanco])
        cv2.waitKey(1)  # procesa el repintado antes de anotar la hora
        cambios.append((time.perf_counter(), blanco))
        cancelado = cv2.waitKey(random.randint(1200, 1800)) == 27
    cv2.destroyAllWindows()
    return [] if cancelado else cambios


def medir(indice: int, backend: str, ancho: int, alto: int, n: int) -> tuple[list[float], str]:
    camara = cv2.VideoCapture(indice, BACKENDS[backend])
    valores: list[float] = []
    detalle = "la cámara no se abre"
    try:
        if camara.isOpened():
            camara.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
            camara.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
            lector = LectorBrillo(camara)
            lector.start()
            cambios = alternar(n)
            lector.parar()
            valores = retardos(lector.muestras, cambios)
            detalle = f"{len(lector.muestras)} fotogramas, {len(cambios)} cambios pintados"
            if len(lector.muestras) >= 10 and len(cambios) >= 4:
                puntos = parecido(lector.muestras, cambios)
                detalle += (
                    f", parecido máximo {puntos.max():.2f}, "
                    f"{100 * (puntos >= 0.6).mean():.0f} % de la imagen ve la ventana"
                )
    finally:
        camara.release()
    return valores, detalle


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--indice", type=int, default=0)
    analizador.add_argument("--backend", choices=BACKENDS, default="msmf")
    analizador.add_argument("--ancho", type=int, default=1280)
    analizador.add_argument("--alto", type=int, default=720)
    analizador.add_argument("--cambios", type=int, default=24)
    analizador.add_argument("--etiqueta", default="usb", help="usb o wifi, para el CSV")
    a = analizador.parse_args()
    valores, detalle = medir(a.indice, a.backend, a.ancho, a.alto, a.cambios)
    print("Diagnóstico:", detalle)
    codigo = 1
    if len(valores) >= 0.8 * a.cambios:
        s: Resumen = resumir(valores)
        print(f"{a.etiqueta} {a.backend} {a.ancho}x{a.alto}: retardo {s} ms (objetivo ≤ 55)")
        nombre = f"retardo-{a.etiqueta}-{a.backend}-{a.alto}.csv"
        print("CSV:", guardar_csv(nombre, ("ms",), [(round(v, 1),) for v in valores]))
        codigo = 0
    else:
        print(f"Solo {len(valores)} de {a.cambios} cambios vistos: ¿apunta la cámara a la ventana?")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
