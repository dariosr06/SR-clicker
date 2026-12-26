# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Puntero y tecla global de Windows, con ctypes y sin permisos especiales. @spec RNF-10"""

from __future__ import annotations

import ctypes
import threading
import time
from collections.abc import Callable
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

MOVER, ABSOLUTO = 0x0001, 0x8000
WM_HOTKEY, WM_QUIT = 0x0312, 0x0012
SIN_REPETIR = 0x4000
VK_F8 = 0x77
BOTONES = {"izquierdo": 0x01, "derecho": 0x02, "central": 0x04}
PULSAR = {"izquierdo": 0x0002, "derecho": 0x0008}
SOLTAR = {"izquierdo": 0x0004, "derecho": 0x0010}
# Windows puede tardar un momento en dar por soltado un botón nuestro.
MARGEN_S = 0.1


class _Raton(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("datos", wintypes.DWORD),
        ("marcas", wintypes.DWORD),
        ("hora", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _Entrada(ctypes.Structure):
    # INPUT es una unión; el ratón es su miembro más grande, así que el tamaño es correcto.
    _fields_ = [("tipo", wintypes.DWORD), ("raton", _Raton)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(_Entrada), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)


def usar_pixeles_reales() -> None:
    """PerMonitorV2: sin esto, con escalado de pantalla las coordenadas salen mal."""
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def tamano_pantalla() -> tuple[int, int]:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def posicion() -> tuple[int, int]:
    p = wintypes.POINT()
    if not user32.GetCursorPos(ctypes.byref(p)):
        raise ctypes.WinError(ctypes.get_last_error())
    return p.x, p.y


_cerrojo = threading.Lock()
_pulsados: set[str] = set()
_soltado_en: dict[str, float] = {}
_pulsado_en: dict[str, float] = {}


def boton_pulsado() -> bool:
    """Algún botón del ratón de verdad. No cuenta los que ha pulsado este programa."""
    ahora = time.perf_counter()
    ajenos = [
        codigo
        for nombre, codigo in BOTONES.items()
        if nombre not in _pulsados and ahora - _soltado_en.get(nombre, 0.0) > MARGEN_S
    ]
    return any(user32.GetAsyncKeyState(codigo) & 0x8000 for codigo in ajenos)


def _enviar(*ratones: _Raton) -> bool:
    """Todo en una llamada: nada se cuela en medio."""
    n = len(ratones)
    entradas = (_Entrada * n)(*(_Entrada(0, r) for r in ratones))
    return user32.SendInput(n, entradas, ctypes.sizeof(_Entrada)) == n


def boton(nombre: str, pulsar: bool, doble: bool = False) -> bool:
    """Pulsa o suelta. Soltar algo que no pulsamos no hace nada. @spec REQ-15

    `doble`: si para Windows ha pasado demasiado desde el toque anterior, añade un clic justo
    antes de pulsar, y así los dos últimos van seguidos.
    """
    bien = True
    ahora = time.perf_counter()
    plazo = user32.GetDoubleClickTime() / 1000 - 0.01  # si aún llega, un clic más serían tres
    tarde = ahora - _pulsado_en.get(nombre, 0.0) > plazo
    with _cerrojo:
        toca = pulsar != (nombre in _pulsados)
        if toca and pulsar:
            _pulsados.add(nombre)
            _pulsado_en[nombre] = ahora
        elif toca:
            _soltado_en[nombre] = time.perf_counter()
            _pulsados.discard(nombre)
        if toca:
            marca = PULSAR[nombre] if pulsar else SOLTAR[nombre]
            marcas = (marca, SOLTAR[nombre], marca) if pulsar and doble and tarde else (marca,)
            bien = _enviar(*(_Raton(0, 0, 0, m, 0, 0) for m in marcas))
    return bien


def soltar_todo() -> None:
    """Desde cualquier hilo y en cualquier momento: ningún botón se queda pulsado."""
    for nombre in tuple(_pulsados):
        boton(nombre, False)


def normalizar(pixel: int, total: int) -> int:
    """De píxel a la escala 0-65535 de SendInput, apuntando al centro del píxel."""
    return min(65535, ((2 * pixel + 1) * 65536) // (2 * total))


def mover(x: int, y: int) -> bool:
    """Mueve el puntero en la pantalla principal. @spec REQ-03"""
    ancho, alto = tamano_pantalla()
    return _enviar(_Raton(normalizar(x, ancho), normalizar(y, alto), 0, MOVER | ABSOLUTO, 0, 0))


class TeclaGlobal(threading.Thread):
    """F8 desde cualquier programa, en su propio hilo. @spec REQ-06

    RegisterHotKey solo avisa de esta tecla: no ve lo demás que se escribe.
    """

    def __init__(self, al_pulsar: Callable[[], None], tecla: int = VK_F8) -> None:
        super().__init__(daemon=True)
        self._al_pulsar = al_pulsar
        self._tecla = tecla
        self._listo = threading.Event()
        self._id = 0
        self.registrada = False

    def run(self) -> None:
        self._id = kernel32.GetCurrentThreadId()
        self.registrada = bool(user32.RegisterHotKey(None, 1, SIN_REPETIR, self._tecla))
        self._listo.set()
        mensaje = wintypes.MSG()
        while self.registrada and user32.GetMessageW(ctypes.byref(mensaje), None, 0, 0) > 0:
            if mensaje.message == WM_HOTKEY:
                self._al_pulsar()
        if self.registrada:
            user32.UnregisterHotKey(None, 1)

    def iniciar(self) -> bool:
        self.start()
        self._listo.wait(2)
        return self.registrada

    def parar(self) -> None:
        user32.PostThreadMessageW(self._id, WM_QUIT, 0, 0)
        self.join(timeout=2)
