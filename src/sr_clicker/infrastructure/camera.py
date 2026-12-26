# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La cámara, con OpenCV. No guarda ninguna imagen. @spec REQ-01, RNF-08"""

from __future__ import annotations

import time
import winreg

import cv2

from ..application.ports import Frame
from ..domain.result import Err, Ok, Result

_CONSENT = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
CANNOT_OPEN = (
    "No se puede abrir la cámara. Comprueba que Iriun está abierto en el PC y en el móvil, y que "
    "ningún otro programa la está usando."
)
DENIED = (
    "Windows tiene bloqueada la cámara. Permítela en Configuración > Privacidad y seguridad > "
    "Cámara, también para las aplicaciones de escritorio."
)
NO_IMAGE = "La cámara ha dejado de dar imagen. Comprueba que sigue conectada."


def camera_denied() -> bool:
    """¿La ha prohibido el usuario en los ajustes de privacidad de Windows?"""
    values = []
    for root, path in (
        (winreg.HKEY_LOCAL_MACHINE, _CONSENT),
        (winreg.HKEY_CURRENT_USER, _CONSENT),
        (winreg.HKEY_CURRENT_USER, _CONSENT + r"\NonPackaged"),
    ):
        try:
            with winreg.OpenKey(root, path) as key:
                values.append(winreg.QueryValueEx(key, "Value")[0])
        except OSError:
            values.append("")  # no está: Windows no ha decidido nada
    return "Deny" in values


class OpenCvCamera:
    """DirectShow va mejor que Media Foundation con Iriun (docs/MEDICIONES.md)."""

    def __init__(self, index: int = 0, size: tuple[int, int] = (1280, 720), backend: int = cv2.CAP_DSHOW):
        self._index, self._size, self._backend = index, size, backend
        self._capture: cv2.VideoCapture | None = None

    def open(self) -> Result[None]:
        self.close()
        capture = cv2.VideoCapture(self._index, self._backend)
        result: Result[None] = Ok(None)
        if capture.isOpened():
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self._size[0])
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self._size[1])
            self._capture = capture
        else:
            capture.release()
            result = Err(DENIED if camera_denied() else CANNOT_OPEN)
        return result

    def next_frame(self) -> Result[Frame]:
        good, image = self._capture.read() if self._capture is not None else (False, None)
        return Ok(Frame(image, time.perf_counter())) if good else Err(NO_IMAGE)

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None
