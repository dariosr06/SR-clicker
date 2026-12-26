# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""F0.3: tiempo y memoria del modelo de manos en este PC, sin usar la cámara.

Mueve una foto fija para imitar vídeo. Mide el coste del modelo, no su acierto con manos reales.

@spec RNF-05, RNF-06
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path

from comun import MODELO, RAIZ, guardar_csv, resumir  # isort: skip  (antes que numpy)

import cv2
import numpy as np
import psutil


FPS = 30
CALENTAMIENTO = 20


def memoria_mb() -> float:
    """Memoria reservada por el proceso, esté en RAM o en el fichero de paginación."""
    return psutil.Process().memory_info().private / 2**20


def fotogramas(foto: np.ndarray, ancho: int, alto: int, n: int) -> list[np.ndarray]:
    """La foto encajada en el tamaño pedido, con vaivén y ruido de cámara."""
    escala = min(ancho / foto.shape[1], alto / foto.shape[0]) * 0.9
    azar = np.random.default_rng(0)
    ruido = azar.normal(0, 4, (alto, ancho, 3)).astype(np.int16)
    salida = []
    for i in range(n):
        dx = (ancho - foto.shape[1] * escala) / 2 + 25 * np.sin(i / 8)
        dy = (alto - foto.shape[0] * escala) / 2 + 12 * np.cos(i / 11)
        m = np.float32([[escala, 0, dx], [0, escala, dy]])
        img = cv2.warpAffine(foto, m, (ancho, alto), borderValue=(90, 90, 90))
        movido = np.roll(ruido, i * 7, axis=1)
        salida.append(np.clip(img.astype(np.int16) + movido, 0, 255).astype(np.uint8))
    return salida


def medir_directo(mp, vision, base, imagenes: list[np.ndarray], n: int) -> dict[str, object]:
    """Modo en directo a 30 fps: del envío a la respuesta, y cuántos se descartan."""
    enviado: dict[int, float] = {}
    recibido: dict[int, tuple[float, int]] = {}
    cerrojo = threading.Lock()  # la respuesta llega en un hilo de MediaPipe

    def respuesta(resultado, _imagen, ts: int) -> None:
        with cerrojo:
            recibido[ts] = (time.perf_counter(), len(resultado.hand_landmarks))

    opciones = vision.HandLandmarkerOptions(
        base_options=base,
        running_mode=vision.RunningMode.LIVE_STREAM,
        num_hands=1,
        result_callback=respuesta,
    )
    proceso = psutil.Process()
    with vision.HandLandmarker.create_from_options(opciones) as modelo:
        inicio = time.perf_counter()
        cpu0 = sum(proceso.cpu_times()[:2])
        for i in range(n):
            espera = inicio + i / FPS - time.perf_counter()
            if espera > 0:
                time.sleep(espera)
            ts = int(i * 1000 / FPS)
            enviado[ts] = time.perf_counter()
            rgb = cv2.cvtColor(imagenes[i % len(imagenes)], cv2.COLOR_BGR2RGB)
            modelo.detect_async(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
        time.sleep(0.3)
        duracion = time.perf_counter() - inicio
        cpu = (sum(proceso.cpu_times()[:2]) - cpu0) / duracion / psutil.cpu_count() * 100
        memoria = memoria_mb()
    marcas = [ts for i, ts in enumerate(sorted(enviado)) if i >= CALENTAMIENTO]
    tiempos = [(recibido[ts][0] - enviado[ts]) * 1000 for ts in marcas if ts in recibido]
    return {
        "tiempos": tiempos,
        "descartados": len(marcas) - len(tiempos),
        "con_mano": sum(recibido[ts][1] > 0 for ts in marcas if ts in recibido),
        "cpu": cpu,
        "memoria": memoria,
    }


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--foto", type=Path, default=RAIZ / "data" / "manos.jpg")
    analizador.add_argument("--fotogramas", type=int, default=320)
    args = analizador.parse_args()

    foto = cv2.imdecode(np.fromfile(args.foto, np.uint8), cv2.IMREAD_COLOR)
    antes = memoria_mb()
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    # El modelo se pasa como bytes: así no importan los espacios ni las tildes de la ruta.
    base = BaseOptions(model_asset_buffer=MODELO.read_bytes())
    print(f"Memoria: {antes:.0f} MB antes de MediaPipe, {memoria_mb():.0f} MB tras importarlo")
    filas = []
    for ancho, alto in ((640, 360), (960, 540), (1280, 720)):
        # 60 imágenes en bucle: guardarlas todas falsearía la medida de memoria.
        imagenes = fotogramas(foto, ancho, alto, 60)
        propias = sum(i.nbytes for i in imagenes) / 2**20
        r = medir_directo(mp, vision, base, imagenes, args.fotogramas)
        s = resumir(r["tiempos"])
        print(
            f"{ancho}x{alto}: {s} ms | descartados {r['descartados']} | con mano "
            f"{r['con_mano']}/{s.n} | CPU {r['cpu']:.0f} % | memoria "
            f"{r['memoria'] - propias:.0f} MB"
        )
        filas += [(ancho, alto, round(t, 2)) for t in r["tiempos"]]
    print("CSV:", guardar_csv("modelo.csv", ("ancho", "alto", "ms"), filas))
    return 0


if __name__ == "__main__":
    sys.exit(main())
