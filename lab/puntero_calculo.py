# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cálculos que usan las mediciones y la ventana de prueba. Se prueban con números.

El puntero de verdad está en `src/sr_clicker`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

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


def temblor(puntos: Sequence[tuple[float, float]]) -> list[float]:
    """Distancia de cada punto al centro de todos. @spec RNF-01"""
    if not puntos:
        return []
    cx = sum(p[0] for p in puntos) / len(puntos)
    cy = sum(p[1] for p in puntos) / len(puntos)
    return [math.hypot(p[0] - cx, p[1] - cy) for p in puntos]
