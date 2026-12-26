# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Piezas compartidas por las mediciones de F0.

Se importa antes que numpy: OpenBLAS reserva unos 30 MB por núcleo al cargarse y aquí no
hacemos álgebra pesada. Con un hilo se ahorran unos 350 MB reservados. @spec RNF-06
"""

from __future__ import annotations

import csv
import math
import os
import statistics
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "models" / "hand_landmarker.task"
RESULTADOS = RAIZ / "data" / "resultados"


@dataclass(frozen=True, slots=True)
class Resumen:
    """Mediana, P95 y máximo de una serie, en las unidades de la serie."""

    n: int
    mediana: float
    p95: float
    maximo: float

    def __str__(self) -> str:
        return (
            f"mediana {self.mediana:6.1f} | P95 {self.p95:6.1f} | "
            f"máx {self.maximo:6.1f} | n={self.n}"
        )


def resumir(valores: Sequence[float]) -> Resumen:
    """P95 por rango más cercano: siempre es un valor medido de verdad."""
    if not valores:
        raise ValueError("No hay valores que resumir")
    orden = sorted(valores)
    indice = math.ceil(0.95 * len(orden)) - 1
    return Resumen(len(orden), statistics.median(orden), orden[indice], orden[-1])


def guardar_csv(nombre: str, cabecera: Sequence[str], filas: Iterable[Sequence[object]]) -> Path:
    """Guarda en data/resultados, que git ignora. @spec REQ-11"""
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    ruta = RESULTADOS / nombre
    with ruta.open("w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(cabecera)
        escritor.writerows(filas)
    return ruta
