# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""F0.1: qué entrega de verdad la cámara. No guarda ninguna imagen.

@spec REQ-01, RNF-08
"""

from __future__ import annotations

import argparse
import sys
import time

from comun import guardar_csv, resumir  # isort: skip  (antes que numpy)

import cv2
import numpy as np


BACKENDS = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW}
TAMANOS = ((640, 480), (1280, 720))


def medir(indice: int, nombre: str, ancho: int, alto: int, segundos: float) -> dict[str, object]:
    """Abre la cámara, lee durante unos segundos y la suelta siempre."""
    inicio = time.perf_counter()
    camara = cv2.VideoCapture(indice, BACKENDS[nombre])
    datos: dict[str, object] = {"abierta": camara.isOpened()}
    try:
        if camara.isOpened():
            camara.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
            camara.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
            camara.set(cv2.CAP_PROP_FPS, 30)
            datos |= leer(camara, segundos)
            datos["arranque_s"] = time.perf_counter() - inicio - segundos
            datos["fps_declarados"] = camara.get(cv2.CAP_PROP_FPS)
    finally:
        camara.release()
    return datos


def leer(camara: cv2.VideoCapture, segundos: float) -> dict[str, object]:
    """Tiempos entre fotogramas, repetidos exactos y nivel de luz."""
    camara.read()  # el primero incluye el arranque
    marcas: list[float] = []
    repetidos = fallos = 0
    previo: np.ndarray | None = None
    brillo = contraste = 0.0
    tamano = (0, 0)
    fin = time.perf_counter() + segundos
    while time.perf_counter() < fin and fallos < 20:
        bien, imagen = camara.read()
        if bien:
            marcas.append(time.perf_counter())
            muestra = imagen[::8, ::8]
            repetidos += previo is not None and np.array_equal(muestra, previo)
            previo = muestra.copy()
            brillo, contraste = float(muestra.mean()), float(muestra.std())
            tamano = (imagen.shape[1], imagen.shape[0])
        else:
            fallos += 1
            time.sleep(0.05)
    saltos = [(b - a) * 1000 for a, b in zip(marcas, marcas[1:])]
    return {
        "tamano": tamano,
        "saltos": saltos,
        "repetidos": repetidos,
        "fallos": fallos,
        "brillo": brillo,
        "contraste": contraste,
    }


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--indice", type=int, default=0)
    analizador.add_argument("--segundos", type=float, default=5)
    args = analizador.parse_args()
    filas = []
    for nombre in BACKENDS:
        for ancho, alto in TAMANOS:
            d = medir(args.indice, nombre, ancho, alto, args.segundos)
            saltos = d.get("saltos") or []
            if not saltos:
                print(f"{nombre} {ancho}x{alto}: abierta={d['abierta']}, sin imagen")
                continue
            s = resumir(saltos)
            fps = 1000 * len(saltos) / sum(saltos)
            print(
                f"{nombre} pide {ancho}x{alto}, da {d['tamano'][0]}x{d['tamano'][1]}: "
                f"{fps:.1f} fps reales | entre fotogramas {s} ms | repetidos {d['repetidos']} | "
                f"fallos {d['fallos']} | arranque {d['arranque_s']:.1f} s | "
                f"brillo {d['brillo']:.0f}, contraste {d['contraste']:.0f}"
            )
            filas += [(nombre, *d["tamano"], round(t, 2)) for t in saltos]
    if filas:
        print("CSV:", guardar_csv("camara.csv", ("backend", "ancho", "alto", "ms"), filas))
    return 0 if filas else 1


if __name__ == "__main__":
    sys.exit(main())
