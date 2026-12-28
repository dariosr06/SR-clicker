# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Las llamadas a Windows, sin mover el ratón ni pulsar nada de verdad."""

from __future__ import annotations

import ctypes
import threading
import time
from types import SimpleNamespace

import pytest

from sr_clicker.domain.geometry import ScreenPx
from sr_clicker.domain.gestures import ButtonAction, MouseButton
from sr_clicker.domain.result import Err, Ok
from sr_clicker.infrastructure import windows_input as win

LEFT, RIGHT = MouseButton.LEFT, MouseButton.RIGHT


class Desktop:
    """Lo que se mandaría a Windows, y lo que Windows contestaría."""

    def __init__(self) -> None:
        self.flags: list[int] = []
        self.sent: list[tuple] = []
        self.accepts = True
        self.elevated = False
        self.down: set[int] = set()
        self.now = 100.0

    def send(self, *inputs) -> bool:
        self.sent.append(inputs)
        if self.accepts:
            self.flags += [i.flags for i in inputs]
        return self.accepts


@pytest.fixture
def desktop(monkeypatch) -> Desktop:
    d = Desktop()
    monkeypatch.setattr(win, "_send", d.send)
    monkeypatch.setattr(win, "_foreground_out_of_reach", lambda: d.elevated)
    monkeypatch.setattr(win, "time", SimpleNamespace(perf_counter=lambda: d.now))
    monkeypatch.setattr(
        win,
        "user32",
        SimpleNamespace(
            GetAsyncKeyState=lambda k: -32768 if k in d.down else 0,
            GetDoubleClickTime=lambda: 500,
            GetSystemMetrics=lambda i: (1920, 1080)[i],
            GetCursorPos=lambda p: 0,
        ),
    )
    return d


@pytest.mark.parametrize("total", [1920, 1080, 2560, 1366])
def test_cada_pixel_vuelve_a_si_mismo(total: int) -> None:
    """Windows convierte con n * total / 65536. @spec REQ-03"""
    assert all(win.to_absolute(x, total) * total // 65536 == x for x in range(total))


def test_sendinput_funciona_sin_mover_el_raton_de_sitio() -> None:
    """Pide la posición en la que ya está: valida la llamada real sin que se note."""
    win.use_real_pixels()
    pointer = win.WindowsPointer()
    errors = []
    for _ in range(15):  # si alguien usa el ratón durante el test, algún intento lo pilla quieto
        before = pointer.position()
        assert isinstance(before, Ok)
        assert isinstance(pointer.move_to(before.value), Ok)
        time.sleep(0.004)
        after = pointer.position().value
        errors.append(max(abs(after.x - before.value.x), abs(after.y - before.value.y)))
        time.sleep(0.05)
    assert min(errors) == 0


def test_botones_se_sueltan_una_vez_y_solo_si_son_nuestros(desktop) -> None:
    """@spec REQ-15"""
    pointer = win.WindowsPointer()
    pointer.button(ButtonAction(LEFT, False))  # sería el botón real del usuario
    assert desktop.flags == []
    pointer.button(ButtonAction(LEFT, True))
    pointer.button(ButtonAction(LEFT, True))
    pointer.button(ButtonAction(RIGHT, True))
    pointer.release_all()
    pointer.release_all()
    assert desktop.flags[:2] == [0x0002, 0x0008]
    assert sorted(desktop.flags[2:]) == [0x0004, 0x0010]


@pytest.mark.parametrize(("gap", "flags"), [(0.1, [2, 4, 2]), (0.45, [2, 4, 2]), (0.8, [2, 4, 2, 4, 2])])
def test_doble_clic_lento_llega_a_windows_como_seguido(desktop, gap, flags) -> None:
    """Windows da medio segundo; si ya pasó, se añade un clic pegado al segundo. @spec REQ-15"""
    pointer = win.WindowsPointer()
    pointer.button(ButtonAction(LEFT, True))
    pointer.button(ButtonAction(LEFT, False))
    desktop.now += gap
    pointer.button(ButtonAction(LEFT, True, double=True))
    assert desktop.flags == flags


def test_nuestro_boton_no_parece_el_del_usuario(desktop) -> None:
    """Si lo pareciera, cada clic cedería el control. @spec REQ-07, REQ-15"""
    pointer = win.WindowsPointer()
    desktop.down = {0x01}
    assert pointer.any_button_down()  # el usuario
    pointer.button(ButtonAction(LEFT, True))
    assert not pointer.any_button_down()
    pointer.button(ButtonAction(LEFT, False))
    assert not pointer.any_button_down()  # Windows aún puede darlo por pulsado
    desktop.down.clear()
    desktop.now += 0.2
    pointer.confirm_releases()
    desktop.down = {0x01}
    assert pointer.any_button_down()  # ahora sí es el usuario


@pytest.mark.parametrize("honest", [True, False])
def test_ventana_de_administrador_al_soltar_no_deja_el_boton_pulsado(desktop, honest) -> None:
    """Windows acepta la orden, la ignora y no lo dice; quizá tampoco dice que sigue pulsado.

    @spec REQ-15, RNF-09, R6
    """
    pointer = win.WindowsPointer()
    pointer.button(ButtonAction(LEFT, True))
    desktop.elevated = True
    desktop.down = {0x01} if honest else set()
    pointer.button(ButtonAction(LEFT, False))
    for _ in range(5):
        desktop.now += 0.2
        pointer.confirm_releases()
        assert not pointer.any_button_down()
    desktop.elevated, desktop.down = False, {0x01}  # se cierra y el botón sigue abajo
    sent = len(desktop.flags)
    desktop.now += 0.2
    pointer.confirm_releases()
    assert desktop.flags[sent:] == [0x0004]
    desktop.down = set()
    for _ in range(3):
        desktop.now += 0.2
        pointer.confirm_releases()
    assert len(desktop.flags) == sent + 1  # ya está: no sigue insistiendo


def test_la_ventana_de_delante_se_puede_consultar() -> None:
    """La llamada real a Windows no falla."""
    assert win._foreground_out_of_reach() in (True, False)


def test_si_windows_no_deja_soltar_se_reintenta(desktop) -> None:
    """Pantalla bloqueada o ventana de permisos a mitad de un arrastre. @spec RNF-09"""
    pointer = win.WindowsPointer()
    pointer.button(ButtonAction(LEFT, True))
    desktop.accepts = False
    pointer.release_all()
    assert isinstance(pointer.move_to(ScreenPx(1, 1)), Err)
    assert isinstance(pointer.position(), Err)
    desktop.accepts = True
    pointer.release_all()
    assert desktop.flags == [0x0002, 0x0004]


def test_una_pulsacion_rechazada_no_queda_apuntada(desktop) -> None:
    pointer = win.WindowsPointer()
    desktop.accepts = False
    assert isinstance(pointer.button(ButtonAction(LEFT, True)), Err)
    desktop.accepts = True
    pointer.release_all()
    assert desktop.flags == []


def test_tecla_global_avisa_y_se_suelta() -> None:
    """Simula el aviso de Windows, sin pulsar teclas. @spec REQ-06"""
    pressed = threading.Event()
    f24 = 0x87  # no está en los teclados normales
    key = win.GlobalHotkey(pressed.set, f24)
    assert isinstance(key.start(), Ok)
    assert isinstance(win.GlobalHotkey(pressed.set, f24).start(), Err)  # ocupada
    win.user32.PostThreadMessageW(key._thread_id, win._WM_HOTKEY, 1, 0)
    assert pressed.wait(1)
    key.stop()
    again = win.GlobalHotkey(pressed.set, f24)
    assert isinstance(again.start(), Ok)
    again.stop()


def test_el_tamano_de_input_es_el_de_windows() -> None:
    """Si no cuadra, SendInput no hace nada: son 40 bytes en 64 bits."""
    assert ctypes.sizeof(win._Input) == 40


@pytest.mark.parametrize("units", [120, -30])
def test_la_rueda_lleva_el_signo(desktop, units) -> None:
    """@spec REQ-19"""
    assert isinstance(win.WindowsPointer().scroll(units), Ok)
    ((wheel,),) = desktop.sent
    assert wheel.flags == 0x0800 and ctypes.c_int32(wheel.data).value == units


def test_la_vista_de_tareas_suelta_todas_las_teclas(desktop) -> None:
    """@spec REQ-20"""
    assert isinstance(win.WindowsPointer().task_view(), Ok)
    (keys,) = desktop.sent
    assert [(k.key, bool(k.flags & 2)) for k in keys] == [(0x5B, False), (9, False), (9, True), (0x5B, True)]


def test_si_windows_no_deja_no_se_queda_la_tecla_windows_pulsada(desktop) -> None:
    """@spec REQ-20, RNF-09"""
    desktop.accepts = False
    pointer = win.WindowsPointer()
    assert isinstance(pointer.scroll(120), Err) and isinstance(pointer.task_view(), Err)
    (last,) = desktop.sent[-1]
    assert last.key == 0x5B and last.flags & 2
