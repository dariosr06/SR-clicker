# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cálculo del puntero de prueba (F0.5). Sin cámara, modelo ni Windows: se prueba con números.

Es el ensayo de lo que en F1 será el dominio.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from enum import Enum

from OneEuroFilter import OneEuroFilter

Punto = tuple[float, float]
Punto3 = tuple[float, float, float]

# Nudillo, articulación media y punta de cada dedo, según la numeración de MediaPipe.
INDICE, CORAZON, ANULAR = (5, 6, 8), (9, 10, 12), (13, 14, 16)
PUNTA_INDICE = 8


def angulo(a: Punto3, vertice: Punto3, b: Punto3) -> float:
    """Ángulo en grados: 180 es un dedo recto."""
    u = [p - q for p, q in zip(a, vertice)]
    v = [p - q for p, q in zip(b, vertice)]
    norma = math.hypot(*u) * math.hypot(*v)
    coseno = sum(p * q for p, q in zip(u, v)) / norma if norma else 1.0
    return math.degrees(math.acos(max(-1.0, min(1.0, coseno))))


@dataclass(slots=True)
class Pose:
    """Índice extendido, corazón y anular recogidos. No mira pulgar ni meñique. @spec REQ-12

    Usa las coordenadas en 3D: al señalar a la pantalla el dedo apunta a la cámara y en la
    imagen parece corto. Tiene margen entre entrar y salir para no parpadear en el límite.
    """

    entrar: tuple[float, float] = (145.0, 115.0)
    salir: tuple[float, float] = (125.0, 135.0)
    activa: bool = False

    def angulos(self, mundo: Sequence[Punto3]) -> tuple[float, float, float]:
        i, c, a = (angulo(*(mundo[k] for k in dedo)) for dedo in (INDICE, CORAZON, ANULAR))
        return i, c, a

    def actualizar(self, mundo: Sequence[Punto3]) -> bool:
        indice, corazon, anular = self.angulos(mundo)
        minimo, maximo = self.salir if self.activa else self.entrar
        self.activa = indice >= minimo and corazon <= maximo and anular <= maximo
        return self.activa


@dataclass(frozen=True, slots=True)
class Zona:
    """Parte de la imagen que equivale a la pantalla completa. @spec REQ-08"""

    ancho: float = 0.5
    alto: float = 0.5
    centro: Punto = (0.5, 0.5)
    espejo: bool = True

    def a_pantalla(self, p: Punto) -> Punto:
        """De la imagen a la pantalla, de 0 a 1 y sin salirse. @spec REQ-03"""
        x = (p[0] - self.centro[0]) / self.ancho + 0.5
        y = (p[1] - self.centro[1]) / self.alto + 0.5
        x = 1 - x if self.espejo else x
        return min(1.0, max(0.0, x)), min(1.0, max(0.0, y))

    def ajustada(self, centro: Punto | None = None, lado: float | None = None) -> Zona:
        """Otra posición o tamaño, siempre entera dentro de la imagen."""
        ancho = alto = min(0.9, max(0.2, lado)) if lado is not None else None
        ancho, alto = ancho or self.ancho, alto or self.alto
        cx, cy = centro or self.centro
        cx = min(1 - ancho / 2, max(ancho / 2, cx))
        cy = min(1 - alto / 2, max(alto / 2, cy))
        return replace(self, ancho=ancho, alto=alto, centro=(cx, cy))

    def a_vista(self, p: Punto) -> Punto:
        """De la imagen a la vista previa y al revés: solo cambia el espejo."""
        return (1 - p[0] if self.espejo else p[0]), p[1]

    def contiene(self, p: Punto) -> bool:
        dentro_x = abs(p[0] - self.centro[0]) <= self.ancho / 2
        return dentro_x and abs(p[1] - self.centro[1]) <= self.alto / 2


@dataclass(slots=True)
class Arrastre:
    """Mueve la zona con el ratón sobre la vista previa. @spec REQ-08"""

    _agarre: Punto | None = None

    def pulsar(self, zona: Zona, vista: Punto) -> None:
        p = zona.a_vista(vista)
        if zona.contiene(p):
            self._agarre = (p[0] - zona.centro[0], p[1] - zona.centro[1])

    def mover(self, zona: Zona, vista: Punto) -> Zona:
        p = zona.a_vista(vista)
        nueva = zona
        if self._agarre is not None:
            nueva = zona.ajustada(centro=(p[0] - self._agarre[0], p[1] - self._agarre[1]))
        return nueva

    def soltar(self) -> None:
        self._agarre = None


def a_pixeles(p: Punto, pantalla: tuple[int, int]) -> tuple[int, int]:
    return round(p[0] * (pantalla[0] - 1)), round(p[1] * (pantalla[1] - 1))


@dataclass(slots=True)
class Suavizador:
    """One Euro en cada eje, en coordenadas de pantalla de 0 a 1. @spec REQ-04

    Elegidos simulando 300 ajustes sobre 5 s de la mano de Dario (docs/MEDICIONES.md, F0.6).
    Hay que repetirlo con otra cámara.
    """

    corte_minimo: float = 1.0
    beta: float = 15.0
    _filtros: tuple[OneEuroFilter, OneEuroFilter] | None = None

    def reiniciar(self) -> None:
        self._filtros = None

    def filtrar(self, p: Punto, t: float) -> Punto:
        if self._filtros is None:
            self._filtros = (
                OneEuroFilter(30, self.corte_minimo, self.beta),
                OneEuroFilter(30, self.corte_minimo, self.beta),
            )
        fx, fy = self._filtros
        return fx(p[0], t), fy(p[1], t)


@dataclass(slots=True)
class Holgura:
    """El puntero va atado al dedo con una cuerda corta. @spec REQ-04

    Mientras el dedo no se aleje más que la cuerda, el puntero no se mueve; después lo sigue
    sin saltos. Quita el temblor pequeño que el filtro deja pasar.
    """

    radio: float = 8.0
    _actual: Punto | None = None

    def reiniciar(self) -> None:
        self._actual = None

    def seguir(self, p: Punto, pantalla: tuple[int, int]) -> tuple[int, int]:
        """De pantalla (0 a 1) a píxel. Estira el recorrido para llegar a los bordes."""
        margen = self.radio + 1
        meta = tuple(v * (t - 1 + 2 * margen) - margen for v, t in zip(p, pantalla))
        anterior = self._actual or meta
        dx, dy = meta[0] - anterior[0], meta[1] - anterior[1]
        distancia = math.hypot(dx, dy)
        avance = 1 - self.radio / distancia if distancia > self.radio else 0.0
        self._actual = (anterior[0] + dx * avance, anterior[1] + dy * avance)
        x, y = (min(t - 1, max(0, round(v))) for v, t in zip(self._actual, pantalla))
        return x, y


@dataclass(slots=True)
class Arbitro:
    """Si el puntero no está donde lo dejamos, lo ha movido el ratón: se cede. @spec REQ-07"""

    tolerancia: int = 3
    espera_s: float = 1.0
    bloqueos: int = 0
    _pedido: tuple[int, int] | None = None
    _anterior: tuple[int, int] | None = None
    _visto: tuple[int, int] | None = None
    _cedido_hasta: float = field(default=-math.inf)

    def reiniciar(self) -> None:
        self._pedido = self._anterior = self._visto = None
        self._cedido_hasta = -math.inf

    def anotar(self, antes: tuple[int, int], pedido: tuple[int, int]) -> None:
        self._anterior, self._pedido = antes, pedido

    def _lejos(self, a: tuple[int, int] | None, b: tuple[int, int]) -> bool:
        return a is not None and max(abs(a[0] - b[0]), abs(a[1] - b[1])) > self.tolerancia

    def podemos_mover(self, real: tuple[int, int], boton: bool, ahora: float) -> bool:
        if ahora < self._cedido_hasta:
            # Ya cedido: cada movimiento o botón alarga la espera.
            if boton or self._lejos(self._visto, real):
                self._cedido_hasta = ahora + self.espera_s
        elif self._lejos(self._pedido, real) or boton:
            if not boton and not self._lejos(self._anterior, real):
                self.bloqueos += 1  # sigue donde estaba: Windows ignoró el movimiento
            else:
                self._cedido_hasta = ahora + self.espera_s
        self._visto = real
        libre = ahora >= self._cedido_hasta
        if not libre:
            self._pedido = None
        return libre


class Estado(Enum):
    PAUSADO = "EN PAUSA - F8 para activar"
    BUSCANDO = "MUESTRA LA MANO Y SENALA CON EL INDICE"
    CONTROLANDO = "CONTROLANDO"
    CEDIDO = "CEDIDO AL RATON"


@dataclass(slots=True)
class Control:
    """Decide adónde va el puntero con cada mano detectada."""

    pantalla: tuple[int, int]
    zona: Zona = field(default_factory=Zona)
    pose: Pose = field(default_factory=Pose)
    suavizador: Suavizador = field(default_factory=Suavizador)
    holgura: Holgura = field(default_factory=Holgura)
    arbitro: Arbitro = field(default_factory=Arbitro)
    gracia_s: float = 0.15
    estado: Estado = Estado.PAUSADO
    crudo: Punto | None = None
    _ultimo: float = -math.inf

    def _soltar(self) -> None:
        self.suavizador.reiniciar()
        self.holgura.reiniciar()

    def reiniciar(self) -> None:
        """Al activar o pausar: nada de lo anterior debe influir."""
        self.pose.activa = False
        self._soltar()
        self.arbitro.reiniciar()
        self._ultimo = -math.inf
        self.estado = Estado.BUSCANDO

    def actualizar(
        self,
        imagen: Sequence[Punto] | None,
        mundo: Sequence[Punto3] | None,
        real: tuple[int, int],
        boton: bool,
        t: float,
    ) -> tuple[int, int] | None:
        """Devuelve el píxel de destino, o None para no mover. @spec REQ-03, REQ-05"""
        libre = self.arbitro.podemos_mover(real, boton, t)
        senala = mundo is not None and self.pose.actualizar(mundo)
        destino = None
        if not libre:
            self.estado = Estado.CEDIDO
            self._soltar()
        elif senala and imagen is not None:
            if t - self._ultimo > self.gracia_s:
                self._soltar()
            self._ultimo = t
            self.estado = Estado.CONTROLANDO
            self.crudo = self.zona.a_pantalla(imagen[PUNTA_INDICE])
            destino = self.holgura.seguir(self.suavizador.filtrar(self.crudo, t), self.pantalla)
            self.arbitro.anotar(real, destino)
        elif t - self._ultimo > self.gracia_s:
            self.estado = Estado.BUSCANDO
        return destino


def temblor(puntos: Sequence[tuple[float, float]]) -> list[float]:
    """Distancia de cada punto al centro de todos. @spec RNF-01"""
    if not puntos:
        return []
    cx = sum(p[0] for p in puntos) / len(puntos)
    cy = sum(p[1] for p in puntos) / len(puntos)
    return [math.hypot(p[0] - cx, p[1] - cy) for p in puntos]
