# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ventana provisional del puntero: el índice mueve, el pulgar es el botón izquierdo y el meñique
el derecho. La aplicación de verdad está en `src/sr_clicker`; aquí solo se ve y se mide.

Empieza en pausa. F8 activa y pausa desde cualquier programa; mover el ratón también lo frena.
Con la ventana delante: arrastra el rectángulo o usa las flechas para moverlo, + y - cambian
su tamaño, C quita o pone los clics, T mide el temblor 5 s, E cambia el espejo y Escape o la X
salen. No guarda imágenes.

@spec REQ-03, REQ-06, REQ-08, REQ-10, REQ-15, RNF-05, RNF-08
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import sys
import textwrap
import time
from collections import deque

from comun import MODELO, RAIZ, guardar_csv, resumir  # isort: skip  (antes que numpy)

sys.path.insert(0, str(RAIZ / "src"))

import cv2
import numpy as np

from medir_camara import BACKENDS
from puntero_calculo import Arrastre, Zona, a_pixeles, temblor
from sr_clicker.application.control_loop import ControlLoop, UiSnapshot
from sr_clicker.application.ports import FrameSource, HandTracker, PointerDevice
from sr_clicker.domain.control import ControlState, ControlStateMachine
from sr_clicker.domain.geometry import ActiveZone, ImagePoint, ScreenSize
from sr_clicker.domain.gestures import GestureInterpreter, MouseButton
from sr_clicker.domain.hand import (
    INDEX,
    MIDDLE,
    MIDDLE_MCP,
    MIDDLE_PIP,
    PINKY_MCP,
    PINKY_TIP,
    RING,
    THUMB_TIP,
    WRIST,
    HandObservation,
)
from sr_clicker.domain.pointer import MoveTo, PointerCommand, PointerController
from sr_clicker.domain.result import Err
from sr_clicker.domain.smoothing import PointSmoother
from sr_clicker.infrastructure.camera import OpenCvCamera
from sr_clicker.infrastructure.camera_names import camera_names
from sr_clicker.infrastructure.hand_tracker import MediaPipeHandTracker
from sr_clicker.infrastructure.windows_input import GlobalHotkey, WindowsPointer, use_real_pixels

NOMBRES = {MouseButton.LEFT: "izquierdo", MouseButton.RIGHT: "derecho"}
REGISTRO = ("t", "pulgar", "menique", "indice", "corazon", "anular", "estado", "x", "y", "botones", "mano")
VENTANA = "SR Clicker - prueba"
VISTA = (640, 360)
PASO = 0.02
# Códigos de cv2.waitKeyEx en Windows: izquierda, arriba, derecha y abajo, según se ve.
FLECHAS = {2424832: (-PASO, 0.0), 2490368: (0.0, -PASO), 2555904: (PASO, 0.0), 2621440: (0.0, PASO)}
AMBAR, BLANCO, VERDE, ROJO = (78, 193, 242), (239, 236, 232), (138, 214, 91), (110, 110, 255)
ESTADOS = {
    ControlState.PAUSED: ("EN PAUSA - F8 para activar", AMBAR),
    ControlState.CALIBRATING: ("CALIBRANDO", AMBAR),
    ControlState.FAILED: ("ERROR - sin camara", ROJO),
    ControlState.SEARCHING: ("MUESTRA LA MANO Y SENALA CON EL INDICE", BLANCO),
    ControlState.TRACKING: ("CONTROLANDO", VERDE),
    ControlState.YIELDED_TO_MOUSE: ("CEDIDO AL RATON", AMBAR),
}
# La letra de OpenCV no tiene acentos.
SIN_ACENTOS = str.maketrans("áéíóúñÁÉÍÓÚÑ", "aeiounAEIOUN")


class Banco:
    """La aplicación más lo que hace falta para verla y medirla."""

    def __init__(
        self,
        camara: FrameSource,
        modelo: HandTracker,
        puntero: PointerDevice,
        pantalla: ScreenSize,
        tecla_lista: bool,
        clics: bool = True,
    ) -> None:
        self.pantalla = pantalla
        self.controlador = PointerController(
            PointSmoother(pantalla),
            ControlStateMachine(hotkey_ready=tecla_lista),
            gestures=GestureInterpreter() if clics else None,
        )
        self.bucle = ControlLoop(camara, modelo, puntero, self.controlador, observer=self.anotar)
        self.registro: deque[tuple] = deque(maxlen=9000)  # unos 5 minutos, solo números
        self.medida: list[tuple[float, float, int, int]] | None = None
        self.clics = {nombre: 0 for nombre in NOMBRES.values()}
        self.ultimo_clic = ("", -math.inf)
        self._destino = (0, 0)
        self.zona = Zona()

    @property
    def zona(self) -> Zona:
        return self._zona

    @zona.setter
    def zona(self, z: Zona) -> None:
        self._zona = z
        self.bucle.set_zone(ActiveZone(ImagePoint(*z.centro), z.ancho, z.alto), z.espejo)

    def anotar(self, mano: HandObservation | None, orden: PointerCommand, t: float) -> None:
        """Para saber después por qué un clic no salió. Lo llama el hilo del modelo."""
        if isinstance(orden, MoveTo):
            self._destino = (orden.target.x, orden.target.y)
        for a in orden.buttons:
            if a.pressed:
                self.clics[NOMBRES[a.button]] += 1
                self.ultimo_clic = (NOMBRES[a.button], time.perf_counter())
        dedos = ("",) * 5
        estado = self.controlador.state
        if mano is not None:
            razones = (
                mano.ratio(THUMB_TIP, MIDDLE_PIP, WRIST, MIDDLE_MCP),
                mano.ratio(PINKY_TIP, WRIST, PINKY_MCP, WRIST),
            )
            angulos = (mano.straightness(d) for d in (INDEX, MIDDLE, RING))
            dedos = (*(round(r, 3) for r in razones), *(round(a) for a in angulos))
            crudo = self.controlador.mapper.map(mano.index_tip())
            if self.medida is not None and crudo and estado is ControlState.TRACKING:
                self.medida.append((*a_pixeles((crudo.x, crudo.y), (self.pantalla.width, self.pantalla.height)), *self._destino))
        botones = " ".join(
            f"{'doble' if a.double else 'pulsa' if a.pressed else 'suelta'}-{NOMBRES[a.button]}"
            for a in orden.buttons
        )
        lado = mano.handedness.value if mano else ""
        self.registro.append((round(t, 3), *dedos, estado.name, *self._destino, botones, lado))


def _texto(vista: np.ndarray, texto: str, sitio: tuple[int, int], tam: float, color: tuple[int, int, int]) -> None:
    cv2.putText(vista, texto.translate(SIN_ACENTOS), sitio, cv2.FONT_HERSHEY_SIMPLEX, tam, color, 1, cv2.LINE_AA)


def texto_clics(b: Banco, v: UiSnapshot) -> str:
    nombre, cuando = b.ultimo_clic
    texto = "clics si" if v.clicks_enabled else "clics NO"
    if time.perf_counter() - cuando < 0.8:
        texto = f"CLIC {nombre.upper()}"
    elif v.clicks_blocked:
        texto = "BAJA EL DEDO"
    return texto


def dibujar(b: Banco, v: UiSnapshot, aviso: str) -> np.ndarray:
    zona = b.zona
    vista = np.full((VISTA[1], VISTA[0], 3), 60, np.uint8)
    if v.frame is not None:
        vista = cv2.resize(v.frame.image, VISTA, interpolation=cv2.INTER_AREA)
        vista = cv2.flip(vista, 1) if zona.espejo else vista

    def pixel(x: float, y: float) -> tuple[int, int]:
        vx, vy = zona.a_vista((x, y))
        return int(vx * VISTA[0]), int(vy * VISTA[1])

    esquina = pixel(zona.centro[0] - zona.ancho / 2, zona.centro[1] - zona.alto / 2)
    opuesta = pixel(zona.centro[0] + zona.ancho / 2, zona.centro[1] + zona.alto / 2)
    cv2.rectangle(vista, esquina, opuesta, (255, 194, 76), 1)
    for i, punto in enumerate(v.hand.landmarks if v.hand is not None else ()):
        cv2.circle(vista, pixel(punto.x, punto.y), 7 if i == 8 else 2, (255, 194, 76), -1 if i != 8 else 2)
    cv2.rectangle(vista, (0, 0), (VISTA[0], 28), (26, 23, 20), -1)
    estado, color = ESTADOS[v.state]
    _texto(vista, estado, (8, 20), 0.55, color)
    _texto(vista, texto_clics(b, v), (470, 20), 0.5, VERDE)
    lado = f" | mano {v.hand.handedness.value}" if v.hand is not None else ""
    ayuda = f"{v.fps:.0f} fps{lado} | zona {zona.ancho:.0%} | arrastra/flechas  +/- tamano  C clics  T temblor  E espejo  Esc"
    lineas = textwrap.wrap(v.notice or aviso or ayuda, 92 if v.notice else 200)
    alto = 8 + 16 * len(lineas)
    cv2.rectangle(vista, (0, VISTA[1] - alto), VISTA, (26, 23, 20), -1)
    for i, linea in enumerate(lineas):
        sitio = (8, VISTA[1] - alto + 17 + 16 * i)
        _texto(vista, linea, sitio, 0.4, AMBAR if v.notice else BLANCO)
    return vista


def informe_temblor(medida: list[tuple[float, float, int, int]]) -> str:
    texto = "Temblor: pocas muestras, repite sin dejar de señalar"
    if len(medida) >= 60:
        crudo = resumir(temblor([(m[0], m[1]) for m in medida]))
        filtrado = resumir(temblor([(m[2], m[3]) for m in medida]))
        guardar_csv("temblor.csv", ("crudo_x", "crudo_y", "x", "y"), medida)
        texto = f"Temblor P95: {filtrado.p95:.0f} px (sin filtro {crudo.p95:.0f} px)"
        print(texto, f"| n={filtrado.n}")
    return texto


def conectar_raton(b: Banco) -> None:
    """Arrastrar el rectángulo en la vista previa lo cambia de sitio. @spec REQ-08"""
    arrastre = Arrastre()

    def al_usar(evento: int, x: int, y: int, _marcas: int, _dato: object) -> None:
        vista = (x / VISTA[0], y / VISTA[1])
        if evento == cv2.EVENT_LBUTTONDOWN:
            arrastre.pulsar(b.zona, vista)
        elif evento == cv2.EVENT_MOUSEMOVE:
            nueva = arrastre.mover(b.zona, vista)
            if nueva != b.zona:
                b.zona = nueva
        elif evento == cv2.EVENT_LBUTTONUP:
            arrastre.soltar()

    cv2.setMouseCallback(VENTANA, al_usar)


def cambiar_con_tecla(b: Banco, tecla: int) -> None:
    zona = b.zona
    if tecla == ord("c"):
        b.bucle.set_clicks(not b.bucle.snapshot().clicks_enabled)
    elif tecla == ord("e"):
        b.zona = dataclasses.replace(zona, espejo=not zona.espejo)
    elif tecla in FLECHAS:
        vx, vy = zona.a_vista(zona.centro)
        dx, dy = FLECHAS[tecla]
        b.zona = zona.ajustada(centro=zona.a_vista((vx + dx, vy + dy)))
    elif tecla in (ord("+"), ord("-")):
        b.zona = zona.ajustada(lado=zona.ancho + (0.05 if tecla == ord("+") else -0.05))


def ventana(b: Banco) -> None:
    """Solo pinta. Si se atasca, el puntero y F8 siguen funcionando. @spec REQ-06"""
    cv2.namedWindow(VENTANA, cv2.WINDOW_AUTOSIZE)
    cv2.setWindowProperty(VENTANA, cv2.WND_PROP_TOPMOST, 1)
    conectar_raton(b)
    aviso, fin_medida, tecla, cerrada = "", 0.0, -1, False
    while tecla != 27 and not cerrada:
        if b.medida is not None and time.perf_counter() > fin_medida:
            medida, b.medida = b.medida, None
            aviso = informe_temblor(medida)
        cv2.imshow(VENTANA, dibujar(b, b.bucle.snapshot(), aviso))
        tecla = cv2.waitKeyEx(30)
        cerrada = cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1
        if tecla == ord("t"):
            b.medida, fin_medida = [], time.perf_counter() + 5
            aviso = "Midiendo 5 s: señala y deja el dedo quieto"
        cambiar_con_tecla(b, tecla)
    cv2.destroyAllWindows()


def informe(b: Banco) -> None:
    if b.bucle.own_ms:
        propia = list(b.bucle.own_ms)
        print("Latencia propia:", resumir(propia), "ms (límite P95 33)")
        guardar_csv("puntero.csv", ("ms",), [(round(v, 2),) for v in propia])
        guardar_csv("clics.csv", REGISTRO, list(b.registro))
        print("Clics:", b.clics)


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--indice", type=int, default=0)
    analizador.add_argument("--backend", choices=BACKENDS, default="dshow")
    analizador.add_argument("--sin-clics", action="store_true", help="solo mover")
    args = analizador.parse_args()

    nombres = camera_names()
    if not 0 <= args.indice < len(nombres):
        print(f"No hay cámara {args.indice}. Conectadas: {', '.join(nombres) or 'ninguna'}", file=sys.stderr)
        return 1
    use_real_pixels()
    puntero = WindowsPointer()
    pantalla = puntero.screen_size()
    if isinstance(pantalla, Err):
        print(pantalla.message, file=sys.stderr)
        return 1
    camara = OpenCvCamera(backend=BACKENDS[args.backend])
    camara.choose(nombres[args.indice])
    banco: list[Banco] = []  # la tecla se registra antes de que haya nada que pausar
    tecla = GlobalHotkey(lambda: banco[0].bucle.toggle() if banco else None)
    registrada = tecla.start()
    banco.append(
        Banco(camara, MediaPipeHandTracker(MODELO), puntero, pantalla.value, not isinstance(registrada, Err), not args.sin_clics)
    )
    b = banco[0]
    arranque = registrada if isinstance(registrada, Err) else b.bucle.start()
    if isinstance(arranque, Err):
        print(arranque.message, file=sys.stderr)
        tecla.stop()
        return 1
    try:
        print("Listo. Pulsa F8 para activar o pausar.")
        ventana(b)
    finally:
        b.bucle.stop()
        tecla.stop()
    informe(b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
