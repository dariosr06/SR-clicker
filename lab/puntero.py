# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""F0.5: mueve el puntero de Windows con el dedo índice.

Empieza en pausa. F8 activa y pausa desde cualquier programa; mover el ratón también lo frena.
Con la ventana delante: arrastra el rectángulo o usa las flechas para moverlo, + y - cambian
su tamaño, T mide el temblor 5 s, E cambia el espejo y Escape o la X salen. No guarda imágenes.

@spec REQ-03, REQ-04, REQ-06, REQ-07, REQ-08, REQ-12, RNF-05, RNF-08, RNF-09
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
import threading
import time
from collections import deque

from comun import MODELO, guardar_csv, resumir  # isort: skip  (antes que numpy)

import cv2
import numpy as np

import entrada_windows as win
from medir_camara import BACKENDS
from puntero_calculo import Arrastre, Control, Estado, a_pixeles, temblor

VENTANA = "SR Clicker - prueba"
VISTA = (640, 360)
PASO = 0.02
# Códigos de cv2.waitKeyEx en Windows: izquierda, arriba, derecha y abajo, según se ve.
FLECHAS = {2424832: (-PASO, 0.0), 2490368: (0.0, -PASO), 2555904: (PASO, 0.0), 2621440: (0.0, PASO)}
COLORES = {
    Estado.PAUSADO: (78, 193, 242),
    Estado.BUSCANDO: (239, 236, 232),
    Estado.CONTROLANDO: (138, 214, 91),
    Estado.CEDIDO: (78, 193, 242),
}


class Puntero:
    """Une las respuestas de MediaPipe con el puntero. Cada una llega en un hilo suyo."""

    def __init__(self, control: Control, dispositivo=win) -> None:
        self.control = control
        self.activo = threading.Event()
        self.cerrojo = threading.Lock()
        self.mano: list[tuple[float, float]] | None = None
        self.capturas: dict[int, float] = {}
        self.propia_ms: deque[float] = deque(maxlen=20000)
        self.medida: list[tuple[float, float, int, int]] | None = None
        self._disp = dispositivo

    def alternar(self) -> None:
        """La llama el hilo de la tecla. Pausar no espera a nadie."""
        if self.activo.is_set():
            self.activo.clear()
        else:
            with self.cerrojo:
                self.control.reiniciar()
            self.activo.set()

    def respuesta(self, resultado, _imagen, ts: int) -> None:
        """Un resultado del modelo: decide y mueve."""
        with self.cerrojo:
            capturado = self.capturas.pop(ts, None)
            hay = bool(resultado.hand_landmarks)
            imagen = [(p.x, p.y) for p in resultado.hand_landmarks[0]] if hay else None
            mundo = [(p.x, p.y, p.z) for p in resultado.hand_world_landmarks[0]] if hay else None
            self.mano = imagen
            if capturado is not None and self.activo.is_set():
                destino = self.control.actualizar(
                    imagen, mundo, self._disp.posicion(), self._disp.boton_pulsado(), capturado
                )
                # Se vuelve a mirar justo antes de mover, por si se acaba de pausar.
                if destino is not None and self.activo.is_set():
                    self._disp.mover(*destino)
                    self.propia_ms.append((time.perf_counter() - capturado) * 1000)
                    if self.medida is not None and self.control.crudo is not None:
                        crudo = a_pixeles(self.control.crudo, self.control.pantalla)
                        self.medida.append((*crudo, *destino))


def dibujar(imagen: np.ndarray, p: Puntero, fps: float, aviso: str) -> np.ndarray:
    zona = p.control.zona
    vista = cv2.resize(imagen, VISTA, interpolation=cv2.INTER_AREA)
    vista = cv2.flip(vista, 1) if zona.espejo else vista
    estado = p.control.estado if p.activo.is_set() else Estado.PAUSADO
    color = COLORES[estado]

    def pixel(x: float, y: float) -> tuple[int, int]:
        vx, vy = zona.a_vista((x, y))
        return int(vx * VISTA[0]), int(vy * VISTA[1])

    a = pixel(zona.centro[0] - zona.ancho / 2, zona.centro[1] - zona.alto / 2)
    b = pixel(zona.centro[0] + zona.ancho / 2, zona.centro[1] + zona.alto / 2)
    cv2.rectangle(vista, a, b, (255, 194, 76), 1)
    for i, punto in enumerate(p.mano or [] if p.activo.is_set() else []):
        cv2.circle(vista, pixel(*punto), 7 if i == 8 else 2, (255, 194, 76), -1 if i != 8 else 2)
    cv2.rectangle(vista, (0, 0), (VISTA[0], 28), (26, 23, 20), -1)
    cv2.putText(vista, estado.value, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1, cv2.LINE_AA)
    pie = aviso or f"{fps:.0f} fps | zona {zona.ancho:.0%} | arrastra o flechas  +/- tamano  T temblor  E espejo  Esc"
    cv2.rectangle(vista, (0, VISTA[1] - 24), VISTA, (26, 23, 20), -1)
    cv2.putText(vista, pie, (8, VISTA[1] - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (239, 236, 232), 1, cv2.LINE_AA)
    return vista


def informe_temblor(medida: list[tuple[float, float, int, int]]) -> str:
    if len(medida) < 60:
        return "Temblor: pocas muestras, repite sin dejar de senalar"
    crudo = resumir(temblor([(m[0], m[1]) for m in medida]))
    filtrado = resumir(temblor([(m[2], m[3]) for m in medida]))
    guardar_csv("temblor.csv", ("crudo_x", "crudo_y", "x", "y"), medida)
    texto = f"Temblor P95: {filtrado.p95:.0f} px (sin filtro {crudo.p95:.0f} px)"
    print(texto, f"| n={filtrado.n}")
    return texto


def conectar_raton(p: Puntero) -> None:
    """Arrastrar el rectángulo en la vista previa lo cambia de sitio. @spec REQ-08"""
    arrastre = Arrastre()

    def al_usar(evento: int, x: int, y: int, _marcas: int, _dato: object) -> None:
        vista = (x / VISTA[0], y / VISTA[1])
        if evento == cv2.EVENT_LBUTTONDOWN:
            arrastre.pulsar(p.control.zona, vista)
        elif evento == cv2.EVENT_MOUSEMOVE:
            p.control.zona = arrastre.mover(p.control.zona, vista)
        elif evento == cv2.EVENT_LBUTTONUP:
            arrastre.soltar()

    cv2.setMouseCallback(VENTANA, al_usar)


def bucle(camara: cv2.VideoCapture, modelo, mp, p: Puntero) -> None:
    """Captura y ventana. En pausa no se envía nada al modelo. @spec RNF-06"""
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setWindowProperty(VENTANA, cv2.WND_PROP_TOPMOST, 1)
    conectar_raton(p)
    cerrada = False
    inicio, ultimo_ts, fps, previo = time.perf_counter(), -1, 0.0, time.perf_counter()
    aviso, fin_medida, tecla = "", 0.0, -1
    vista_previa: np.ndarray | None = None
    repetido_desde = time.perf_counter()
    while tecla != 27 and not cerrada:
        bien, imagen = camara.read()
        ahora = time.perf_counter()
        muestra = imagen[::16, ::16] if bien else None
        if bien and (vista_previa is None or not np.array_equal(muestra, vista_previa)):
            repetido_desde, vista_previa = ahora, muestra.copy()
        if ahora - repetido_desde > 0.5 and p.activo.is_set():
            p.activo.clear()  # imagen congelada o cámara perdida: nunca mover a ciegas
            aviso = "Camara sin imagen nueva: en pausa"
        if bien:
            fps = 0.9 * fps + 0.1 / max(ahora - previo, 1e-3)
            previo = ahora
            if p.activo.is_set():
                ts = max(ultimo_ts + 1, int((ahora - inicio) * 1000))
                ultimo_ts = ts
                rgb = cv2.cvtColor(imagen, cv2.COLOR_BGR2RGB)
                with p.cerrojo:
                    p.capturas = {k: v for k, v in p.capturas.items() if ts - k < 1000}
                    p.capturas[ts] = ahora
                modelo.detect_async(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
            if p.medida is not None and ahora > fin_medida:
                with p.cerrojo:
                    medida, p.medida = p.medida, None
                aviso = informe_temblor(medida)
            cv2.imshow(VENTANA, dibujar(imagen, p, fps, aviso))
        tecla = cv2.waitKeyEx(1)
        cerrada = bien and cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1
        zona = p.control.zona
        if tecla == ord("t"):
            p.medida, fin_medida = [], ahora + 5
            aviso = "Midiendo 5 s: senala y deja el dedo quieto"
        elif tecla == ord("e"):
            p.control.zona = dataclasses.replace(zona, espejo=not zona.espejo)
        elif tecla in FLECHAS:
            vx, vy = zona.a_vista(zona.centro)
            dx, dy = FLECHAS[tecla]
            p.control.zona = zona.ajustada(centro=zona.a_vista((vx + dx, vy + dy)))
        elif tecla in (ord("+"), ord("-")):
            paso = 0.05 if tecla == ord("+") else -0.05
            p.control.zona = zona.ajustada(lado=zona.ancho + paso)


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--indice", type=int, default=0)
    analizador.add_argument("--backend", choices=BACKENDS, default="dshow")
    args = analizador.parse_args()

    win.usar_pixeles_reales()
    p = Puntero(Control(win.tamano_pantalla()))
    tecla = win.TeclaGlobal(p.alternar)
    if not tecla.iniciar():
        print("Otro programa usa F8. Sin tecla de pausa no se puede activar.", file=sys.stderr)
        return 1
    codigo = 0
    camara = cv2.VideoCapture(args.indice, BACKENDS[args.backend])
    try:
        if camara.isOpened():
            camara.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            camara.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            import mediapipe as mp
            from mediapipe.tasks.python import BaseOptions, vision

            opciones = vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_buffer=MODELO.read_bytes()),
                running_mode=vision.RunningMode.LIVE_STREAM,
                num_hands=1,
                result_callback=p.respuesta,
            )
            with vision.HandLandmarker.create_from_options(opciones) as modelo:
                print("Listo. Pulsa F8 para activar o pausar.")
                bucle(camara, modelo, mp, p)
                p.activo.clear()
        else:
            print("No se puede abrir la cámara. ¿Está Iriun abierto?", file=sys.stderr)
            codigo = 1
    finally:
        p.activo.clear()
        camara.release()
        cv2.destroyAllWindows()
        tecla.parar()
    if p.propia_ms:
        print("Latencia propia:", resumir(list(p.propia_ms)), "ms (límite P95 33)")
        guardar_csv("puntero.csv", ("ms",), [(round(v, 2),) for v in p.propia_ms])
        print("Movimientos ignorados por Windows:", p.control.arbitro.bloqueos)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
