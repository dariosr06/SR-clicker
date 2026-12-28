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

from ..domain.geometry import ScreenPx, ScreenSize
from ..domain.gestures import ButtonAction, MouseButton
from ..domain.result import Err, Ok, Result

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_MOVE, _ABSOLUTE, _WHEEL = 0x0001, 0x8000, 0x0800
_KEY_EXTENDED, _KEY_UP = 0x0001, 0x0002
_VK_TAB, _VK_LWIN = 0x09, 0x5B
_WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012
_NO_REPEAT = 0x4000
_QUERY_INFORMATION = 0x0400
VK_F8 = 0x77
_KEYS = {MouseButton.LEFT: 0x01, MouseButton.RIGHT: 0x02, MouseButton.MIDDLE: 0x04}
_PRESS = {MouseButton.LEFT: 0x0002, MouseButton.RIGHT: 0x0008, MouseButton.MIDDLE: 0x0020}
_RELEASE = {MouseButton.LEFT: 0x0004, MouseButton.RIGHT: 0x0010, MouseButton.MIDDLE: 0x0040}

REFUSED = (
    "Windows no deja usar el puntero ahora: la pantalla está bloqueada o hay una ventana de "
    "permisos. Vuelve a activar cuando se cierre."
)
NO_SCREEN = "Windows no dice qué tamaño tiene la pantalla."
HOTKEY_TAKEN = (
    "La tecla de pausa (F8) está ocupada y sin ella no se puede activar el control. Cierra el "
    "programa que la usa, o SR Clicker si ya estaba abierto, y vuelve a abrir este."
)


class _MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("data", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _KeyInput(ctypes.Structure):
    _fields_ = [
        ("key", wintypes.WORD),
        ("scan", wintypes.WORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _Either(ctypes.Union):
    _fields_ = [("mouse", _MouseInput), ("keyboard", _KeyInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("event", _Either)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
user32.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)


def use_real_pixels() -> None:
    """PerMonitorV2: sin esto, con escalado de pantalla las coordenadas salen mal."""
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))


def to_absolute(pixel: int, total: int) -> int:
    """De píxel a la escala 0-65535 de SendInput, apuntando al centro del píxel."""
    return min(65535, ((2 * pixel + 1) * 65536) // (2 * total))


def _foreground_out_of_reach() -> bool:
    """¿Está delante una ventana de administrador? Ahí Windows ignora lo que enviamos sin decirlo,
    y tampoco es de fiar lo que cuenta de los botones."""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    process = kernel32.OpenProcess(_QUERY_INFORMATION, False, pid)
    if process:
        kernel32.CloseHandle(process)
    return not process


def _send(*inputs: _MouseInput | _KeyInput) -> bool:
    """Todo en una llamada: nada se cuela en medio."""
    n = len(inputs)
    packed = (
        _Input(0, _Either(mouse=i)) if isinstance(i, _MouseInput) else _Input(1, _Either(keyboard=i))
        for i in inputs
    )
    return user32.SendInput(n, (_Input * n)(*packed), ctypes.sizeof(_Input)) == n


class WindowsPointer:
    """El puntero en la pantalla principal. @spec REQ-03, REQ-15"""

    # Windows puede tardar un momento en dar por soltado un botón nuestro.
    SETTLE_S = 0.1

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: set[MouseButton] = set()
        self._unsure: set[MouseButton] = set()  # soltados sin saber si Windows hizo caso
        self._pressed_at: dict[MouseButton, float] = {}
        self._released_at: dict[MouseButton, float] = {}

    def screen_size(self) -> Result[ScreenSize]:
        width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        return Ok(ScreenSize(width, height)) if min(width, height) > 1 else Err(NO_SCREEN)

    def position(self) -> Result[ScreenPx]:
        p = wintypes.POINT()
        seen = user32.GetCursorPos(ctypes.byref(p))
        return Ok(ScreenPx(p.x, p.y)) if seen else Err(REFUSED, ctypes.WinError(ctypes.get_last_error()))

    def any_button_down(self) -> bool:
        now = time.perf_counter()
        theirs = [
            key
            for button, key in _KEYS.items()
            if button not in self._held | self._unsure and now - self._released_at.get(button, 0.0) > self.SETTLE_S
        ]
        return any(user32.GetAsyncKeyState(key) & 0x8000 for key in theirs)

    def move_to(self, p: ScreenPx) -> Result[None]:
        """Que lo acepte no garantiza que lo mueva: lo comprueba `CursorArbiter`. @spec REQ-07"""
        size = self.screen_size()
        sent = isinstance(size, Ok) and _send(
            _MouseInput(
                to_absolute(p.x, size.value.width), to_absolute(p.y, size.value.height), 0, _MOVE | _ABSOLUTE
            )
        )
        return Ok(None) if sent else Err(REFUSED)

    def button(self, action: ButtonAction) -> Result[None]:
        """Pulsar dos veces o soltar algo que no pulsamos no hace nada.

        En un doble clic, si para Windows ha pasado demasiado desde el toque anterior, añade un
        clic justo antes, y así los dos últimos van seguidos.
        """
        with self._lock:
            needed = action.pressed != (action.button in self._held)
            done = not needed or (self._press(action) if action.pressed else self._release(action.button))
        return Ok(None) if done else Err(REFUSED)

    def scroll(self, units: int) -> Result[None]:
        """La recibe la ventana que esté bajo el puntero. @spec REQ-19"""
        return Ok(None) if _send(_MouseInput(data=units & 0xFFFFFFFF, flags=_WHEEL)) else Err(REFUSED)

    def task_view(self) -> Result[None]:
        """Windows+Tab. Si se queda a medias, suelta la tecla Windows. @spec REQ-20"""
        win_up = _KeyInput(key=_VK_LWIN, flags=_KEY_EXTENDED | _KEY_UP)
        sent = _send(
            _KeyInput(key=_VK_LWIN, flags=_KEY_EXTENDED),
            _KeyInput(key=_VK_TAB),
            _KeyInput(key=_VK_TAB, flags=_KEY_UP),
            win_up,
        )
        if not sent:
            _send(win_up)
        return Ok(None) if sent else Err(REFUSED)

    def release_all(self) -> None:
        with self._lock:
            for button in tuple(self._held):
                self._release(button)

    def confirm_releases(self) -> None:
        """Si se abrió una ventana de administrador antes de soltar, el botón sigue pulsado."""
        with self._lock:
            now = time.perf_counter()
            due = [b for b in self._unsure if now - self._released_at[b] > self.SETTLE_S]
            for button in due:
                if user32.GetAsyncKeyState(_KEYS[button]) & 0x8000:
                    self._release(button)
                elif not _foreground_out_of_reach():
                    self._unsure.discard(button)

    def _press(self, action: ButtonAction) -> bool:
        button, now = action.button, time.perf_counter()
        window = user32.GetDoubleClickTime() / 1000 - 0.01  # si aún llega, un clic más serían tres
        late = action.double and now - self._pressed_at.get(button, 0.0) > window
        press, release = _PRESS[button], _RELEASE[button]
        self._unsure.discard(button)
        self._held.add(button)  # antes de enviarlo: si no, parecería del usuario
        sent = _send(*(_MouseInput(flags=f) for f in ((press, release, press) if late else (press,))))
        if sent:
            self._pressed_at[button] = now
        else:
            self._held.discard(button)
        return sent

    def _release(self, button: MouseButton) -> bool:
        """Si Windows no deja, sigue apuntado como pulsado para volver a intentarlo."""
        sent = _send(_MouseInput(flags=_RELEASE[button]))
        if sent:
            self._released_at[button] = time.perf_counter()
            self._unsure.add(button)
            self._held.discard(button)
        return sent


class GlobalHotkey:
    """Una tecla desde cualquier programa, en su propio hilo. @spec REQ-06

    RegisterHotKey solo avisa de esta tecla: no ve lo demás que se escribe.
    """

    def __init__(self, on_press: Callable[[], None], key: int = VK_F8) -> None:
        self._on_press, self._key = on_press, key
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread_id = 0
        self._registered = False

    def start(self) -> Result[None]:
        self._thread.start()
        self._ready.wait(2)
        return Ok(None) if self._registered else Err(HOTKEY_TAKEN)

    def stop(self) -> None:
        user32.PostThreadMessageW(self._thread_id, _WM_QUIT, 0, 0)
        self._thread.join(timeout=2)

    def _run(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        self._registered = bool(user32.RegisterHotKey(None, 1, _NO_REPEAT, self._key))
        self._ready.set()
        message = wintypes.MSG()
        while self._registered and user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _WM_HOTKEY:
                self._on_press()
        if self._registered:
            user32.UnregisterHotKey(None, 1)
