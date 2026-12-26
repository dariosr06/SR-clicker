# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""F0.7: prueba guiada de pulgar y meñique. No mueve el puntero ni hace clic.

La ventana dice qué hacer. Empieza sola cuando ve la mano señalando; Escape cancela.
No guarda imágenes: solo los 21 puntos de la mano, en data/resultados (que git ignora).

    python lab/medir_dedos.py              graba y analiza
    python lab/medir_dedos.py --analizar   repite el análisis, sin cámara

@spec REQ-12, REQ-15, RNF-08
"""

from __future__ import annotations

import argparse
import csv
import itertools
import random
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

from comun import MODELO, RESULTADOS, guardar_csv, resumir  # isort: skip  (antes que numpy)

import cv2
import numpy as np

import dedos_calculo as d
from medir_camara import BACKENDS
from puntero_calculo import Pose

VENTANA = "SR Clicker - pulgar y menique"
VISTA = (800, 450)
FICHERO = "dedos.csv"
TEXTOS = {
    d.REPOSO: ("SENALA, pulgar y menique recogidos", (239, 236, 232)),
    d.PULGAR: ("LEVANTA EL PULGAR", (138, 214, 91)),
    d.MENIQUE: ("LEVANTA EL MENIQUE", (78, 193, 242)),
    d.MOVER: ("MUEVE LA MANO SENALANDO, sin levantar otros", (255, 194, 76)),
}


@dataclass(frozen=True, slots=True)
class Fase:
    clase: str
    intento: int
    dura: float


def guion(repeticiones: int = 8, semilla: int = 7) -> list[Fase]:
    """Reposo y dedo alternados, con los dedos mezclados para no ir por delante de la orden."""
    azar = random.Random(semilla)
    fases = []
    for intento in range(repeticiones):
        dedos = [d.PULGAR, d.MENIQUE]
        azar.shuffle(dedos)
        for dedo in dedos:
            fases += [Fase(d.REPOSO, intento, 1.6), Fase(dedo, intento, 1.8)]
    return [*fases, Fase(d.MOVER, 0, 6.0), Fase(d.MOVER, 1, 6.0)]


def situar(fases: Sequence[Fase], t: float) -> tuple[int, float] | None:
    """En qué fase cae ese instante y cuánto lleva; None si ya ha terminado."""
    inicio, sitio = 0.0, None
    for i, fase in enumerate(fases):
        if sitio is None and inicio <= t < inicio + fase.dura:
            sitio = (i, t - inicio)
        inicio += fase.dura
    return sitio


class Grabadora:
    """Recibe las manos en el hilo de MediaPipe y las etiqueta según cuándo se vieron."""

    def __init__(self, fases: Sequence[Fase]) -> None:
        self.fases = fases
        self.muestras: list[d.Muestra] = []
        self.inicio: float | None = None
        self.capturas: dict[int, float] = {}
        self.sin_mano = 0
        self.cerrojo = threading.Lock()
        self.mano: list[tuple[float, float]] | None = None
        self._pose = Pose()
        self._desde: float | None = None

    def respuesta(self, r, _imagen, ts: int) -> None:
        with self.cerrojo:
            capturado = self.capturas.pop(ts, None)
            hay = bool(r.hand_landmarks)
            self.mano = [(p.x, p.y) for p in r.hand_landmarks[0]] if hay else None
            mundo = [(p.x, p.y, p.z) for p in r.hand_world_landmarks[0]] if hay else None
            if capturado is not None:
                self._anotar(capturado, mundo)

    def _anotar(self, ahora: float, mundo) -> None:
        if self.inicio is None:
            senala = mundo is not None and self._pose.actualizar(mundo)
            self._desde = (self._desde or ahora) if senala else None
            if self._desde is not None and ahora - self._desde > 1.5:
                self.inicio = ahora
        else:
            sitio = situar(self.fases, ahora - self.inicio)
            if sitio is not None and mundo is not None and self.mano is not None:
                fase = self.fases[sitio[0]]
                self.muestras.append(
                    d.Muestra(sitio[0], fase.clase, fase.intento, sitio[1], self.mano, mundo)
                )
            elif sitio is not None:
                self.sin_mano += 1


def dibujar(imagen: np.ndarray, g: Grabadora, ahora: float) -> np.ndarray:
    vista = cv2.flip(cv2.resize(imagen, VISTA, interpolation=cv2.INTER_AREA), 1)
    texto, color, hecho = "SENALA CON EL INDICE PARA EMPEZAR", (239, 236, 232), 0.0
    sitio = situar(g.fases, ahora - g.inicio) if g.inicio is not None else None
    if sitio is not None:
        fase = g.fases[sitio[0]]
        texto, color = TEXTOS[fase.clase]
        hecho = (ahora - g.inicio) / sum(f.dura for f in g.fases)
    for i, (x, y) in enumerate(g.mano or []):
        centro = (int((1 - x) * VISTA[0]), int(y * VISTA[1]))
        cv2.circle(vista, centro, 5 if i in (4, 8, 20) else 2, color, -1)
    cv2.rectangle(vista, (0, 0), (VISTA[0], 64), (26, 23, 20), -1)
    cv2.putText(vista, texto, (14, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)
    cv2.rectangle(vista, (0, VISTA[1] - 8), (int(hecho * VISTA[0]), VISTA[1]), color, -1)
    return vista


def grabar(camara: cv2.VideoCapture, modelo, mp, g: Grabadora) -> bool:
    """Devuelve True si se ha completado; False si se cancela o la cámara falla."""
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setWindowProperty(VENTANA, cv2.WND_PROP_TOPMOST, 1)
    arranque, ultimo, fallos = time.perf_counter(), -1, 0
    completo = cancelado = False
    while not completo and not cancelado:
        bien, imagen = camara.read()
        ahora = time.perf_counter()
        fallos = 0 if bien else fallos + 1
        if bien:
            ultimo = max(ultimo + 1, int((ahora - arranque) * 1000))
            rgb = cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB)
            with g.cerrojo:
                g.capturas = {k: v for k, v in g.capturas.items() if ultimo - k < 1000}
                g.capturas[ultimo] = ahora
            modelo.detect_async(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ultimo)
            cv2.imshow(VENTANA, dibujar(imagen, g, ahora))
        else:
            time.sleep(0.02)
        tecla = cv2.waitKey(1) & 0xFF
        cerrada = bien and cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1
        completo = g.inicio is not None and situar(g.fases, ahora - g.inicio) is None
        cancelado = tecla == 27 or cerrada or fallos > 100
    return completo


def guardar(muestras: Sequence[d.Muestra]) -> None:
    cabecera = ["fase", "clase", "intento", "t"]
    cabecera += [f"i{k}{eje}" for k in range(21) for eje in "xy"]
    cabecera += [f"m{k}{eje}" for k in range(21) for eje in "xyz"]
    filas = [
        [m.fase, m.clase, m.intento, round(m.t, 4)]
        + [round(v, 5) for p in m.imagen for v in p]
        + [round(v, 5) for p in m.mundo for v in p]
        for m in muestras
    ]
    print("Guardado:", guardar_csv(FICHERO, cabecera, filas))


def cargar(nombre: str = FICHERO) -> list[d.Muestra]:
    with (RESULTADOS / nombre).open(encoding="utf-8") as f:
        filas = list(csv.reader(f))[1:]
    muestras = []
    for fila in filas:
        v = [float(x) for x in fila[4:]]
        imagen = [(v[k], v[k + 1]) for k in range(0, 42, 2)]
        mundo = [(v[k], v[k + 1], v[k + 2]) for k in range(42, 105, 3)]
        muestras.append(
            d.Muestra(int(fila[0]), fila[1], int(fila[2]), float(fila[3]), imagen, mundo)
        )
    return muestras


def informar(muestras: Sequence[d.Muestra]) -> None:
    """Escribe las respuestas de F0.7."""
    utiles = d.recortar(muestras)
    inicios = list(itertools.accumulate((f.dura for f in guion()), initial=0.0))
    tiempos = [inicios[m.fase] + m.t for m in muestras]
    print(f"{len(muestras)} manos, {len(utiles)} útiles")
    for dedo in (d.PULGAR, d.MENIQUE):
        r = d.evaluar_dedo(dedo, utiles)
        print(f"\n{dedo.upper()}: detectado {r.detectados} de {r.intentos}")
        print(f"  falsos sin levantarlo: {r.falsos_quieto} de {r.fases_quieto} fases")
        print(f"  falsos moviendo la mano 12 s: {r.falsos_moviendo}")
        for regla in r.reglas:
            print(f"  regla: {regla.rasgo}, umbral {regla.umbral:.2f}, {regla.acierto:.0%} al ajustar")
        print("  desvío del puntero, px sin filtrar:", resumir(d.desvios(muestras, dedo)))
        for atras in (0.0, 0.15, 0.25):
            desvios = d.desvios_al_retroceder(muestras, tiempos, dedo, r.reglas[0], atras)
            if desvios:
                print(f"  clic colocado {atras:.2f} s antes:", resumir(desvios))
    print("\nControl mantenido:", {c: f"{v:.0%}" for c, v in d.pose_mantenida(utiles).items()})
    print("Ángulo del anular:", {c: round(v) for c, v in d.angulo_anular(utiles).items()})


def sesion(indice: int, backend: str) -> list[d.Muestra]:
    """Abre cámara y modelo, graba y lo suelta todo. Lista vacía si no se completa."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    g = Grabadora(guion())
    completo = False
    camara = cv2.VideoCapture(indice, BACKENDS[backend])
    try:
        if camara.isOpened():
            camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            opciones = vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=MODELO.read_bytes()),
                running_mode=vision.RunningMode.LIVE_STREAM,
                num_hands=1,
                result_callback=g.respuesta,
            )
            with vision.HandLandmarker.create_from_options(opciones) as modelo:
                completo = grabar(camara, modelo, mp, g)
        else:
            print("No se puede abrir la cámara. ¿Está Iriun abierto?", file=sys.stderr)
    finally:
        camara.release()
        cv2.destroyAllWindows()
    print(f"Fotogramas sin mano: {g.sin_mano}")
    return g.muestras if completo else []


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--indice", type=int, default=0)
    analizador.add_argument("--backend", choices=BACKENDS, default="dshow")
    analizador.add_argument("--analizar", action="store_true")
    analizador.add_argument("--fichero", default=FICHERO, help="el que lee --analizar")
    args = analizador.parse_args()

    muestras = cargar(args.fichero) if args.analizar else sesion(args.indice, args.backend)
    if muestras and not args.analizar:
        guardar(muestras)
    if muestras:
        informar(muestras)
    else:
        print("Prueba sin completar: no se guarda nada.", file=sys.stderr)
    return 0 if muestras else 1


if __name__ == "__main__":
    sys.exit(main())
