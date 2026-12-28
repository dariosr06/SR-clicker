# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Clics con pulgar y meñique, sin ratón real. @spec REQ-15, REQ-18"""

from __future__ import annotations

import dataclasses

import pytest

from sr_clicker.domain.control import ControlEvent, ControlState, ControlStateMachine, CursorReading
from sr_clicker.domain.geometry import ScreenPx, ScreenSize, WorldPoint
from sr_clicker.domain.gestures import Finger, FingerAction, GestureInterpreter, MouseButton
from sr_clicker.domain.pointer import MoveTo, PointerController
from sr_clicker.domain.smoothing import PointSmoother

SCREEN = ScreenSize(1920, 1080)
FRAME = 1 / 30
THUMB, PINKY = {"thumb": 0.9}, {"pinky": 1.8}
LEFT, RIGHT = MouseButton.LEFT, MouseButton.RIGHT


class Desk:
    """Ratón de mentira: anota cada botón con el sitio en que estaba el puntero."""

    def __init__(self, **options) -> None:
        self.controller = PointerController(
            PointSmoother(SCREEN),
            ControlStateMachine(hotkey_ready=True),
            gestures=GestureInterpreter(**options),
        )
        self.controller.handle(ControlEvent.ACTIVATE)
        self.cursor, self.now, self.used = ScreenPx(960, 540), 100.0, False
        self.log: list[tuple[MouseButton, bool, ScreenPx]] = []
        self.path: list[ScreenPx] = []
        self.doubles: list[bool] = []  # uno por pulsación

    def show(self, hand, n: int = 1) -> None:
        for _ in range(n):
            self.now += FRAME
            command = self.controller.update(hand, CursorReading(self.cursor, self.used), self.now)
            if isinstance(command, MoveTo):
                self.cursor = command.target
            self.log += [(a.button, a.pressed, self.cursor) for a in command.buttons]
            self.doubles += [a.double for a in command.buttons if a.pressed]
            self.path.append(self.cursor)

    def buttons(self) -> list[tuple[MouseButton, bool]]:
        return [entry[:2] for entry in self.log]


@pytest.mark.parametrize(("pose", "button"), [(THUMB, LEFT), (PINKY, RIGHT)])
def test_cada_dedo_pulsa_su_boton_y_al_bajar_lo_suelta(hand, pose, button) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**pose), 1)
    assert desk.log == []  # un fotograma puede ser un error
    desk.show(hand(**pose), 8)
    assert desk.buttons() == [(button, True)]
    desk.show(hand(), 10)
    assert desk.buttons() == [(button, True), (button, False)]


def test_el_clic_cae_donde_apuntaba_aunque_el_gesto_mueva_el_indice(hand) -> None:
    """El índice se va unos 45 px al levantar el pulgar, como en F0.7. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.45, 0.45), 40)
    aim = desk.cursor
    for i in range(1, 12):
        desk.show(hand(0.45 + min(i, 5) * 0.0024, 0.45, **(THUMB if i > 1 else {})))
    desk.show(hand(0.45, 0.45), 6)
    assert desk.buttons() == [(LEFT, True), (LEFT, False)]
    assert {entry[2] for entry in desk.log} == {aim}


def test_doble_clic_en_el_mismo_pixel(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    for shift in (0.004, 0.0, 0.004, 0.0):
        desk.show(hand(0.5 + shift, 0.5, **(THUMB if shift else {})), 5)
    assert desk.buttons() == [(LEFT, True), (LEFT, False)] * 2
    assert len({entry[2] for entry in desk.log}) == 1
    assert desk.doubles == [False, True]


@pytest.mark.parametrize(("gap", "double"), [(3, True), (15, True), (27, True), (40, False)])
def test_dos_toques_lentos_tambien_son_doble_clic(hand, gap, double) -> None:
    """Hasta 1 s tras soltar; más tarde son dos clics sueltos. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    for _ in range(2):
        desk.show(hand(**THUMB), 5)
        desk.show(hand(), gap)
    assert desk.doubles == [False, double]


@pytest.mark.parametrize(("away", "double"), [(0.02, True), (0.04, True), (0.08, False)])
def test_entre_dos_toques_el_indice_puede_moverse_un_poco(hand, away, double) -> None:
    """Media zona son 960 px: 0,02 son 77 px, que ya sueltan el puntero. Con una zona pequeña es un
    temblor normal. Lejos son dos clics, cada uno en su sitio. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 5)
    desk.show(hand(0.5 + away, 0.5), 8)
    desk.show(hand(0.5 + away * (0.5 if double else 1), 0.5), 12)
    desk.show(hand(0.5 + away * (0.5 if double else 1), 0.5, **THUMB), 5)
    first, second = (place for _, pressed, place in desk.log if pressed)
    assert desk.doubles == [False, double]
    assert (first == second) is double


def test_perder_la_postura_un_instante_no_estropea_el_doble_clic(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 5)
    desk.show(hand(), 3)
    desk.show(hand(ring=170), 7)
    desk.show(hand(), 6)
    desk.show(hand(**THUMB), 5)
    assert desk.doubles == [False, True]


def test_el_tercer_toque_no_es_otro_doble_clic_ni_lo_es_otro_boton(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    for pose in (THUMB, THUMB, THUMB, PINKY):
        desk.show(hand(**pose), 5)
        desk.show(hand(), 5)
    assert desk.doubles == [False, True, False, False]


def test_un_toque_brusco_no_arrastra_ni_estropea_el_doble_clic(hand) -> None:
    """El índice da un tirón de más de 60 px con cada toque. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.5, 0.5), 40)
    aim = desk.cursor
    for _ in range(2):
        for shift in (0.0, 0.03, 0.05, 0.05):
            desk.show(hand(0.5 + shift, 0.5, **THUMB))
        for shift in (0.03, 0.0, 0.0, 0.0):
            desk.show(hand(0.5 + shift, 0.5))
    assert desk.doubles == [False, True]
    assert {entry[2] for entry in desk.log} == {aim}


def test_un_dedo_que_ya_estaba_arriba_no_estorba_al_otro(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(**THUMB), 20)
    assert desk.controller.gestures.blocked
    desk.show(hand(**THUMB, **PINKY), 5)
    assert desk.buttons() == [(RIGHT, True)]


def test_un_fallo_breve_de_la_pose_no_pierde_el_clic(hand) -> None:
    """@spec REQ-12, REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(middle=150, **THUMB), 2)
    desk.show(hand(**THUMB), 4)
    assert desk.buttons() == [(LEFT, True)]


def test_bajar_el_dedo_sin_senalar_tambien_lo_desbloquea(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(**PINKY), 20)
    assert desk.controller.gestures.blocked
    desk.show(hand(index=60), 3)  # menos de lo que tarda en dar la mano por perdida
    desk.show(hand(**PINKY), 4)
    assert desk.buttons() == [(RIGHT, True)]


def test_arrastrar_sigue_al_dedo_sin_saltar_y_al_soltar_vuelve_suave(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.6, 0.5), 20)
    start = desk.cursor
    desk.path.clear()  # sin la llegada inicial
    desk.show(hand(0.6, 0.5, **THUMB), 6)
    for i in range(40):
        desk.show(hand(0.6 - 0.005 * i, 0.5, **THUMB))
    desk.show(hand(0.4, 0.5, **THUMB), 15)
    desk.show(hand(0.4, 0.5), 40)
    (_, _, pressed), (_, _, released) = desk.log
    assert pressed == start
    assert released.x - pressed.x > 500
    assert max(abs(b.x - a.x) for a, b in zip(desk.path, desk.path[1:])) < 60


@pytest.mark.parametrize("options", [{"thumb": 0.9, "pinky": 1.8}])
def test_los_dos_a_la_vez_no_pulsan_nada(hand, options) -> None:
    """Una mano que se abre, y luego cierra el pulgar el último. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 1)
    desk.show(hand(**options), 10)
    desk.show(hand(**THUMB), 10)
    assert desk.log == []
    desk.show(hand(), 3)
    desk.show(hand(**THUMB), 5)
    assert desk.buttons() == [(LEFT, True)]


def test_abrir_y_cerrar_la_mano_no_hace_clic(hand) -> None:
    """El pulgar es el último en bajar. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(middle=175, ring=175, thumb=0.9, pinky=1.8), 3)
    desk.show(hand(**THUMB), 10)
    assert desk.log == []


def test_empezar_con_el_pulgar_arriba_no_hace_clic(hand) -> None:
    """@spec REQ-15"""
    desk = Desk()
    desk.show(hand(**THUMB), 30)
    assert desk.controller.state is ControlState.TRACKING
    assert desk.log == []


@pytest.mark.parametrize("how", ["mano", "raton"])
def test_perder_la_mano_o_usar_el_raton_suelta_el_boton(hand, how) -> None:
    """@spec REQ-15, RNF-09"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 6)
    if how == "raton":
        desk.used = True
    desk.show(None if how == "mano" else hand(**THUMB), 6)
    assert desk.buttons() == [(LEFT, True), (LEFT, False)]
    assert desk.controller.gestures.held is None


def test_una_perdida_breve_no_suelta_lo_que_se_arrastra(hand) -> None:
    """@spec REQ-05, REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 6)
    desk.show(None, 3)
    desk.show(hand(**THUMB), 6)
    assert desk.buttons() == [(LEFT, True)]


def test_los_botones_se_pueden_cambiar_o_quitar(hand) -> None:
    """@spec REQ-18"""
    desk = Desk(bindings={Finger.THUMB: FingerAction.RIGHT_CLICK, Finger.PINKY: None})
    desk.show(hand(), 20)
    desk.show(hand(**PINKY), 10)
    desk.show(hand(), 5)
    desk.show(hand(**THUMB), 10)
    assert desk.buttons() == [(RIGHT, True)]


@pytest.mark.parametrize(("pose", "frames"), [({"middle": 150}, 3), ({"middle": 150, "pinky": 1.8}, 1)])
def test_un_fallo_de_la_pose_no_suelta_lo_que_se_arrastra(hand, pose, frames) -> None:
    """@spec REQ-05, REQ-15"""
    desk = Desk()
    desk.show(hand(0.6), 20)
    for i in range(30):
        desk.show(hand(0.6 - 0.005 * i, **THUMB))
    desk.show(hand(0.45, **pose, **THUMB), frames)
    desk.show(hand(0.45, **THUMB), 10)
    assert desk.buttons() == [(LEFT, True)]


@pytest.mark.parametrize("moves", [True, False])
def test_un_toque_tras_arrastrar_o_mantener_no_es_doble_clic(hand, moves) -> None:
    """Soltar un archivo y tocarlo lo selecciona, no lo abre. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.6), 20)
    end = 0.45 if moves else 0.6
    for i in range(30):
        desk.show(hand(max(end, 0.6 - 0.01 * i), **THUMB))
    desk.show(hand(end), 8)
    desk.show(hand(end, **THUMB), 5)
    assert desk.doubles == [False, False]


def test_arrastrar_nada_mas_pulsar_no_se_queda_corto(hand) -> None:
    """Lo que se mueve el dedo antes de confirmarse el arrastre no se pierde. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.7), 40)
    start = desk.cursor
    desk.show(hand(0.7, **THUMB), 2)
    for i in range(1, 21):
        desk.show(hand(0.7 - 0.01 * i, **THUMB))
    desk.show(hand(0.5, **THUMB), 30)
    dragged = desk.cursor.x - start.x
    free = Desk()
    free.show(hand(0.7), 40)
    origin = free.cursor
    free.show(hand(0.5), 60)
    assert abs(dragged - (free.cursor.x - origin.x)) < 15


def test_un_dedo_sin_boton_no_deja_el_puntero_clavado(hand) -> None:
    """@spec REQ-18"""
    desk = Desk(bindings={Finger.THUMB: FingerAction.LEFT_CLICK, Finger.PINKY: None})
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 5)
    desk.show(hand(), 4)
    desk.show(hand(**PINKY), 30)
    assert not desk.controller.gestures.frozen


def test_sin_gestos_no_hay_clics(hand) -> None:
    desk = Desk()
    desk.controller = dataclasses.replace(desk.controller, gestures=None)
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 10)
    assert desk.log == []


def test_el_corazon_hace_clic_si_se_elige_y_si_no_corta_el_control(hand) -> None:
    """@spec REQ-12, REQ-18"""
    chosen = Desk(bindings={Finger.MIDDLE: FingerAction.LEFT_CLICK})
    usual = Desk()
    for desk in (chosen, usual):
        desk.show(hand(), 20)
        desk.show(hand(middle=170), 10)
        desk.show(hand(), 5)
    assert chosen.buttons() == [(LEFT, True), (LEFT, False)]
    assert usual.buttons() == []


def test_con_el_corazon_elegido_la_mano_abierta_sigue_sin_controlar(hand) -> None:
    """@spec REQ-12"""
    desk = Desk(bindings={Finger.MIDDLE: FingerAction.LEFT_CLICK})
    desk.show(hand(middle=170, ring=170, thumb=0.9, pinky=1.8), 20)
    assert desk.log == [] and desk.buttons() == []


def test_un_dedo_puede_hacer_doble_clic_de_una_vez(hand) -> None:
    """@spec REQ-18"""
    desk = Desk(bindings={Finger.THUMB: FingerAction.DOUBLE_CLICK})
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 5)
    assert desk.buttons() == [(LEFT, True), (LEFT, False), (LEFT, True)]
    desk.show(hand(), 5)
    desk.show(hand(**THUMB), 5)
    desk.show(hand(), 5)
    assert desk.buttons() == [(LEFT, True), (LEFT, False), (LEFT, True), (LEFT, False)] * 2
    assert not any(desk.doubles)


def test_un_dedo_sin_accion_puede_quedarse_levantado(hand) -> None:
    """Quien quita el pulgar suele llevarlo siempre fuera. @spec REQ-18"""
    desk = Desk(bindings={Finger.THUMB: None, Finger.PINKY: FingerAction.LEFT_CLICK})
    desk.show(hand(), 20)
    desk.show(hand(**THUMB), 10)
    assert desk.controller.gestures.blocked == ()
    desk.show(hand(**THUMB, **PINKY), 5)
    assert desk.buttons() == [(LEFT, True)]


def test_un_clic_en_otro_sitio_no_cae_donde_el_anterior(hand) -> None:
    """Tras un clic el puntero sigue clavado un momento, pero el dedo ya apunta a otro sitio. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(0.5, 0.5), 20)
    desk.show(hand(0.5, 0.5, **THUMB), 5)
    desk.show(hand(0.5, 0.5), 2)
    desk.show(hand(0.4, 0.5), 16)
    desk.show(hand(0.4, 0.5, **THUMB), 5)
    first, second = (place for _, pressed, place in desk.log if pressed)
    assert second.x - first.x > 300
    assert desk.doubles == [False, False]


def test_con_la_mano_temblando_se_puede_hacer_doble_clic_sin_prisa(hand) -> None:
    """El meñique de Dario con su zona calibrada: entre toque y toque el índice vaga unos 90 px. @spec REQ-15"""
    desk = Desk(bindings={Finger.PINKY: FingerAction.LEFT_CLICK})
    desk.show(hand(), 20)
    desk.show(hand(**PINKY), 18)
    for shift in (0.01, 0.02, 0.024, 0.02, 0.01):
        desk.show(hand(0.5 + shift, 0.5), 4)
    desk.show(hand(0.505, 0.5, **PINKY), 10)
    desk.show(hand(), 5)
    assert desk.doubles == [False, True]
    assert len({place for *_, place in desk.log}) == 1


def victory(hand):
    """La V con el pulgar recogido sobre el anular. Como en la foto de MediaPipe: la articulación del
    corazón queda a 0,63 del pulgar y la del anular, a 0,26."""
    pose = hand(middle=170)
    world = list(pose.world)
    world[4], world[10], world[12] = (
        WorldPoint(-0.004, 0.14, 0), WorldPoint(0.059, 0.14, 0), WorldPoint(0.118, 0.164, 0)
    )
    return dataclasses.replace(pose, world=tuple(world))


def test_levantar_el_corazon_no_parece_levantar_tambien_el_pulgar(hand) -> None:
    """Dos dedos a la vez no pulsan nada: el doble clic del corazón se perdía. @spec REQ-18"""
    desk = Desk(bindings={Finger.THUMB: FingerAction.RIGHT_CLICK, Finger.MIDDLE: FingerAction.DOUBLE_CLICK})
    desk.show(hand(), 20)
    desk.show(victory(hand), 8)
    desk.show(hand(), 8)
    assert desk.buttons() == [(LEFT, True), (LEFT, False)] * 2


@pytest.mark.parametrize(("angle", "presses"), [(80, 0), (112, 1)])
def test_el_corazon_hace_clic_sin_estirarlo_del_todo(hand, angle, presses) -> None:
    """Señalando, el de Dario se queda en 80° como mucho. @spec REQ-18"""
    desk = Desk(bindings={Finger.MIDDLE: FingerAction.LEFT_CLICK})
    desk.show(hand(), 20)
    desk.show(hand(middle=angle), 8)
    desk.show(hand(), 8)
    assert desk.buttons() == [(LEFT, True), (LEFT, False)] * presses


def test_sin_accion_el_corazon_a_medias_no_corta_el_control(hand) -> None:
    """@spec REQ-12"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(middle=112), 10)
    before = desk.cursor
    desk.show(hand(0.6, 0.5, middle=112), 20)
    assert abs(desk.cursor.x - before.x) > 200


@pytest.mark.parametrize(("reach", "presses"), [(1.0, 0), (1.15, 0), (1.25, 1)])
def test_el_menique_hace_clic_sin_estirarlo_del_todo(hand, reach, presses) -> None:
    """Recogido, el de Dario llega a 1,0 y moviendo la mano deprisa, a 1,15 un instante. @spec REQ-15"""
    desk = Desk()
    desk.show(hand(), 20)
    desk.show(hand(pinky=reach), 8)
    desk.show(hand(pinky=0.9), 8)
    assert desk.buttons() == [(RIGHT, True), (RIGHT, False)] * presses
