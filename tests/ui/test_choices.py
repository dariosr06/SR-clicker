# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Dedos, calibración y ajustes en la ventana. @spec REQ-09, REQ-13, REQ-18"""

from __future__ import annotations

from dataclasses import replace

import pytest
from fakes import FRAME, SCREEN, MemoryStore, Rig
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from sr_clicker.application.settings import CalibrationProfile, Settings
from sr_clicker.domain.control import ControlState
from sr_clicker.domain.geometry import ActiveZone, ImagePoint
from sr_clicker.domain.gestures import DEFAULT_BINDINGS, Finger, FingerAction, MouseButton
from sr_clicker.domain.hand import Handedness
from sr_clicker.domain.mapping import HomographyMapper, ZoneMapper
from sr_clicker.infrastructure import windows_input as win
from sr_clicker.ui import app as app_module
from sr_clicker.ui import licenses, panels
from sr_clicker.ui.main_window import OTHER_CAMERA, MainWindow
from sr_clicker.ui.texts import ACTIONS, advice

A = FingerAction
CORNERS = (ImagePoint(0.7, 0.3), ImagePoint(0.3, 0.3), ImagePoint(0.3, 0.7), ImagePoint(0.7, 0.7))


def pick(window: MainWindow, finger: Finger, action: FingerAction | None) -> None:
    window.gestures.choices[finger].setCurrentIndex(list(ACTIONS).index(action))


def test_cambiar_un_dedo_vale_al_momento(bench, hand) -> None:
    """@spec REQ-18"""
    rig, window = bench
    pick(window, Finger.THUMB, A.RIGHT_CLICK)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held == {MouseButton.RIGHT}
    pick(window, Finger.THUMB, None)  # con el botón pulsado: no se queda enganchado
    assert rig.pointer.held == set()
    assert "Pulgar" not in window.stage.openers["Gestos"].accessibleDescription()


def test_avisa_de_dedos_repetidos_y_vuelve_a_lo_de_siempre(bench) -> None:
    """@spec REQ-18"""
    _rig, window = bench
    assert window.gestures.advice.text() == ""
    pick(window, Finger.PINKY, A.LEFT_CLICK)
    assert "hacen lo mismo" in window.gestures.advice.text()
    window.gestures.reset.click()
    assert window.gestures.advice.text() == "" and window.settings.bindings == DEFAULT_BINDINGS
    assert [c.currentText() for c in window.gestures.choices.values()] == ["Clic izquierdo", "Nada", "Clic derecho"]


def test_un_doble_clic_sobre_pausar_pausa_una_vez(bench, hand) -> None:
    """El dedo puede tener «Doble clic». @spec REQ-06, REQ-18"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(), 10)
    window.stage.open_panel("Gestos")
    QApplication.processEvents()
    for control in (window.stage.toggle, window.gestures.clicks):
        QTest.qWait(QApplication.doubleClickInterval() + 50)
        place = control.mapTo(window, control.rect().center())
        # Por la ventana, como llega de Windows: pulsar, soltar, doble y soltar.
        QTest.mouseDClick(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place)
        QApplication.processEvents()
    assert rig.loop.state is ControlState.PAUSED and not window.gestures.clicks.isChecked()


def test_consejos() -> None:
    assert advice({}) == "Ningún dedo hace clic."
    assert "teclear" in advice({Finger.MIDDLE: A.LEFT_CLICK})
    assert "izquierdo" in advice({Finger.THUMB: A.RIGHT_CLICK})


def test_quitar_y_poner_los_clics_conserva_los_dedos(bench, hand) -> None:
    rig, window = bench
    pick(window, Finger.THUMB, A.MIDDLE_CLICK)
    window.gestures.clicks.setChecked(False)
    window.gestures.clicks.setChecked(True)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held == {MouseButton.MIDDLE}


def test_el_aviso_nombra_el_dedo_que_hay_que_bajar(bench, hand) -> None:
    rig, window = bench
    rig.loop.toggle()
    rig.run(replace(hand(pinky=1.8), handedness=Handedness.LEFT), 10)  # con la palma
    window.refresh()
    assert window.stage.notice.text() == "Baja el meñique para poder hacer clic."


# --- Calibración ---


def walk(rig, view, hand, p: ImagePoint, seconds: float) -> None:
    for _ in range(round(seconds / FRAME)):
        rig.run(hand(p.x, p.y))
        view.tick()


def test_calibrar_entero_desde_la_ventana(bench, hand) -> None:
    """@spec REQ-09"""
    rig, window = bench
    changes = []
    window.settings_changed.connect(changes.append)
    window.zone.calibrate.click()
    view = window.calibration
    assert view.isFullScreen() and "1 de 4" in view.title.text()
    walk(rig, view, hand, CORNERS[0], 2)
    for corner in CORNERS:
        walk(rig, view, hand, corner, 1.2)
    assert view.title.text() == "Comprobación" and not view.preview.isVisible()
    assert view._block.geometry().bottom() < view.target_at(view.session.target).y() - 60
    walk(rig, view, hand, ImagePoint(0.5, 0.5), 1.2)
    assert view.title.text() == "Calibración guardada"
    assert rig.loop.state is ControlState.PAUSED
    assert isinstance(rig.loop._controller.mapper, HomographyMapper)
    assert changes[-1].calibration.size == (32, 32)
    view.leave.click()
    assert window.calibration is None
    assert window.zone.by_hand.isHidden() and not window.zone.calibrated.isHidden()
    QTest.keyClick(window.stage.preview, Qt.Key.Key_Right)  # calibrada, las flechas no hacen nada
    assert isinstance(rig.loop._controller.mapper, HomographyMapper)
    window.options.mirror.setChecked(False)  # solo cambia cómo se ve
    assert isinstance(rig.loop._controller.mapper, HomographyMapper)
    window.zone.forget.click()
    assert isinstance(rig.loop._controller.mapper, ZoneMapper) and changes[-1].calibration is None


@pytest.mark.parametrize("how", ["escape", "f8", "camara", "boton"])
def test_cancelar_no_cambia_nada(bench, hand, how) -> None:
    """@spec REQ-06, REQ-09"""
    rig, window = bench
    before = window.settings
    window.zone.calibrate.click()
    view = window.calibration
    walk(rig, view, hand, CORNERS[0], 3.2)
    assert view.session.step == 1
    if how == "escape":
        QTest.keyClick(view, Qt.Key.Key_Escape)
    elif how == "f8":
        rig.loop.toggle()
    elif how == "camara":
        rig.source.frozen = True
        rig.run(hand(), 20)
    else:
        view.leave.click()
    view.tick()
    window.refresh()
    assert window.calibration is None and window.settings == before
    assert rig.loop.state is (ControlState.FAILED if how == "camara" else ControlState.PAUSED)


def test_una_calibracion_mala_deja_la_zona_y_se_puede_repetir(bench, hand) -> None:
    """@spec REQ-09"""
    rig, window = bench
    window.zone.calibrate.click()
    view = window.calibration
    walk(rig, view, hand, CORNERS[0], 2)
    for i in (0, 2, 1, 3):
        walk(rig, view, hand, CORNERS[i], 1.2)
    assert "no vale" in view.title.text() and "cruzadas" in view.text.text()
    assert window.settings.calibration is None
    view.again.click()
    assert "1 de 4" in view.title.text() and rig.loop.state is ControlState.CALIBRATING
    window.refresh()
    assert not window.zone.calibrate.isEnabled()  # una sola a la vez
    view.close()
    window.refresh()
    assert window.zone.calibrate.isEnabled()


def test_repetir_usa_el_tamano_de_imagen_de_ahora(bench, hand) -> None:
    """La cámara puede haber vuelto con otra resolución. @spec REQ-09"""
    rig, window = bench
    window.zone.calibrate.click()
    view = window.calibration
    view._size = (1, 1)
    view.again.click()
    assert view._size == (32, 32)
    view.close()


@pytest.mark.parametrize(("camera", "size", "valid"), [("A", (32, 32), True), ("A", (64, 32), False), ("B", (32, 32), False)])
def test_la_calibracion_solo_vale_para_su_camara(qt, camera, size, valid) -> None:
    """@spec REQ-09"""
    rig = Rig()
    zone = ActiveZone(ImagePoint(0.4, 0.4), 0.3, 0.3)
    window = MainWindow(rig.loop, "", Settings(zone, calibration=CalibrationProfile(CORNERS, camera, size)))
    window.enter("A")
    assert rig.loop._controller.mapper == ZoneMapper(zone, True) and window.stage.notice.text() == ""
    rig.run(n=3)
    window.refresh()
    assert isinstance(rig.loop._controller.mapper, HomographyMapper) is valid
    assert (window.stage.notice.text() == OTHER_CAMERA) is not valid


# --- Se recuerda al cerrar ---


def test_lo_elegido_se_guarda_al_cerrar_y_se_usa_al_abrir(qt, monkeypatch) -> None:
    """@spec REQ-13"""
    hotkey = win.GlobalHotkey
    monkeypatch.setattr(app_module, "GlobalHotkey", lambda pressed: hotkey(pressed, 0x85))
    store = MemoryStore()
    for turn in range(2):
        rig = Rig()
        application = app_module.SrClickerApp(rig.source, rig.tracker, rig.pointer, SCREEN, store)
        window = application.window
        if turn == 0:
            window.zone.size_slider.setValue(30)
            window.options.mirror.setChecked(False)
            window._set_bindings({Finger.PINKY: A.LEFT_CLICK})
            window.gestures.invert.setChecked(True)
            assert store.saves == 0  # aún esperando por si hay más cambios
        else:
            assert window.zone.size_slider.value() == 30 and not window.options.mirror.isChecked()
            assert window.gestures.invert.isChecked()
            assert window.stage.openers["Gestos"].accessibleDescription() == "Meñique: clic izquierdo"
        application.close()
    assert store.saves == 1


def test_un_guardado_que_falla_se_reintenta_al_cerrar(qt, monkeypatch) -> None:
    """@spec REQ-13"""
    hotkey = win.GlobalHotkey
    monkeypatch.setattr(app_module, "GlobalHotkey", lambda pressed: hotkey(pressed, 0x85))
    rig, store = Rig(), MemoryStore()
    application = app_module.SrClickerApp(rig.source, rig.tracker, rig.pointer, SCREEN, store)
    store.broken = True
    application.window.options.mirror.setChecked(False)
    application._save()
    rig.run(n=3)
    application.window.refresh()
    assert application.window.stage.notice.text() == "no se puede guardar"
    store.broken = False
    application.close()
    assert store.settings.mirror is False and application.window.unsaved == ""


# --- Gestos de la mano entera ---


def test_apagar_y_encender_los_gestos(bench, closed) -> None:
    """@spec REQ-19, REQ-20"""
    rig, window = bench
    assert window.gestures.scroll.isChecked() and window.gestures.task_view.isChecked()
    window.gestures.scroll.click()
    window.gestures.task_view.click()
    assert not window.settings.scroll and not window.settings.task_view
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    window.refresh()
    assert "Desplazando" not in window.stage.state.text()
    window.gestures.reset.click()
    assert window.settings.scroll and window.settings.task_view
    rig.run(closed(0.5), 10)
    window.refresh()
    assert "Desplazando" in window.stage.state.text()


def test_arranca_con_lo_guardado(qt, closed) -> None:
    """@spec REQ-13, REQ-19"""
    rig = Rig()
    window = MainWindow(rig.loop, settings=Settings(scroll=False))
    window._timer.stop()
    rig.run(n=3)
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    rig.run(closed(0.2), 20)
    assert rig.pointer.wheel == []
    window.deleteLater()


def test_invertir_el_puno(bench, closed) -> None:
    """@spec REQ-19"""
    rig, window = bench
    panel = window.gestures
    assert not panel.invert.isChecked() and "subes" in panel.way.text()

    def scrolled() -> int:
        rig.pointer.wheel.clear()
        rig.run(closed(0.5), 10)
        rig.run(closed(0.2), 20)
        return sum(rig.pointer.wheel)

    rig.loop.toggle()
    assert scrolled() > 0
    panel.invert.click()
    assert window.settings.scroll_inverted and "bajas" in panel.way.text()
    assert scrolled() < 0
    panel.clicks.click()
    panel.scroll.click()
    assert not panel.invert.isEnabled()  # sin desplazar no hay sentido que invertir
    panel.reset.click()
    assert panel.invert.isEnabled() and window.settings.clicks and not window.settings.scroll_inverted
    assert scrolled() > 0


def test_ajustes_ensena_la_version_y_las_licencias(bench, monkeypatch, tmp_path) -> None:
    """@spec REQ-24, RNF-14"""
    _rig, window = bench
    opened, web = [], []
    monkeypatch.setattr(licenses.LicensesDialog, "exec", lambda self: opened.append(self.notices.toPlainText()))
    monkeypatch.setattr(panels.QDesktopServices, "openUrl", lambda url: web.append(url.toString()))
    window.options.licenses.click()
    assert opened == [licenses.ONLY_PACKAGED]  # desde el código no hay fichero
    (tmp_path / "LICENCIAS.txt").write_text("Qt, LGPL", encoding="utf-8-sig")
    monkeypatch.setattr(licenses, "resource", tmp_path.joinpath)
    window.options.licenses.click()
    assert opened[-1] == "Qt, LGPL"
    window.options.privacy.click()
    assert web == [panels.PRIVACY_URL]
