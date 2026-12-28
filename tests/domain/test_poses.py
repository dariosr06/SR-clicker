# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Desplazar con el puño y abrir la vista de tareas. @spec REQ-19, REQ-20"""

from __future__ import annotations

import dataclasses

import pytest

from sr_clicker.domain.control import ControlEvent, ControlState, ControlStateMachine, CursorReading
from sr_clicker.domain.geometry import ImagePoint, ScreenPx, ScreenSize
from sr_clicker.domain.gestures import Finger, FingerAction, GestureInterpreter
from sr_clicker.domain.hand import Handedness
from sr_clicker.domain.pointer import MoveTo, PointerController
from sr_clicker.domain.poses import NOTCH, FistScroller, RockSwitch, Shortcut, Wheel, is_fist
from sr_clicker.domain.smoothing import PointSmoother

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30
PALM = 0.2  # alto de la palma en la imagen


@pytest.fixture
def palm(hand):
    """Mano izquierda con la palma a la cámara y los nudillos a esa altura de la imagen."""

    def build(y: float = 0.5, back: bool = False, **fingers):
        made = hand(0.5, y, **fingers)
        image = list(made.landmarks)
        for k in (5, 9, 13, 17):
            image[k] = ImagePoint(0.5, y)
        image[0] = ImagePoint(0.5, y + PALM)
        side = Handedness.RIGHT if back else Handedness.LEFT
        return dataclasses.replace(made, landmarks=tuple(image), handedness=side)

    return build


@pytest.fixture
def fist(palm):
    return lambda y=0.5, **fingers: palm(y, **{"index": 40, **fingers})


class Desk:
    def __init__(self, bindings=None) -> None:
        gestures = GestureInterpreter() if bindings is None else GestureInterpreter(bindings=bindings)
        self.controller = PointerController(
            PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=True),
            gestures=gestures, scroller=FistScroller(), rock=RockSwitch(),
        )  # fmt: skip
        self.cursor, self.now = ScreenPx(960, 540), 100.0
        self.wheel, self.shortcuts, self.presses = 0, 0, 0
        self.controller.handle(ControlEvent.ACTIVATE)

    def show(self, hand, seconds: float) -> None:
        for _ in range(round(seconds / FRAME)):
            self.now += FRAME
            command = self.controller.update(hand, CursorReading(self.cursor, False), self.now)
            if isinstance(command, MoveTo):
                self.cursor = command.target
            self.presses += sum(b.pressed for b in command.buttons)
            self.wheel += command.extra.units if isinstance(command.extra, Wheel) else 0
            self.shortcuts += command.extra is Shortcut.TASK_VIEW


# --- El puño ---


def test_que_es_un_puno(palm, fist) -> None:
    """@spec REQ-19"""
    assert is_fist(fist())
    assert not is_fist(palm())  # señalando
    assert not is_fist(fist(thumb=1.0))  # pulgar arriba
    assert not is_fist(fist(back=True))  # se ve el dorso, como al teclear
    for open_finger in ({"index": 160}, {"middle": 160}, {"ring": 160}, {"pinky": 1.6}):
        assert not is_fist(fist(**open_finger))


@pytest.mark.parametrize(("y", "sign"), [(0.3, 1), (0.7, -1)])
def test_subir_el_puno_sube_y_bajarlo_baja(palm, fist, y, sign) -> None:
    """@spec REQ-19"""
    desk = Desk()
    desk.show(palm(), 0.5)
    desk.show(fist(0.5), 0.5)
    assert desk.wheel == 0  # recién cerrado no se mueve
    desk.show(fist(y), 1)
    assert 3 * NOTCH < sign * desk.wheel < 20 * NOTCH


def test_mas_lejos_va_mas_rapido_y_volver_lo_para(fist) -> None:
    """@spec REQ-19"""
    desk, turned = Desk(), []
    desk.show(fist(0.5), 0.5)
    for y in (0.4, 0.3, 0.5):
        before = desk.wheel
        desk.show(fist(y), 1)
        turned.append(desk.wheel - before)
    assert 0 < turned[0] < turned[1]
    assert turned[2] == 0


def test_abrir_la_mano_o_perderla_lo_para(palm, fist) -> None:
    """@spec REQ-19"""
    for after in (palm(0.3, index=170, middle=170, ring=170, pinky=1.8), palm(0.3), None):
        desk = Desk()
        desk.show(fist(0.5), 0.5)
        desk.show(fist(0.3), 0.5)
        desk.show(after, 0.3)
        stopped = desk.wheel
        desk.show(after, 1)
        assert desk.wheel == stopped > 0 and not desk.controller.scroller.active


def test_un_fallo_breve_no_lo_corta(fist) -> None:
    desk = Desk()
    desk.show(fist(0.5), 0.5)
    desk.show(fist(0.3), 0.5)
    desk.show(None, 0.1)
    assert desk.controller.scroller.active
    before = desk.wheel
    desk.show(fist(0.3), 0.5)
    assert desk.wheel > before


def test_cerrar_de_paso_no_desplaza(palm, fist) -> None:
    desk = Desk()
    desk.show(palm(), 0.5)
    desk.show(fist(0.5), 0.1)
    desk.show(fist(0.2), 0.06)
    desk.show(palm(), 0.5)
    assert desk.wheel == 0


def test_el_puntero_vuelve_a_donde_apuntaba_y_se_queda(palm, fist) -> None:
    """Al cerrar la mano el índice baja; la rueda debe caer en la ventana elegida. @spec REQ-19"""
    desk = Desk()
    desk.show(palm(0.5), 1)
    aimed = desk.cursor
    for y in (0.52, 0.55, 0.58):  # el índice se dobla
        desk.show(palm(y), FRAME)
    assert desk.cursor.y > aimed.y + 20
    desk.show(fist(0.5), 0.5)
    assert abs(desk.cursor.y - aimed.y) <= 5
    settled = desk.cursor
    desk.show(fist(0.3), 1)
    assert desk.cursor == settled and desk.presses == 0


def test_mover_el_raton_para_el_desplazamiento(fist) -> None:
    """@spec REQ-07, REQ-19"""
    desk = Desk()
    desk.show(fist(0.5), 0.5)
    desk.show(fist(0.3), 0.5)
    desk.cursor = ScreenPx(300, 300)
    desk.show(fist(0.3), FRAME)
    before = desk.wheel
    desk.show(fist(0.3), 0.5)
    assert desk.controller.state is ControlState.YIELDED_TO_MOUSE and desk.wheel == before


def test_pausar_lo_olvida(fist) -> None:
    """@spec REQ-06, REQ-19"""
    desk = Desk()
    desk.show(fist(0.5), 0.5)
    desk.controller.handle(ControlEvent.PAUSE)
    before = desk.wheel
    desk.show(fist(0.1), 1)
    assert desk.wheel == before and not desk.controller.scroller.active


# --- Índice y meñique ---

ROCK = {"index": 170, "pinky": 1.7}


def test_abre_la_vista_una_vez_por_gesto(palm, fist) -> None:
    """@spec REQ-20"""
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 3)
    assert desk.shortcuts == 1 and desk.presses == 0
    desk.show(palm(), 1)  # baja el meñique y sigue señalando
    assert desk.presses == 0
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 2 and desk.presses == 0


def test_los_dedos_no_suben_en_el_mismo_fotograma(palm, fist) -> None:
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(), 0.2)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_senalando_el_menique_sigue_siendo_un_clic(palm) -> None:
    """Es la misma postura: cuenta cómo se llega a ella. @spec REQ-15, REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(palm(**ROCK), 2)
    assert desk.shortcuts == 0 and desk.presses == 1


def test_tras_un_clic_con_el_corazon_el_menique_sigue_siendo_un_clic(palm) -> None:
    desk = Desk({Finger.MIDDLE: FingerAction.LEFT_CLICK, Finger.PINKY: FingerAction.RIGHT_CLICK})
    desk.show(palm(), 1)
    desk.show(palm(middle=150), 0.6)
    desk.show(palm(), 0.1)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 0 and desk.presses == 2


def test_con_el_dorso_no_se_abre(palm, fist) -> None:
    """@spec REQ-20"""
    desk = Desk()
    desk.show(fist(back=True), 0.4)
    desk.show(palm(back=True, **ROCK), 1)
    assert desk.shortcuts == 0


def test_un_instante_no_basta_ni_la_mano_abierta(palm, fist) -> None:
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 0.2)
    desk.show(palm(middle=170, ring=170, **ROCK), 1)
    assert desk.shortcuts == 0


def test_con_el_pulgar_fuera_tampoco_hace_clic(palm, fist) -> None:
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 0.6)
    desk.show(palm(thumb=1.0, **ROCK), 0.6)  # lo saca con el gesto ya hecho
    assert desk.shortcuts == 1 and desk.presses == 0


def test_un_fallo_breve_no_lo_repite(palm, fist) -> None:
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 0.6)
    desk.show(None, 0.1)
    desk.show(palm(**ROCK), 0.6)
    assert desk.shortcuts == 1


# --- Encontrados en la revisión: dedos que ya estaban arriba ---


def test_usar_el_raton_a_mitad_no_repite_el_gesto(palm, fist) -> None:
    """Repetirlo cerraría la vista recién abierta. @spec REQ-07, REQ-20"""
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(**ROCK), 0.8)
    desk.cursor = ScreenPx(300, 300)
    desk.show(palm(**ROCK), 3)
    assert desk.controller.state is ControlState.TRACKING
    assert desk.shortcuts == 1 and desk.presses == 0


def test_senalando_mientras_manda_el_raton_el_menique_sigue_siendo_un_clic(palm) -> None:
    """@spec REQ-07, REQ-15"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.cursor = ScreenPx(300, 300)
    while desk.controller.state is not ControlState.YIELDED_TO_MOUSE or desk.now < 101.5:
        desk.show(palm(), FRAME)
    while desk.controller.state is not ControlState.TRACKING:
        desk.show(palm(), FRAME)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 0 and desk.presses == 1


def test_activar_o_encenderlo_con_los_dedos_arriba_no_lo_lanza(palm) -> None:
    """@spec REQ-06, REQ-20"""
    desk = Desk()
    desk.show(palm(**ROCK), 0.8)
    desk.controller.handle(ControlEvent.PAUSE)
    desk.controller.handle(ControlEvent.ACTIVATE)
    desk.show(palm(**ROCK), 0.8)
    desk.controller.rock = RockSwitch()  # como al tocar la casilla
    desk.show(palm(**ROCK), 0.8)
    assert desk.shortcuts == 0


def test_perder_la_mano_un_momento_con_el_menique_arriba_no_lo_lanza(palm) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(palm(**ROCK), 1)
    desk.show(None, 0.4)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 0


def test_levantar_la_mano_con_el_gesto_ya_hecho_vale(palm) -> None:
    """@spec REQ-20"""
    desk = Desk()
    desk.show(None, 1.2)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_con_un_boton_pulsado_no_se_abre(palm, fist) -> None:
    """El pulgar sale antes que el meñique. @spec REQ-15, REQ-20"""
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(), 0.1)
    desk.show(palm(thumb=1.0), 0.14)
    assert desk.presses == 1
    desk.show(palm(thumb=1.0, **ROCK), 1)
    assert desk.shortcuts == 0


@pytest.mark.parametrize("before", [0.24, 0.8])
def test_un_menique_mal_leido_un_instante_no_es_un_clic(palm, fist, before) -> None:
    desk = Desk()
    desk.show(fist(), 0.4)
    desk.show(palm(), 0.2)
    desk.show(palm(**ROCK), before)
    desk.show(palm(index=170, pinky=1.0), FRAME)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_un_indice_mal_leido_no_corta_el_desplazamiento(palm, fist) -> None:
    """@spec REQ-19"""
    desk = Desk()
    desk.show(fist(0.5), 0.5)
    desk.show(fist(0.3), 0.5)
    desk.show(palm(0.3), FRAME)
    before = desk.wheel
    desk.show(fist(0.3), 1)
    assert desk.wheel > before


def test_el_arrastre_se_suelta_donde_estaba_aunque_la_camara_se_pare(palm, fist) -> None:
    """Soltar y volver atrás no pueden ir juntos: se movería antes de soltar. @spec REQ-15, REQ-19"""
    desk = Desk()
    desk.show(palm(0.3), 1)
    for i in range(25):
        desk.show(palm(0.3 + 0.015 * i, thumb=1.0), FRAME)
    assert desk.controller.gestures.held is not None
    dragged = desk.cursor
    desk.show(fist(0.6), FRAME)
    desk.now += 0.23
    released_at = None
    for _ in range(10):
        desk.now += FRAME
        command = desk.controller.update(fist(0.6), CursorReading(desk.cursor, False), desk.now)
        desk.cursor = command.target if isinstance(command, MoveTo) else desk.cursor
        if any(not b.pressed for b in command.buttons):
            released_at = desk.cursor
    assert released_at == dragged
