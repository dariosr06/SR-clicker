# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Nombres de las cámaras, sin encenderlas. OpenCV solo entiende de números. @spec REQ-22"""

from __future__ import annotations

import ctypes
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from typing import Any, TypeAlias

Pointer: TypeAlias = ctypes.c_void_p
_DEVICE_ENUM = "{62BE5D10-60EB-11D0-BD3B-00A0C911CE86}"
_I_CREATE_DEV_ENUM = "{29840822-5B84-11D0-BD3B-00A0C911CE86}"
_VIDEO_INPUT = "{860BB310-5D01-11D0-BD3B-00A0C911CE86}"
_I_PROPERTY_BAG = "{55272A00-42CB-11CE-8135-00AA004BB851}"
_IN_PROCESS, _TEXT = 1, 8  # CLSCTX_INPROC_SERVER y VT_BSTR
# Posición de cada función en la tabla de su interfaz COM.
_RELEASE, _CREATE_ENUM, _NEXT, _BIND, _READ = 2, 3, 3, 9, 3

_ole32, _oleaut32 = ctypes.WinDLL("ole32"), ctypes.WinDLL("oleaut32")


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Variant(ctypes.Structure):
    _fields_ = [("kind", wintypes.WORD), ("_r", wintypes.WORD * 3), ("text", ctypes.c_void_p), ("_p", ctypes.c_void_p)]


def camera_names() -> tuple[str, ...]:
    """En el orden que usa OpenCV con DirectShow. Vacío si no hay ninguna o Windows no contesta."""
    started = _ole32.CoInitializeEx(None, 0)
    names = tuple(_read_names())
    if started >= 0:  # negativo: este hilo ya usaba COM de otra manera, y no hay que cerrarlo
        _ole32.CoUninitialize()
    return tell_apart(names)


def tell_apart(names: Iterable[str]) -> tuple[str, ...]:
    """Dos cámaras iguales se llaman igual: la segunda lleva un número."""
    seen: Counter[str] = Counter()
    result = []
    for name in names:
        seen[name] += 1
        result.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    return tuple(result)


def _read_names() -> Iterator[str]:
    made = Pointer()
    _ole32.CoCreateInstance(_guid(_DEVICE_ENUM), None, _IN_PROCESS, _guid(_I_CREATE_DEV_ENUM), ctypes.byref(made))
    with _released(made):
        cameras = Pointer()
        if made:  # sin cámaras contesta bien, pero sin lista
            _call(made, _CREATE_ENUM, _guid(_VIDEO_INPUT), ctypes.byref(cameras), wintypes.DWORD(0))
        with _released(cameras):
            more = bool(cameras)
            while more:
                camera = Pointer()
                more = _call(cameras, _NEXT, wintypes.ULONG(1), ctypes.byref(camera), None) == 0
                with _released(camera):
                    if more:
                        yield _name(camera)


def _name(camera: Pointer) -> str:
    bag, value, name = Pointer(), _Variant(), ""
    _call(camera, _BIND, None, None, _guid(_I_PROPERTY_BAG), ctypes.byref(bag))
    with _released(bag):
        if bag:
            _call(bag, _READ, ctypes.c_wchar_p("FriendlyName"), ctypes.byref(value), None)
        if value.kind == _TEXT and value.text:
            name = ctypes.wstring_at(value.text)
        _oleaut32.VariantClear(ctypes.byref(value))
    return name or "Cámara sin nombre"  # hay que contarla: si no, las siguientes cambiarían de número


def _guid(text: str) -> Any:
    guid = _Guid()
    _ole32.CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(guid))
    return ctypes.byref(guid)


def _call(interface: Pointer, position: int, *args: Any) -> int:
    table = ctypes.cast(interface, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    kinds = [ctypes.c_void_p if a is None or type(a).__name__ == "CArgObject" else type(a) for a in args]
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[position])(interface, *args)


@contextmanager
def _released(interface: Pointer) -> Iterator[None]:
    try:
        yield
    finally:
        if interface:
            _call(interface, _RELEASE)
