# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Comprueba el programa empaquetado sin ventana, cámara ni ratón. @spec REQ-24

    "SR Clicker.exe" --comprobar foto-de-una-mano.jpg resultado.json
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from .. import __version__
from ..application.ports import Frame
from ..domain.control import ControlState
from ..domain.result import Err
from ..infrastructure.camera_names import camera_names
from ..infrastructure.hand_tracker import MediaPipeHandTracker
from ..infrastructure.packaged import package_family, resource
from .theme import state_icon

OPTION = "--comprobar"
IMAGES, PAUSE_S = 20, 0.1


def check(photo: Path, report: Path) -> int:
    """0 si se ha cargado el modelo y ha visto la mano de la foto."""
    hands: list[bool] = []
    tracker = MediaPipeHandTracker(resource("models", "hand_landmarker.task"))
    started = tracker.start(lambda hand, _at: hands.append(hand is not None))
    image = cv2.imdecode(np.fromfile(photo, np.uint8), cv2.IMREAD_COLOR)
    for _ in range(IMAGES):
        tracker.submit(Frame(image, time.perf_counter()))
        time.sleep(PAUSE_S)
    tracker.stop()
    application = QApplication.instance() or QApplication([])
    found = {
        "version": __version__,
        "paquete": package_family(),
        "error": started.message if isinstance(started, Err) else "",
        "respuestas": len(hands),
        "mano": any(hands),
        "camaras": list(camera_names()),
        "licencias": resource("LICENCIAS.txt").exists(),
        "icono": application is not None and not state_icon(ControlState.TRACKING).isNull(),
        "letra": "Segoe UI Variable Text" in QFontDatabase.families(),
    }
    report.write_text(json.dumps(found, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if found["mano"] else 1
