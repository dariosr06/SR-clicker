# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""SR Clicker.

OpenBLAS reserva unos 30 MB por núcleo al cargar numpy y aquí no se hace álgebra pesada. Se
limita a un hilo antes de que nadie lo importe: ahorra unos 350 MB. @spec RNF-06
"""

import os

__version__ = "1.0.0"  # la Store no admite que empiece por 0

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
