# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Descarga el modelo oficial de manos y comprueba su huella. @spec RNF-14"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
DESTINO = Path(__file__).parent / "hand_landmarker.task"


def huella(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def main() -> int:
    ya_valido = DESTINO.exists() and huella(DESTINO.read_bytes()) == SHA256
    codigo = 0
    if ya_valido:
        print("El modelo ya está y es correcto.")
    else:
        with urllib.request.urlopen(URL, timeout=60) as respuesta:
            datos = respuesta.read()
        if huella(datos) == SHA256:
            DESTINO.write_bytes(datos)
            print(f"Modelo guardado en {DESTINO}")
        else:
            print("La huella no coincide: no se guarda.", file=sys.stderr)
            codigo = 1
    return codigo


if __name__ == "__main__":
    sys.exit(main())
