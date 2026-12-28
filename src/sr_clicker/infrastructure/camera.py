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
from collections.abc import Callable

import cv2

from ..application.ports import Frame
from ..domain.result import Err, Ok, Result
from .camera_names import camera_names
from .packaged import package_family

_CONSENT = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
CANNOT_OPEN = (
    "No se puede abrir la cámara. Comprueba que Iriun está abierto en el PC y en el móvil, y que "
    "ningún otro programa la está usando."
)
DENIED = (
    "Windows tiene bloqueada la cámara. Permítela en Configuración > Privacidad y seguridad > "
    "Cámara, para SR Clicker o para las aplicaciones de escritorio."
)
NOT_THERE = "No encuentro la cámara «{}». Conéctala o elige otra en Ajustes."
NO_IMAGE = "La cámara ha dejado de dar imagen. Comprueba que sigue conectada."


def camera_denied() -> bool:
    """¿La ha prohibido el usuario en los ajustes de privacidad de Windows?"""
    values, own = [], package_family() or "NonPackaged"  # cada paquete tiene su interruptor
    for root, path in (
        (winreg.HKEY_LOCAL_MACHINE, _CONSENT),
        (winreg.HKEY_CURRENT_USER, _CONSENT),
        (winreg.HKEY_CURRENT_USER, rf"{_CONSENT}\{own}"),
    ):
        try:
            with winreg.OpenKey(root, path) as key:
                values.append(winreg.QueryValueEx(key, "Value")[0])
        except OSError:
            values.append("")  # no está: Windows no ha decidido nada
    return "Deny" in values


class OpenCvCamera:
    """DirectShow va mejor que Media Foundation con Iriun (docs/MEDICIONES.md)."""

    def __init__(
        self,
        size: tuple[int, int] = (1280, 720),
        backend: int = cv2.CAP_DSHOW,
        names: Callable[[], tuple[str, ...]] = camera_names,
    ) -> None:
        self._size, self._backend, self._names = size, backend, names
        self._wanted = ""
        self._capture: cv2.VideoCapture | None = None

    def choose(self, name: str) -> None:
        """@spec REQ-22"""
        self._wanted = name

    def open(self) -> Result[None]:
        """Busca el número cada vez: cambia al conectar o quitar otra cámara. @spec REQ-22"""
        self.close()
        names, wanted = self._names(), self._wanted
        missing = bool(wanted) and wanted not in names
        index = names.index(wanted) if wanted and not missing else 0
        return Err(NOT_THERE.format(wanted)) if missing else self._open(index)

    def _open(self, index: int) -> Result[None]:
        capture = cv2.VideoCapture(index, self._backend)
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
