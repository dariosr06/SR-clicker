# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""El bucle entero con cámara, modelo, puntero y reloj falsos. @spec RNF-13"""

from __future__ import annotations

import threading
import time

import pytest
from fakes import FRAME, SCREEN, FakePointer, FakeSource, FakeTracker, Rig

from sr_clicker.application import control_loop as cl
from sr_clicker.application.control_loop import ControlLoop
from sr_clicker.domain.control import ControlState, ControlStateMachine
from sr_clicker.domain.gestures import GestureInterpreter, MouseButton
from sr_clicker.domain.pointer import PointerController
from sr_clicker.domain.result import Err, Ok
from sr_clicker.domain.smoothing import PointSmoother

S = ControlState


@pytest.fixture
def rig(hand) -> Rig:
    """Ya controlando, con la mano quieta."""
    r = Rig()
    r.run(n=5)
    r.loop.toggle()
    r.run(hand(), 10)
    assert r.loop.state is S.TRACKING
    return r


def test_empieza_en_pausa_y_en_pausa_no_usa_el_modelo_ni_mueve(hand) -> None:
    """@spec REQ-06, RNF-06"""
    r = Rig()
    assert r.loop.state is S.PAUSED
    r.run(hand(), 20)
    assert r.loop.state is S.PAUSED and r.tracker.received == 0 and r.pointer.path == []


def test_la_mano_mueve_el_puntero_y_la_pausa_lo_para(rig, hand) -> None:
    """@spec REQ-03, REQ-06"""
    rig.run(hand(0.4), 30)
    assert rig.pointer.at.x > 1200  # en espejo: la izquierda de la imagen es su derecha
    rig.loop.toggle()
    moves = len(rig.pointer.path)
    rig.run(hand(0.6), 30)
    assert len(rig.pointer.path) == moves
    assert rig.loop.snapshot().hand is None


def test_sin_tecla_de_pausa_no_se_activa(hand) -> None:
    """@spec REQ-06"""
    r = Rig(hotkey=False)
    r.run(n=3)
    r.loop.toggle()
    r.run(hand(), 10)
    assert r.loop.state is S.PAUSED and r.notice == cl.NO_HOTKEY and r.pointer.path == []


def test_no_se_activa_antes_de_ver_la_camara() -> None:
    r = Rig()
    r.loop.toggle()
    assert r.loop.state is S.PAUSED and r.notice == cl.OPENING
    r.run(n=2)
    assert r.notice == ""


@pytest.mark.parametrize("how", ["congelada", "sin imagen"])
def test_camara_perdida_para_suelta_y_se_recupera_sin_reiniciar(rig, hand, how) -> None:
    """@spec REQ-01, RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held
    rig.source.frozen, rig.source.reads = how == "congelada", how == "congelada"
    rig.run(hand(thumb=0.9), 12)
    assert rig.loop.state is S.TRACKING  # menos de 500 ms
    rig.run(hand(thumb=0.9), 6)
    assert rig.loop.state is S.FAILED and rig.notice and not rig.pointer.held
    rig.loop.toggle()
    assert rig.loop.state is S.FAILED
    rig.source.frozen, rig.source.reads = False, True
    rig.run(hand(), 14)
    assert rig.loop.state is S.PAUSED and rig.notice == cl.RECOVERED  # nunca controla solo
    rig.now += 1
    rig.run(n=1)
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING and rig.notice == ""


def test_una_imagen_suelta_no_es_recuperarse(rig) -> None:
    """Iriun puede mostrar un cartel fijo de «desconectado». @spec REQ-01"""
    rig.source.frozen = True
    rig.run(n=20)
    rig.source.n += 1
    rig.run(n=30)
    assert rig.loop.state is S.FAILED


def test_si_la_camara_no_abre_lo_dice_y_lo_reintenta(hand) -> None:
    """@spec REQ-01"""
    r = Rig()
    r.source.available = False
    r.run(n=3)
    assert r.loop.state is S.FAILED and r.notice == "sin cámara"
    r.source.available = True
    r.run(n=15)
    assert r.loop.state is S.PAUSED
    assert r.notice == ""  # no «ha vuelto»: aún no se había visto ninguna imagen suya


def test_lectura_bloqueada_la_detecta_el_vigilante(rig, hand) -> None:
    """El hilo de captura no vuelve de `read()`. @spec REQ-01, RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.now += 0.6
    rig.loop.watch_step()
    assert rig.loop.state is S.FAILED and not rig.pointer.held


def test_modelo_atascado_acaba_en_pausa(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.tracker.stuck = True
    rig.run(hand(), 60)
    assert rig.loop.state is S.PAUSED and rig.notice == cl.MODEL_SILENT and not rig.pointer.held
    rig.tracker.stuck = False
    paused_at = rig.now
    while rig.now - paused_at < 1:
        rig.run(hand())
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_modelo_que_rechaza_la_imagen_acaba_en_pausa(rig) -> None:
    rig.tracker.rejects = True
    rig.run()
    assert rig.loop.state is S.PAUSED and rig.notice == "rechazada"


def test_pantalla_bloqueada_pausa_y_suelta_en_cuanto_se_puede(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.pointer.locked = True
    rig.run(hand(thumb=0.9), 3)
    assert rig.loop.state is S.PAUSED and rig.notice == "bloqueado" and rig.pointer.held
    rig.pointer.locked = False
    rig.run()
    assert not rig.pointer.held


def test_pausar_justo_al_pulsar_no_deja_el_boton_abajo(rig, hand) -> None:
    """F8 llega entre la comprobación y la pulsación. @spec REQ-06, REQ-15"""
    rig.pointer.before_press = rig.loop.toggle
    rig.run(hand(thumb=0.9), 3)
    assert rig.pointer.pressed == 1 and not rig.pointer.held
    assert rig.loop.state is S.PAUSED


def test_respuestas_de_antes_de_activar_no_cuentan(rig, hand) -> None:
    """El modelo contesta tarde a un fotograma de antes de la pausa."""
    old = rig.now
    rig.loop.toggle()
    rig.now += 0.2
    rig.loop.toggle()
    moves = len(rig.pointer.path)
    for i in range(5):
        rig.tracker.on_hand(hand(0.3), old - i * FRAME)
    assert len(rig.pointer.path) == moves


def test_error_inesperado_al_calcular_pausa(rig, hand) -> None:
    """@spec RNF-09"""
    rig.run(hand(thumb=0.9), 5)
    rig.loop._observer = lambda *_: 1 / 0
    with pytest.raises(ZeroDivisionError):
        rig.run(hand())
    assert rig.loop.state is S.PAUSED and rig.notice == cl.UNEXPECTED and not rig.pointer.held


@pytest.mark.parametrize("how", ["cámara", "modelo"])
def test_f8_justo_tras_pararse_solo_no_activa(rig, hand, how) -> None:
    """El usuario ve algo raro y pulsa F8 para pausar. @spec REQ-06, RNF-09"""
    if how == "cámara":
        rig.source.frozen = True
        rig.run(n=17)
        rig.source.frozen = False
        rig.run(n=12)
    else:
        rig.tracker.stuck = True
        while rig.loop.state is S.TRACKING:
            rig.run()
        rig.tracker.stuck = False
    notice = rig.notice
    rig.loop.toggle()
    assert rig.loop.state is S.PAUSED and rig.notice == notice != ""
    for _ in range(31):
        rig.run(hand())
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_pausar_y_activar_a_mano_no_espera(rig, hand) -> None:
    rig.loop.toggle()
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert rig.loop.state is S.TRACKING


def test_imagen_congelada_que_solo_revive_al_reabrir(rig) -> None:
    """@spec REQ-01"""
    rig.source.frozen = True
    opened = rig.source.open

    def reopen():
        rig.source.frozen = False
        return opened()

    rig.source.open = reopen
    rig.run(n=30 * 10)
    assert rig.source.closed == 1 and rig.loop.state is S.PAUSED


def test_camara_perdida_mientras_se_activa_conserva_el_aviso(rig) -> None:
    """@spec REQ-01"""
    rig.loop.toggle()
    rig.loop._lose_camera(cl.FROZEN)
    rig.loop._activate()
    assert rig.loop.state is S.FAILED and rig.notice == cl.FROZEN and not rig.loop._active.is_set()


def test_el_vigilante_no_anula_una_activacion_a_la_vez(rig) -> None:
    """F8 llega mientras el vigilante mira si está en pausa. @spec REQ-06"""
    rig.loop.toggle()
    rig.pointer.release_all = lambda: rig.loop._active.is_set() or rig.loop._activate()
    rig.loop.watch_step()
    assert rig.loop.state is S.SEARCHING


def test_siempre_se_comprueba_que_windows_ha_soltado(rig, hand) -> None:
    """También mientras se controla. @spec REQ-15, R6"""
    before = rig.pointer.confirmed
    rig.run(hand(), 5)
    assert rig.pointer.confirmed == before + 5


def test_cerrar_no_se_cuelga_con_el_modelo_atascado(rig) -> None:
    """@spec RNF-09"""
    stuck = threading.Event()
    rig.tracker.stop = lambda: stuck.wait(30)
    start = time.perf_counter()
    rig.loop.stop()
    assert time.perf_counter() - start < 5
    stuck.set()


def test_quitar_los_clics_suelta(rig, hand) -> None:
    """@spec REQ-15"""
    rig.run(hand(thumb=0.9), 5)
    rig.loop.set_clicks(False)
    assert not rig.pointer.held and not rig.loop.snapshot().clicks_enabled


def test_con_hilos_de_verdad_f8_no_espera_al_modelo_atascado(hand) -> None:
    """El hilo del modelo tiene el cerrojo y no lo suelta. @spec REQ-06, RNF-09"""
    source, tracker, pointer = FakeSource(time.perf_counter), FakeTracker(), FakePointer()
    read = source.next_frame
    source.next_frame = lambda: (time.sleep(0.005), read())[1]
    controller = PointerController(
        PointSmoother(SCREEN), ControlStateMachine(hotkey_ready=True), gestures=GestureInterpreter()
    )
    loop = ControlLoop(source, tracker, pointer, controller)
    assert isinstance(loop.start(), Ok)
    time.sleep(0.2)
    tracker.hand = hand()
    loop.toggle()
    time.sleep(0.3)
    assert loop.state is S.TRACKING and pointer.path
    pointer.held.add(MouseButton.LEFT)
    free, taken = threading.Event(), threading.Event()

    def hog() -> None:
        with loop._lock:
            taken.set()
            free.wait(5)

    threading.Thread(target=hog, daemon=True).start()
    assert taken.wait(1)
    start = time.perf_counter()
    loop.toggle()
    assert time.perf_counter() - start < 0.1  # REQ-06
    assert loop.state is S.PAUSED and not pointer.held
    free.set()
    loop.stop()
    assert source.closed == 1


# --- Gestos de la mano entera ---


def test_el_puno_gira_la_rueda_y_se_ve_en_el_estado(hand, closed) -> None:
    """@spec REQ-19"""
    rig = Rig()
    rig.loop.set_gestures(True, True)
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.run(closed(0.5), 10)
    assert rig.loop.snapshot().scrolling
    rig.run(closed(0.8), 20)
    assert sum(rig.pointer.wheel) < 0
    rig.loop.toggle()
    before = len(rig.pointer.wheel)
    rig.run(closed(0.2), 20)
    assert len(rig.pointer.wheel) == before and not rig.loop.snapshot().scrolling


def test_apagados_no_hacen_nada(hand, closed) -> None:
    """@spec REQ-19, REQ-20"""
    rig = Rig()
    rig.loop.set_gestures(False, False)
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    rig.run(closed(0.8), 20)
    rig.run(hand(pinky=1.7), 20)
    assert rig.pointer.wheel == [] and rig.pointer.task_views == 0


def test_la_vista_de_tareas_se_pide_una_vez(hand, closed) -> None:
    """@spec REQ-20"""
    rig = Rig()
    rig.loop.set_gestures(True, True)
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    rig.run(hand(pinky=1.7), 60)  # `hand` enseña el dorso
    assert rig.pointer.task_views == 1 and rig.pointer.pressed == 0
    assert rig.loop.snapshot().clicks_blocked == ()


def test_si_windows_rechaza_la_rueda_se_para(closed) -> None:
    """@spec RNF-09"""
    rig = Rig()
    rig.loop.set_gestures(True, True)
    rig.pointer.scroll = lambda units: Err("rechazada")
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    rig.run(closed(0.8), 20)
    assert rig.loop.state is ControlState.PAUSED and rig.notice == "rechazada"


def test_cambiar_de_camara_en_marcha_pausa_y_empieza_de_cero(hand) -> None:
    """@spec REQ-06, REQ-22"""
    rig = Rig()
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.loop.use_camera("Otra")
    assert rig.loop.state is ControlState.PAUSED and rig.source.wanted == "Otra"
    moves = len(rig.pointer.path)
    rig.run(hand(), 10)
    shown = rig.loop.snapshot()
    assert shown.frame is not None and shown.notice == "" and rig.source.closed == 1
    assert rig.loop.state is ControlState.PAUSED and len(rig.pointer.path) == moves


def test_elegir_otra_camara_quita_el_error_de_la_anterior() -> None:
    """@spec REQ-01, REQ-22"""
    rig = Rig()
    rig.source.available = False
    rig.run(n=2)
    assert rig.loop.state is ControlState.FAILED
    rig.source.available = True
    rig.loop.use_camera("Otra")
    rig.run(n=3)
    assert rig.loop.state is ControlState.PAUSED and rig.notice == ""


@pytest.mark.parametrize("frozen_first", [False, True])
def test_cerrar_despacio_la_camara_anterior_no_es_un_fallo(frozen_first) -> None:
    """El vigilante sigue mirando mientras se cierra. @spec REQ-01, REQ-22"""
    rig = Rig()
    rig.run(n=5)
    rig.source.frozen = frozen_first
    seen = []

    def slow_close() -> None:
        rig.now += 1
        rig.loop.watch_step()
        seen.append(rig.loop.state)

    rig.source.close = slow_close
    rig.loop.use_camera("Otra")
    rig.loop.capture_step()
    rig.source.frozen = False
    rig.run(n=2)
    assert seen == [ControlState.PAUSED] and rig.notice == ""
    rig.loop.toggle()
    assert rig.loop.state is not ControlState.PAUSED  # no hay que esperar a que «vuelva»
