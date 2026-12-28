# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Qué cambia cuando la aplicación viene de un paquete: dónde están sus ficheros y una sola copia abierta."""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32")
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
for _function in (_kernel32.SetEvent, _kernel32.CloseHandle):
    _function.argtypes = (wintypes.HANDLE,)
_kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
_ALREADY_EXISTS, _ANYONE = 183, 0xFFFFFFFF
_LONGEST = 256
_RETRY_S = 0.05


def resource(*parts: str) -> Path:
    """Un fichero de la aplicación: junto al programa si está empaquetada, o en el proyecto."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[3]))
    return root.joinpath(*parts)


def package_family() -> str:
    """El nombre con que Windows conoce el paquete instalado; vacío si no viene de uno."""
    name, size = ctypes.create_unicode_buffer(_LONGEST), wintypes.UINT(_LONGEST)
    failed = _kernel32.GetCurrentPackageFamilyName(ctypes.byref(size), name)
    return "" if failed else name.value


class SingleInstance:
    """Oculta junto al reloj es fácil olvidar que está abierta: la segunda copia no arranca, y la
    primera enseña su ventana y contesta. Si no contesta es que se está cerrando, que tarda por la
    cámara: se espera a que acabe para arrancar. @spec REQ-24

    Si no se puede preguntar, porque la otra va como administrador, se abre: dirá que F8 está ocupada.
    """

    def __init__(self, name: str = "SR Clicker", answer_s: float = 1.5, wait_s: float = 8.0) -> None:
        self._name, self._answer_s, self._wait_s = rf"Local\{name}", answer_s, wait_s
        self._call = self._answer = None

    def claim(self) -> bool:
        """¿Puede arrancar esta copia?"""
        first, answered = self._create(), False
        if not first:
            _user32.AllowSetForegroundWindow(_ANYONE)  # para que la otra pueda ponerse delante
            _kernel32.SetEvent(self._call)
            answered = _kernel32.WaitForSingleObject(self._answer, int(self._answer_s * 1000)) == 0
        deadline = time.monotonic() + self._wait_s
        while not first and not answered and time.monotonic() < deadline:
            self.release()  # mientras esta copia lo tenga abierto, el nombre sigue ocupado
            time.sleep(_RETRY_S)
            first = self._create()
        if not first:
            self.release()
        return first

    def called(self) -> bool:
        """¿Han intentado abrirla otra vez desde la última pregunta? Contesta que está aquí."""
        asked = self._call is not None and _kernel32.WaitForSingleObject(self._call, 0) == 0
        if asked:
            _kernel32.SetEvent(self._answer)
        return asked

    def release(self) -> None:
        for event in (self._call, self._answer):
            if event is not None:
                _kernel32.CloseHandle(event)
        self._call = self._answer = None

    def _create(self) -> bool:
        self._call = _kernel32.CreateEventW(None, False, False, self._name)
        first = ctypes.get_last_error() != _ALREADY_EXISTS
        self._answer = _kernel32.CreateEventW(None, False, False, f"{self._name} contesta")
        return first
