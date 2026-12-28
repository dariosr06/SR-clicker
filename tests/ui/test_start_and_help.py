# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La pantalla de inicio, el cambio de cámara y la ayuda. @spec REQ-22, REQ-23, RNF-08"""

from __future__ import annotations

import pytest
from fakes import SCREEN, MemoryStore, Rig
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from sr_clicker.application.settings import Appearance, CalibrationProfile, Settings
from sr_clicker.domain.control import ControlState
from sr_clicker.domain.geometry import ImagePoint
from sr_clicker.domain.gestures import Finger, FingerAction
from sr_clicker.domain.mapping import HomographyMapper
from sr_clicker.domain.result import Err
from sr_clicker.infrastructure import windows_input as win
from sr_clicker.ui import app as app_module
from sr_clicker.ui.hand_art import Pose
from sr_clicker.ui.help_view import OFF
from sr_clicker.ui.main_window import MainWindow
from sr_clicker.ui.start_view import NO_CAMERAS

CORNERS = (ImagePoint(0.7, 0.3), ImagePoint(0.3, 0.3), ImagePoint(0.3, 0.7), ImagePoint(0.7, 0.7))


class Cameras:
    """Las que hay conectadas en cada momento."""

    def __init__(self, *names: str) -> None:
        self.names = names

    def __call__(self) -> tuple[str, ...]:
        return self.names


def opened(cameras: Cameras, settings: Settings | None = None) -> tuple[Rig, MainWindow]:
    rig = Rig()
    window = MainWindow(rig.loop, "", settings, cameras)
    window._timer.stop()
    window.show()
    QApplication.processEvents()
    return rig, window


@pytest.fixture
def application(qt, monkeypatch):
    """La aplicación entera, sin empezar y sin encender nada."""
    hotkey = win.GlobalHotkey
    monkeypatch.setattr(app_module, "GlobalHotkey", lambda pressed: hotkey(pressed, 0x87))
    rig = Rig()
    made = app_module.SrClickerApp(rig.source, rig.tracker, rig.pointer, SCREEN, MemoryStore(), Cameras("Una", "Dos"))
    made.show()
    yield rig, made
    made.close()


# --- El inicio ---


def test_la_camara_sigue_apagada_hasta_empezar(application) -> None:
    """@spec REQ-22, RNF-08"""
    rig, app = application
    app._hotkey_pressed()  # F8
    app.window.hide()
    app.tray.toggle.trigger()
    assert app.window.isVisible()  # desde la bandeja, enseña dónde se empieza
    QTest.qWait(200)
    assert rig.source.n == 0 and app.loop.state is ControlState.PAUSED and app.loop._threads == []
    start = app.window.start_view
    start.options[1].click()
    start.begin.click()
    QTest.qWait(200)
    assert rig.source.n > 0 and rig.source.wanted == "Dos" and app.window.started
    assert app.window.settings.camera == "Dos"
    assert app.loop.state is ControlState.PAUSED  # se ve la imagen, pero no manda hasta activarlo


def test_la_lista_se_actualiza_sola_y_conserva_la_elegida(qt) -> None:
    """@spec REQ-22"""
    cameras = Cameras()
    _rig, window = opened(cameras)
    start = window.start_view
    assert not start.begin.isEnabled() and start.selected() == ""
    assert NO_CAMERAS in [label.text() for label in start.findChildren(QLabel)]
    cameras.names = ("Una", "Tom & Jerry")
    start.look()
    assert start.begin.isEnabled() and start.selected() == "Una"
    start.options[1].click()
    cameras.names = ("Nueva", "Una", "Tom & Jerry")
    start.look()
    assert start.selected() == "Tom & Jerry"
    cameras.names = ("Nueva",)
    start.look()
    assert start.selected() == "Nueva"
    window.hide()


@pytest.mark.parametrize(("remembered", "chosen"), [("Dos", "Dos"), ("Ya no está", "Una"), ("", "Una")])
def test_viene_marcada_la_de_la_ultima_vez(qt, remembered, chosen) -> None:
    """@spec REQ-13, REQ-22"""
    _rig, window = opened(Cameras("Una", "Dos"), Settings(camera=remembered))
    assert window.start_view.selected() == chosen
    window.hide()


def test_la_de_la_ultima_vez_se_marca_aunque_se_enchufe_despues(qt) -> None:
    """Salvo que ya se haya elegido otra. @spec REQ-22"""
    for touched in (False, True):
        cameras = Cameras("Portátil")
        _rig, window = opened(cameras, Settings(camera="USB"))
        if touched:
            window.start_view.options[0].click()
        cameras.names = ("Portátil", "USB")
        window.start_view.look()
        assert window.start_view.selected() == ("Portátil" if touched else "USB")
        window.hide()


def test_si_no_puede_empezar_lo_dice_y_deja_repetir(qt, monkeypatch) -> None:
    """@spec REQ-22"""
    rig, window = opened(Cameras("Una"))
    monkeypatch.setattr(rig.loop, "start", lambda: Err("Falta el modelo."))
    window.start_view.begin.click()
    problem = window.start_view.problem
    assert problem.isVisible() and problem.text() == "Falta el modelo." and not window.started
    assert window.start_view.begin.isEnabled() and window.start_view.begin.text() == "Empezar"
    window.hide()


# --- Cambiar de cámara ---


def test_cambiar_de_camara_desde_ajustes(bench) -> None:
    """@spec REQ-22"""
    rig, window = bench
    rig.loop.toggle()
    window.stage.open_panel("Ajustes")
    choice = window.options.camera
    assert [choice.itemText(i) for i in range(choice.count())] == ["Cámara", "Otra & más"]
    choice.textActivated.emit("Otra & más")
    assert rig.source.wanted == window.settings.camera == "Otra & más"
    assert rig.loop.state is ControlState.PAUSED


def test_la_elegida_se_ve_aunque_no_este_conectada(qt) -> None:
    """@spec REQ-22"""
    _rig, window = opened(Cameras("Una"))
    window.enter("Desconectada")
    window.stage.open_panel("Ajustes")
    assert window.options.camera.currentText() == "Desconectada"
    window.hide()


def test_la_calibracion_de_antes_tambien_se_recupera_desde_ajustes(qt) -> None:
    """@spec REQ-09"""
    rig, window = opened(Cameras("Una", "Dos"), Settings(calibration=CalibrationProfile(CORNERS, "0", (32, 32))))
    window.enter("Dos")
    rig.run(n=3)
    window.refresh()
    window._set_camera("Una")
    rig.run(n=3)
    window.refresh()
    assert isinstance(rig.loop._controller.mapper, HomographyMapper) and window.stage.notice.text() == ""
    window.hide()


@pytest.mark.parametrize(("chosen", "valid"), [("Una", True), ("Dos", False)])
def test_la_calibracion_de_antes_vale_para_la_primera_camara(qt, chosen, valid) -> None:
    """Se guardaba con el número de cámara. @spec REQ-09"""
    rig, window = opened(Cameras("Una", "Dos"), Settings(calibration=CalibrationProfile(CORNERS, "0", (32, 32))))
    window.enter(chosen)
    rig.run(n=3)
    window.refresh()
    assert isinstance(rig.loop._controller.mapper, HomographyMapper) is valid
    window.hide()


def test_el_tema_del_pc_se_llama_predeterminado(bench) -> None:
    """@spec REQ-21"""
    _rig, window = bench
    assert window.options.themes[Appearance.SYSTEM].text() == "Predeterminado"


# --- Cómo se usa ---


def test_la_ayuda_se_abre_desde_el_inicio_y_vuelve(qt) -> None:
    """@spec REQ-23, RNF-12"""
    _rig, window = opened(Cameras("Una"))
    window.activateWindow()
    QTest.mouseClick(window.start_view.help, Qt.MouseButton.LeftButton)
    assert window.help.isVisible() and window.focusWidget() is window.help.leave
    QTest.keyClick(window.help.leave, Qt.Key.Key_Escape)
    assert window.start_view.isVisible() and window.focusWidget() is window.start_view.help
    window.hide()


def test_leyendo_la_ayuda_se_sigue_controlando_el_puntero(bench, hand) -> None:
    """@spec REQ-23"""
    rig, window = bench
    rig.loop.toggle()
    window.stage.open_panel("Gestos")
    window.gestures.help.click()
    moves = len(rig.pointer.path)
    for step in range(10):
        rig.run(hand(0.4 + step / 50))
        window.refresh()
    assert window.help.isVisible() and window.started and len(rig.pointer.path) > moves
    window.help.leave.click()
    assert window.stage.isVisible() and window.gestures.isVisible()


def test_la_ayuda_cuenta_lo_que_hace_cada_gesto_ahora(bench) -> None:
    """@spec REQ-18, REQ-19, REQ-23"""
    _rig, window = bench
    names, ways = window.help.names, window.help.ways
    window._open_help()
    assert set(names) == set(Pose)
    assert names[Pose.THUMB].text() == "Clic izquierdo" and "no hace nada" in ways[Pose.MIDDLE].text()
    assert "subes" in ways[Pose.FIST].text() and not any(OFF in way.text() for way in ways.values())
    window._set_bindings({Finger.THUMB: FingerAction.DOUBLE_CLICK})
    window.gestures.clicks.setChecked(False)
    window._set_gestures(False, False, True)
    window._open_help()
    assert names[Pose.THUMB].text() == "Doble clic" and "no hace nada" in ways[Pose.PINKY].text()
    assert "bajas" in ways[Pose.FIST].text()
    assert {pose for pose, way in ways.items() if OFF in way.text()} == {Pose.THUMB, Pose.FIST, Pose.ROCK}


def test_si_se_para_leyendo_la_ayuda_avisa_la_bandeja(application, monkeypatch) -> None:
    """La barra con el motivo está tapada. @spec REQ-10, REQ-23"""
    rig, app = application
    told = []
    monkeypatch.setattr(app.tray, "show_snapshot", lambda _snapshot, seen: told.append(seen))
    monkeypatch.setattr(app.window, "isActiveWindow", lambda: True)
    app.window.enter("Una")
    app.window.refresh()
    app.window._open_help()
    app.window.refresh()
    assert told[-2:] == [True, False]


@pytest.mark.parametrize("size", [(780, 520), (1216, 684)])
def test_ningun_texto_de_la_ayuda_se_corta(bench, size) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.resize(*size)
    window._open_help()
    QApplication.processEvents()
    for label in window.help.findChildren(QLabel):
        assert label.height() >= label.heightForWidth(label.width()), label.text()
    bar = window.help.area.horizontalScrollBar()
    assert bar.maximum() == 0
