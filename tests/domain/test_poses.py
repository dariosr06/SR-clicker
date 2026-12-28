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
from sr_clicker.domain.gestures import GestureInterpreter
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
    def __init__(self) -> None:
        self.controller = PointerController(
            PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=True),
            gestures=GestureInterpreter(), scroller=FistScroller(), rock=RockSwitch(),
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


@pytest.mark.parametrize(("y", "sign"), [(0.3, -1), (0.7, 1)])
def test_invertido_subir_el_puno_baja(fist, y, sign) -> None:
    """@spec REQ-19"""
    desk = Desk()
    desk.controller.scroller.inverted = True
    desk.show(fist(0.5), 0.5)
    assert desk.wheel == 0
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


# --- Gesto de rock, con el dorso ---

ROCK = {"index": 170, "pinky": 1.7}


@pytest.fixture(params=["mano bien", "mano confundida"])
def dorsum(palm, request):
    """La mano girada: los nudillos cambian de lado y el modelo quizá diga que es la otra mano."""

    def build(**fingers):
        made = palm(**fingers)
        world = tuple(dataclasses.replace(p, x=-p.x) for p in made.world)
        side = Handedness.LEFT if request.param == "mano bien" else Handedness.RIGHT
        return dataclasses.replace(made, world=world, handedness=side)

    return build


def test_abre_la_vista_una_vez_por_gesto(palm, dorsum) -> None:
    """@spec REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 3)
    assert desk.shortcuts == 1 and desk.presses == 0
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 1)
    assert desk.shortcuts == 2 and desk.presses == 0


def test_con_la_palma_el_menique_siempre_es_un_clic(palm, fist) -> None:
    """Venga de señalar o del puño. @spec REQ-15, REQ-20"""
    for before in (palm(), fist()):
        desk = Desk()
        desk.show(before, 1)
        desk.show(palm(), 0.2)
        desk.show(palm(**ROCK), 2)
        assert desk.shortcuts == 0 and desk.presses == 1


def test_girar_la_mano_con_los_dedos_ya_fuera(palm, dorsum) -> None:
    """De canto el modelo no sabe de qué lado está: ni clic ni gesto. @spec REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    edge = palm(**ROCK)
    world = list(edge.world)
    world[5] = dataclasses.replace(world[5], x=0.003, z=0.03)
    desk.show(dataclasses.replace(edge, world=tuple(world)), 0.2)
    desk.show(dorsum(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_volver_a_la_palma_sin_bajar_los_dedos_no_hace_clic(palm, dorsum) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.6)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_quien_senala_con_el_dorso_conserva_su_clic(palm, dorsum) -> None:
    """Lo raro para esa persona es la palma. @spec REQ-15"""
    desk = Desk()
    desk.show(dorsum(), 1)
    desk.show(dorsum(**ROCK), 1)
    assert desk.shortcuts == 0 and desk.presses == 1


def test_un_instante_no_basta_ni_la_mano_abierta(palm, dorsum) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.2)
    desk.show(dorsum(middle=170, ring=170, **ROCK), 1)
    desk.show(dorsum(), 0.3)
    assert desk.shortcuts == 0


def test_con_el_pulgar_fuera_tampoco_hace_clic(palm, dorsum) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.6)
    desk.show(dorsum(thumb=1.0, **ROCK), 0.6)  # lo saca con el gesto ya hecho
    assert desk.shortcuts == 1 and desk.presses == 0


@pytest.mark.parametrize("bad", ["nada", "meñique", "palma"])
def test_un_fallo_breve_ni_lo_repite_ni_hace_clic(palm, dorsum, bad) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.6)
    desk.show({"nada": None, "meñique": dorsum(pinky=1.0), "palma": palm(**ROCK)}[bad], 0.1)
    desk.show(dorsum(**ROCK), 0.6)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_usar_el_raton_a_mitad_no_repite_el_gesto(palm, dorsum) -> None:
    """Repetirlo cerraría la vista recién abierta. @spec REQ-07, REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.8)
    desk.cursor = ScreenPx(300, 300)
    desk.show(dorsum(**ROCK), 3)
    assert desk.controller.state is ControlState.TRACKING
    assert desk.shortcuts == 1 and desk.presses == 0


def test_activar_o_encenderlo_con_el_gesto_hecho_no_lo_lanza(palm) -> None:
    """@spec REQ-06, REQ-20"""
    desk, back = Desk(), palm(back=True, **ROCK)
    desk.show(back, 0.8)
    desk.controller.handle(ControlEvent.PAUSE)
    desk.controller.handle(ControlEvent.ACTIVATE)
    desk.show(back, 0.8)
    desk.controller.rock = RockSwitch()  # como al tocar la casilla
    desk.show(back, 0.8)
    assert desk.shortcuts == 0


def test_levantar_la_mano_con_el_gesto_ya_hecho_vale(palm) -> None:
    """Sin haber señalado antes, se cree lo que diga el modelo sobre qué mano es. @spec REQ-20"""
    desk = Desk()
    desk.show(None, 1.2)
    desk.show(palm(back=True, **ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


@pytest.mark.parametrize("held", [{"thumb": 1.0}, ROCK])
def test_con_un_boton_pulsado_no_se_abre(palm, dorsum, held) -> None:
    """Girar la mano arrastrando no es el gesto. @spec REQ-15, REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(palm(**held), 0.3)
    assert desk.presses == 1
    desk.show(dorsum(**{**ROCK, **held}), 1)
    assert desk.shortcuts == 0


def test_senalar_un_rato_con_el_dorso_no_invierte_el_gesto(palm, dorsum) -> None:
    """Tras abrir la vista se señala así para elegir ventana. @spec REQ-15, REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.6)
    desk.show(dorsum(), 0.7)
    desk.show(palm(), 0.2)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 1


def test_se_puede_tardar_en_levantar_el_menique(palm, dorsum) -> None:
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(), 1)
    desk.show(dorsum(**ROCK), 1)
    assert desk.shortcuts == 1 and desk.presses == 0


def test_cambiar_de_mano_no_lo_lanza(palm) -> None:
    """Los nudillos de la otra mano miran al otro lado. @spec REQ-15"""
    desk, first = Desk(), palm()
    world = tuple(dataclasses.replace(p, x=-p.x) for p in first.world)
    desk.show(dataclasses.replace(first, world=world, handedness=Handedness.RIGHT), 1)
    desk.show(None, 1.2)
    desk.show(palm(), 0.2)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 0 and desk.presses == 1


def test_cambiar_de_mano_sin_dejar_de_verla_no_lo_lanza(palm) -> None:
    """Pasa en la grabación de F0.7: la muñeca salta al otro lado. @spec REQ-15"""
    desk, first = Desk(), palm()
    world = tuple(dataclasses.replace(p, x=-p.x) for p in first.world)
    aside = tuple(dataclasses.replace(p, x=p.x + 0.4) for p in first.landmarks)
    desk.show(dataclasses.replace(first, world=world, landmarks=aside, handedness=Handedness.RIGHT), 1)
    desk.show(palm(), 0.2)
    desk.show(palm(**ROCK), 1)
    assert desk.shortcuts == 0 and desk.presses == 1


def test_perder_la_mano_y_volver_con_un_fotograma_malo_no_lo_repite(palm, dorsum) -> None:
    """@spec REQ-20"""
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(dorsum(**ROCK), 0.6)
    desk.show(None, 0.4)
    desk.show(dorsum(index=100, pinky=1.7), FRAME)
    desk.show(dorsum(**ROCK), 1)
    assert desk.shortcuts == 1


def test_con_la_palma_inclinada_el_menique_sigue_siendo_su_clic(palm) -> None:
    """A unos 65 grados. @spec REQ-15"""
    tilted = palm(**ROCK)
    world = list(tilted.world)
    world[5] = dataclasses.replace(world[5], z=0.07)
    tilted = dataclasses.replace(tilted, world=tuple(world))
    assert 0.3 < tilted.palm_to_camera() < 0.5
    desk = Desk()
    desk.show(palm(), 1)
    desk.show(tilted, 1)
    assert desk.shortcuts == 0 and desk.presses == 1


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
