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
from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox

from sr_clicker.application.settings import CalibrationProfile, Settings
from sr_clicker.domain.control import ControlState
from sr_clicker.domain.geometry import ActiveZone, ImagePoint
from sr_clicker.domain.gestures import DEFAULT_BINDINGS, Finger, FingerAction, MouseButton
from sr_clicker.domain.hand import Handedness
from sr_clicker.domain.mapping import HomographyMapper, ZoneMapper
from sr_clicker.infrastructure import windows_input as win
from sr_clicker.ui import app as app_module
from sr_clicker.ui.fingers_dialog import FingersDialog, advice
from sr_clicker.ui.glove_view import ACTIONS
from sr_clicker.ui.main_window import OTHER_CAMERA, MainWindow

A = FingerAction
CORNERS = (ImagePoint(0.7, 0.3), ImagePoint(0.3, 0.3), ImagePoint(0.3, 0.7), ImagePoint(0.7, 0.7))


def pick(dialog: FingersDialog, finger: Finger, action: FingerAction | None) -> None:
    dialog.choices[finger].setCurrentIndex(list(ACTIONS).index(action))


@pytest.fixture
def dialog(bench):
    _rig, window = bench
    QTest.mouseClick(window.fingers, Qt.MouseButton.LeftButton)
    found = window.findChild(FingersDialog)
    yield found
    found.close()


def test_cambiar_un_dedo_vale_al_momento(bench, dialog, hand) -> None:
    """@spec REQ-18"""
    rig, window = bench
    pick(dialog, Finger.THUMB, A.RIGHT_CLICK)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held == {MouseButton.RIGHT}
    pick(dialog, Finger.THUMB, None)  # con el botón pulsado: no se queda enganchado
    assert rig.pointer.held == set()
    assert "Pulgar" not in window.glove.accessibleDescription()


def test_avisa_de_dedos_repetidos_y_vuelve_a_lo_de_siempre(bench, dialog) -> None:
    """@spec REQ-18"""
    _rig, window = bench
    assert dialog.advice.text() == ""
    pick(dialog, Finger.PINKY, A.LEFT_CLICK)
    assert "hacen lo mismo" in dialog.advice.text()
    dialog.reset.click()
    assert dialog.advice.text() == "" and window.settings.bindings == DEFAULT_BINDINGS
    assert [c.currentText() for c in dialog.choices.values()] == ["Clic izquierdo", "Nada", "Clic derecho"]


def test_un_doble_clic_sobre_pausar_pausa_una_vez(bench, hand) -> None:
    """El dedo puede tener «Doble clic». @spec REQ-06, REQ-18"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(), 10)
    for control in (window.toggle, window.clicks):
        QTest.qWait(QApplication.doubleClickInterval() + 50)
        place = control.mapTo(window, control.rect().center())
        # Por la ventana, como llega de Windows: pulsar, soltar, doble y soltar.
        QTest.mouseDClick(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place)
        QApplication.processEvents()
    assert rig.loop.state is ControlState.PAUSED and not window.clicks.isChecked()


def test_consejos() -> None:
    assert advice({}) == "Ningún dedo hace clic."
    assert "teclear" in advice({Finger.MIDDLE: A.LEFT_CLICK})
    assert "izquierdo" in advice({Finger.THUMB: A.RIGHT_CLICK})


def test_quitar_y_poner_los_clics_conserva_los_dedos(bench, dialog, hand) -> None:
    rig, window = bench
    pick(dialog, Finger.THUMB, A.MIDDLE_CLICK)
    window.clicks.setChecked(False)
    window.clicks.setChecked(True)
    rig.loop.toggle()
    rig.run(hand(), 10)
    rig.run(hand(thumb=0.9), 5)
    assert rig.pointer.held == {MouseButton.MIDDLE}


def test_el_aviso_nombra_el_dedo_que_hay_que_bajar(bench, hand) -> None:
    rig, window = bench
    rig.loop.toggle()
    rig.run(replace(hand(pinky=1.8), handedness=Handedness.LEFT), 10)  # con la palma
    window.refresh()
    assert window.notice.text() == "Baja el meñique para poder hacer clic."


def test_el_guante_del_dialogo_ensena_lo_elegido(dialog) -> None:
    """Aquí no hay temporizador que termine el movimiento. @spec REQ-18"""
    assert (dialog.glove._pose.thumb, dialog.glove._pose.pinky) == (1, 1)
    pick(dialog, Finger.PINKY, None)
    pick(dialog, Finger.MIDDLE, A.DOUBLE_CLICK)
    assert (dialog.glove._pose.middle, dialog.glove._pose.pinky) == (1, 0)


def test_ningun_atajo_del_dialogo_se_repite(dialog) -> None:
    """Repetido, Alt+letra no activa ninguno. @spec RNF-12"""
    keys = [b.text().split("&")[1][0].lower() for b in dialog.findChildren(QAbstractButton) if "&" in b.text()]
    assert len(keys) == len(set(keys)) == 4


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
    QTest.mouseClick(window.calibrate, Qt.MouseButton.LeftButton)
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
    assert window.zone_box.isHidden() and not window.calibrated_box.isHidden()
    QTest.keyClick(window.preview, Qt.Key.Key_Right)  # calibrada, las flechas no hacen nada
    assert isinstance(rig.loop._controller.mapper, HomographyMapper)
    window.mirror.setChecked(False)  # solo cambia cómo se ve
    assert isinstance(rig.loop._controller.mapper, HomographyMapper)
    window.forget.click()
    assert isinstance(rig.loop._controller.mapper, ZoneMapper) and changes[-1].calibration is None


@pytest.mark.parametrize("how", ["escape", "f8", "camara", "boton"])
def test_cancelar_no_cambia_nada(bench, hand, how) -> None:
    """@spec REQ-06, REQ-09"""
    rig, window = bench
    before = window.settings
    window.calibrate.click()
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
    window.calibrate.click()
    view = window.calibration
    walk(rig, view, hand, CORNERS[0], 2)
    for i in (0, 2, 1, 3):
        walk(rig, view, hand, CORNERS[i], 1.2)
    assert "no vale" in view.title.text() and "cruzadas" in view.text.text()
    assert window.settings.calibration is None
    view.again.click()
    assert "1 de 4" in view.title.text() and rig.loop.state is ControlState.CALIBRATING
    window.refresh()
    assert not window.calibrate.isEnabled()  # una sola a la vez
    view.close()
    window.refresh()
    assert window.calibrate.isEnabled()


def test_repetir_usa_el_tamano_de_imagen_de_ahora(bench, hand) -> None:
    """La cámara puede haber vuelto con otra resolución. @spec REQ-09"""
    rig, window = bench
    window.calibrate.click()
    view = window.calibration
    view._size = (1, 1)
    view.again.click()
    assert view._size == (32, 32)
    view.close()


@pytest.mark.parametrize(("camera", "size", "valid"), [("0", (32, 32), True), ("0", (64, 32), False), ("1", (32, 32), False)])
def test_la_calibracion_solo_vale_para_su_camara(qt, camera, size, valid) -> None:
    """@spec REQ-09"""
    rig = Rig()
    zone = ActiveZone(ImagePoint(0.4, 0.4), 0.3, 0.3)
    window = MainWindow(rig.loop, "", Settings(zone, calibration=CalibrationProfile(CORNERS, camera, size)), "0")
    assert rig.loop._controller.mapper == ZoneMapper(zone, True) and window.notice.text() == ""
    rig.run(n=3)
    window.refresh()
    assert isinstance(rig.loop._controller.mapper, HomographyMapper) is valid
    assert (window.notice.text() == OTHER_CAMERA) is not valid


def test_ni_el_dialogo_ni_la_calibracion_recortan_nada(bench, dialog) -> None:
    """@spec RNF-12"""
    QApplication.processEvents()
    for control in dialog.findChildren(QComboBox):
        assert control.height() >= max(24, control.minimumSizeHint().height()) and control.accessibleName()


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
            window.size_slider.setValue(30)
            window.mirror.setChecked(False)
            window._set_bindings({Finger.PINKY: A.LEFT_CLICK})
            assert store.saves == 0  # aún esperando por si hay más cambios
        else:
            assert window.size_slider.value() == 30 and not window.mirror.isChecked()
            assert window.glove.accessibleDescription() == "Meñique: clic izquierdo"
        application.close()
    assert store.saves == 1


def test_un_guardado_que_falla_se_reintenta_al_cerrar(qt, monkeypatch) -> None:
    """@spec REQ-13"""
    hotkey = win.GlobalHotkey
    monkeypatch.setattr(app_module, "GlobalHotkey", lambda pressed: hotkey(pressed, 0x85))
    rig, store = Rig(), MemoryStore()
    application = app_module.SrClickerApp(rig.source, rig.tracker, rig.pointer, SCREEN, store)
    store.broken = True
    application.window.mirror.setChecked(False)
    application._save()
    rig.run(n=3)
    application.window.refresh()
    assert application.window.notice.text() == "no se puede guardar"
    store.broken = False
    application.close()
    assert store.settings.mirror is False and application.window.unsaved == ""


# --- Gestos de la mano entera ---


def test_apagar_y_encender_los_gestos(bench, dialog, closed) -> None:
    """@spec REQ-19, REQ-20"""
    rig, window = bench
    assert dialog.scroll.isChecked() and dialog.task_view.isChecked()
    dialog.scroll.click()
    dialog.task_view.click()
    assert not window.settings.scroll and not window.settings.task_view
    rig.loop.toggle()
    rig.run(closed(0.5), 10)
    window.refresh()
    assert "Desplazando" not in window.state.text()
    dialog.reset.click()
    assert window.settings.scroll and window.settings.task_view
    rig.run(closed(0.5), 10)
    window.refresh()
    assert "Desplazando" in window.state.text()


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
