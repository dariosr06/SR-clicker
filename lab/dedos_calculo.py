# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Análisis de F0.7: ¿se distinguen pulgar y meñique mientras se señala? Solo números.

El umbral de cada dedo se elige con la mitad de los intentos y se juzga con la otra mitad, y al
revés: así ningún intento se evalúa con un umbral ajustado a él. @spec REQ-12, REQ-15
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from puntero_calculo import PUNTA_INDICE, Pose, Punto, Punto3, Zona, a_pixeles, angulo

REPOSO, PULGAR, MENIQUE, MOVER = "reposo", "pulgar", "menique", "mover"
# Tras cada orden se descarta este tiempo: reaccionar, mover el dedo y el retardo de la cámara.
DESCARTE_S = 0.9
CONFIRMAR = 3  # fotogramas seguidos para dar por bueno un gesto, unos 100 ms


@dataclass(frozen=True, slots=True)
class Muestra:
    """Los 21 puntos de una mano en un instante. `t` cuenta desde el inicio de la fase."""

    fase: int
    clase: str
    intento: int
    t: float
    imagen: Sequence[Punto]
    mundo: Sequence[Punto3]


Rasgo = Callable[[Muestra], float]


def _razon_mundo(a: int, b: int, c: int, d: int) -> Rasgo:
    return lambda m: math.dist(m.mundo[a], m.mundo[b]) / math.dist(m.mundo[c], m.mundo[d])


def _razon_imagen(a: int, b: int, c: int, d: int) -> Rasgo:
    def distancia(m: Muestra, i: int, j: int) -> float:
        p, q = m.imagen[i], m.imagen[j]
        return math.hypot((p[0] - q[0]) * 16 / 9, p[1] - q[1])

    return lambda m: distancia(m, a, b) / distancia(m, c, d)


def _angulo(a: int, b: int, c: int) -> Rasgo:
    return lambda m: angulo(m.mundo[a], m.mundo[b], m.mundo[c])


# Medidas candidatas. Las distancias se dividen por el tamaño de la mano.
RASGOS: dict[str, dict[str, Rasgo]] = {
    PULGAR: {
        "doblez 3D": _angulo(2, 3, 4),
        "apertura 3D": _angulo(4, 2, 5),
        "punta-corazon 3D": _razon_mundo(4, 10, 0, 9),
        "punta-corazon imagen": _razon_imagen(4, 10, 0, 9),
        "punta-indice 3D": _razon_mundo(4, 5, 0, 9),
    },
    MENIQUE: {
        "doblez 3D": _angulo(17, 18, 20),
        "alcance 3D": _razon_mundo(20, 0, 17, 0),
        "alcance imagen": _razon_imagen(20, 0, 17, 0),
    },
}


@dataclass(frozen=True, slots=True)
class Regla:
    """Gesto si el rasgo pasa del umbral, hacia arriba (signo 1) o hacia abajo (-1)."""

    rasgo: str
    umbral: float
    signo: int
    acierto: float


def ajustar(nombre: str, si: Sequence[float], no: Sequence[float]) -> Regla:
    """Umbral con mejor acierto medio; si empatan varios, el del centro."""
    signo = 1 if statistics.median(si) >= statistics.median(no) else -1
    a, b = np.array(si) * signo, np.array(no) * signo
    valores = np.unique(np.concatenate([a, b]))
    cortes = (valores[1:] + valores[:-1]) / 2 if len(valores) > 1 else valores
    aciertos = np.array([((a > c).mean() + (b <= c).mean()) / 2 for c in cortes])
    mejores = cortes[aciertos >= aciertos.max() - 1e-9]
    centro = (mejores[0] + mejores[-1]) / 2 if len(mejores) < 3 else mejores[len(mejores) // 2]
    return Regla(nombre, float(centro) * signo, signo, float(aciertos.max()))


def _holgura(si: Sequence[float], no: Sequence[float]) -> float:
    """Separación entre los dos grupos en proporción a lo que varían. Desempata rasgos."""
    dispersion = float(np.std(si) + np.std(no))
    return abs(statistics.median(si) - statistics.median(no)) / max(dispersion, 1e-9)


def elegir(dedo: str, muestras: Sequence[Muestra]) -> Regla:
    """El rasgo que mejor separa ese dedo de todo lo demás."""
    candidatas = []
    for nombre, rasgo in RASGOS[dedo].items():
        si = [rasgo(m) for m in muestras if m.clase == dedo]
        no = [rasgo(m) for m in muestras if m.clase != dedo]
        regla = ajustar(nombre, si, no)
        candidatas.append((round(regla.acierto, 3), _holgura(si, no), regla))
    return max(candidatas, key=lambda c: c[:2])[2]


def disparos(regla: Regla, dedo: str, muestras: Sequence[Muestra]) -> int:
    """Veces que el gesto se da por bueno, con confirmación de varios fotogramas."""
    rasgo = RASGOS[dedo][regla.rasgo]
    seguidos = total = 0
    for m in muestras:
        seguidos = seguidos + 1 if (rasgo(m) - regla.umbral) * regla.signo > 0 else 0
        total += seguidos == CONFIRMAR
    return total


@dataclass(frozen=True, slots=True)
class Dedo:
    """Resultado de un dedo."""

    reglas: tuple[Regla, Regla]
    intentos: int
    detectados: int
    falsos_quieto: int
    fases_quieto: int
    falsos_moviendo: int


def _por_fase(muestras: Sequence[Muestra]) -> list[list[Muestra]]:
    fases: dict[int, list[Muestra]] = {}
    for m in muestras:
        fases.setdefault(m.fase, []).append(m)
    return list(fases.values())


def evaluar_dedo(dedo: str, muestras: Sequence[Muestra]) -> Dedo:
    """Ajusta con una mitad de los intentos y prueba con la otra, en los dos sentidos."""
    mitades = [[m for m in muestras if m.intento % 2 == k] for k in (0, 1)]
    reglas, detectados, intentos, quieto, fases_quieto, moviendo = [], 0, 0, 0, 0, 0
    for k in (0, 1):
        regla = elegir(dedo, mitades[k])
        reglas.append(regla)
        for fase in _por_fase(mitades[1 - k]):
            n = disparos(regla, dedo, fase)
            if fase[0].clase == dedo:
                intentos, detectados = intentos + 1, detectados + (n > 0)
            elif fase[0].clase == MOVER:
                moviendo += n
            else:
                fases_quieto, quieto = fases_quieto + 1, quieto + (n > 0)
    return Dedo((reglas[0], reglas[1]), intentos, detectados, quieto, fases_quieto, moviendo)


def recortar(muestras: Sequence[Muestra]) -> list[Muestra]:
    """Quita el arranque de cada fase, cuando el dedo aún se está moviendo."""
    return [m for m in muestras if m.t >= DESCARTE_S or m.clase == MOVER]


def pose_mantenida(muestras: Sequence[Muestra]) -> dict[str, float]:
    """Parte de los fotogramas de cada clase en que seguiría habiendo control. @spec REQ-12"""
    pose, cuenta = Pose(), {}
    for m in muestras:
        si, total = cuenta.get(m.clase, (0, 0))
        cuenta[m.clase] = (si + pose.actualizar(m.mundo), total + 1)
    return {clase: si / total for clase, (si, total) in cuenta.items()}


def angulo_anular(muestras: Sequence[Muestra]) -> dict[str, float]:
    """Ángulo del anular en cada clase: si sube con el meñique, lo está arrastrando."""
    clases = dict.fromkeys(m.clase for m in muestras)
    return {
        c: statistics.median(_angulo(13, 14, 16)(m) for m in muestras if m.clase == c)
        for c in clases
    }


def desvios(muestras: Sequence[Muestra], dedo: str) -> list[float]:
    """Píxeles que se va el puntero entre justo antes de la orden y con el dedo arriba."""
    fases = {f[0].fase: f for f in _por_fase(muestras)}

    def centro(ms: Sequence[Muestra]) -> tuple[int, int]:
        x = statistics.median(m.imagen[PUNTA_INDICE][0] for m in ms)
        y = statistics.median(m.imagen[PUNTA_INDICE][1] for m in ms)
        return a_pixeles(Zona(ancho=0.5, alto=0.5).a_pantalla((x, y)), (1920, 1080))

    salida = []
    for i, fase in fases.items():
        arriba = [m for m in fase if m.t >= DESCARTE_S]
        if fase[0].clase == dedo and arriba and i - 1 in fases:
            fin = fases[i - 1][-1].t
            antes = [m for m in fases[i - 1] if m.t >= fin - 0.3]
            salida.append(math.dist(centro(antes), centro(arriba)))
    return salida
