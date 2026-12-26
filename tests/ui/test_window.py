# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""La ventana y la bandeja, sin pantalla, cámara ni ratón. @spec REQ-08, REQ-10, RNF-12"""

from __future__ import annotations

import dataclasses
import os
import threading
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest  # noqa: E402
from fakes import SCREEN, FakePointer, FakeSource, FakeTracker, Rig  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QApplication, QSlider  # noqa: E402

from sr_clicker.application import control_loop as cl  # noqa: E402
from sr_clicker.domain.control import ControlState  # noqa: E402
from sr_clicker.domain.geometry import ActiveZone, ImagePoint  # noqa: E402
from sr_clicker.domain.result import Ok  # noqa: E402
from sr_clicker.infrastructure import windows_input as win  # noqa: E402
from sr_clicker.ui import app as app_module  # noqa: E402
from sr_clicker.ui import theme  # noqa: E402
from sr_clicker.ui.main_window import MainWindow  # noqa: E402
from sr_clicker.ui.tray import Tray  # noqa: E402

S = ControlState


@pytest.fixture(scope="session")
def qt():
    application = QApplication.instance() or QApplication([])
    application.setQuitOnLastWindowClosed(False)
    application.setStyle("Fusion")
    application.setStyleSheet(theme.STYLE)
    return application


@pytest.fixture
def bench(qt):
    """Ventana sobre un bucle que avanza a mano."""
    rig = Rig()
    window = MainWindow(rig.loop)
    window._timer.stop()
    window.show()
    rig.run(n=3)
    window.refresh()
    yield rig, window
    window.hide()
    window.deleteLater()


def contrast(a: str, b: str) -> float:
    """Contraste de WCAG 2.2."""

    def light(color: str) -> float:
        channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_colores_con_contraste_suficiente() -> None:
    """Texto 4,5:1 y bordes 3:1. @spec RNF-12"""
    texts = [theme.ON_SURFACE, theme.ON_NEUTRAL, *(look.color for look in theme.LOOKS.values())]
    for back in (theme.NEUTRAL, theme.SURFACE):
        assert all(contrast(text, back) >= 4.5 for text in texts)
        assert contrast(theme.OUTLINE, back) >= 3 and contrast(theme.ACCENT, back) >= 3
    assert contrast(theme.NEUTRAL, theme.ACCENT) >= 4.5  # texto del botón principal


def test_cada_estado_tiene_texto_e_icono_propios(qt) -> None:
    """No basta el color. @spec REQ-10"""
    assert set(theme.LOOKS) == set(ControlState)
    assert len({look.text for look in theme.LOOKS.values()}) == len(ControlState)
    assert not theme.state_icon(S.TRACKING).isNull()


def test_el_boton_activa_y_pausa_y_la_ventana_lo_cuenta(bench, hand) -> None:
    """@spec REQ-06, REQ-10"""
    rig, window = bench
    assert "pausa" in window.state.text() and window.toggle.text() == "Activar (F8)"
    QTest.mouseClick(window.toggle, Qt.MouseButton.LeftButton)
    rig.run(hand(), 10)
    window.refresh()
    assert window.state.text() == "Controlando el puntero." and window.toggle.text() == "Pausar (F8)"
    assert "derecha" in window.numbers.text()
    QTest.mouseClick(window.toggle, Qt.MouseButton.LeftButton)
    assert rig.loop.state is S.PAUSED


def test_un_error_explica_que_hacer_y_no_deja_activar(bench) -> None:
    """@spec REQ-01, REQ-10"""
    rig, window = bench
    rig.source.frozen = True
    rig.run(n=20)
    window.refresh()
    assert window.notice.text() == cl.FROZEN and not window.toggle.isEnabled()
    assert window.numbers.text() == ""


def test_sin_tecla_de_pausa_lo_dice_y_no_deja_activar(qt) -> None:
    """@spec REQ-06"""
    rig = Rig(hotkey=False)
    window = MainWindow(rig.loop, win.HOTKEY_TAKEN)
    rig.run(n=3)
    window.refresh()
    assert window.notice.text() == win.HOTKEY_TAKEN and not window.toggle.isEnabled()


def test_dedo_bloqueado_avisa(bench, hand) -> None:
    """@spec REQ-15"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(thumb=0.9), 10)
    window.refresh()
    assert "Baja el pulgar" in window.notice.text()


def zone_of(rig) -> ActiveZone:
    return rig.loop._controller.mapper.zone


@pytest.mark.parametrize("mirror", [True, False])
def test_arrastrar_la_zona_la_mueve_hacia_donde_va_el_raton(bench, mirror) -> None:
    """@spec REQ-08"""
    rig, window = bench
    window.mirror.setChecked(mirror)
    view = window.preview
    before = view.zone_rect()
    start = before.center().toPoint()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(view, start + QPoint(60, 20))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=start + QPoint(60, 20))
    after = view.zone_rect()
    assert after.x() - before.x() == pytest.approx(60, abs=2)
    assert after.y() - before.y() == pytest.approx(20, abs=2)
    assert zone_of(rig) == view.zone
    assert (view.zone.center.x < 0.5) is mirror


def test_la_zona_se_maneja_tambien_con_teclado_y_deslizadores(bench) -> None:
    """Arrastrar no puede ser la única forma (WCAG 2.5.7). @spec REQ-08, RNF-12"""
    rig, window = bench
    view = window.preview
    x = view.zone_rect().x()
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert view.zone_rect().x() > x
    QTest.keyClick(view, Qt.Key.Key_Plus)
    assert zone_of(rig).width == pytest.approx(0.55)
    window.size_slider.setValue(30)
    assert zone_of(rig).width == zone_of(rig).height == pytest.approx(0.3)
    window.x_slider.setValue(window.x_slider.maximum())
    assert zone_of(rig).center.x == pytest.approx(0.15)  # en espejo, su derecha
    window.size_slider.setValue(90)  # crece y se recoloca para caber
    assert zone_of(rig).center.x == pytest.approx(0.45)
    assert window.x_slider.value() == 55


@pytest.mark.parametrize("how", ["vista", "deslizador"])
def test_arrastrar_la_zona_no_mueve_el_puntero_hasta_soltar(bench, how) -> None:
    """Con el propio dedo, la zona movería el puntero y el puntero la zona. @spec REQ-08"""
    rig, window = bench
    before = zone_of(rig)
    if how == "vista":
        view, start = window.preview, window.preview.zone_rect().center().toPoint()
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view, start + QPoint(50, 0))
        assert zone_of(rig) == before != view.zone
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=start + QPoint(50, 0))
    else:
        window.x_slider.setSliderDown(True)
        window.x_slider.setValue(60)
        assert zone_of(rig) == before != window.preview.zone
        window.x_slider.setSliderDown(False)
    assert zone_of(rig) == window.preview.zone != before


def test_un_deslizador_no_toca_lo_de_los_otros(bench) -> None:
    """@spec REQ-08"""
    rig, window = bench
    window._set_zone(ActiveZone(ImagePoint(0.3549, 0.5), 0.4037, 0.4037))
    window.y_slider.setValue(60)
    assert zone_of(rig) == ActiveZone(ImagePoint(0.3549, 0.6), 0.4037, 0.4037)


def test_pausar_justo_tras_pararse_solo_no_activa(bench, hand) -> None:
    """@spec REQ-06"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(), 10)
    window.refresh()
    rig.tracker.rejects = True
    rig.run(hand())
    QTest.mouseClick(window.toggle, Qt.MouseButton.LeftButton)  # el botón aún dice «Pausar»
    assert rig.loop.state is S.PAUSED


@pytest.mark.parametrize("moved", [False, True])
def test_el_foco_vuelve_al_boton_cuando_vuelve_la_camara(bench, moved) -> None:
    """@spec RNF-12"""
    rig, window = bench
    window.activateWindow()
    window.toggle.setFocus()
    rig.source.frozen = True
    rig.run(n=20)
    window.refresh()
    assert window.focusWidget() is not window.toggle
    if moved:
        window.y_slider.setFocus()
    rig.source.frozen = False
    rig.run(n=15)
    window.refresh()
    assert window.focusWidget() is (window.y_slider if moved else window.toggle)


def test_quitar_el_espejo_no_mueve_la_zona_de_la_imagen(bench) -> None:
    """La cámara puede venir ya invertida: solo cambia cómo se ve. @spec REQ-08"""
    rig, window = bench
    window._set_zone(ActiveZone(ImagePoint(0.3, 0.5), 0.4, 0.4))
    window.mirror.setChecked(False)
    assert zone_of(rig).center == ImagePoint(0.3, 0.5) and rig.loop._controller.mapper.mirror is False
    assert window.x_slider.value() == 30


def test_todo_llega_con_el_tabulador_y_tiene_nombre(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    controls = [w for w in window.findChildren(QAbstractButton) + window.findChildren(QSlider)] + [window.preview]
    assert all((c.accessibleName() or c.text()) for c in controls)
    seen, widget = set(), window.toggle
    for _ in range(40):
        seen.add(widget)
        widget = widget.nextInFocusChain()
    assert set(controls) <= seen
    assert all(min(c.width(), c.height()) >= 24 for c in controls)  # WCAG 2.5.8


def test_nada_se_recorta_con_la_ventana_al_minimo(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.resize(window.minimumSizeHint())
    QApplication.processEvents()
    for control in (*window.findChildren(QAbstractButton), *window.findChildren(QSlider)):
        assert control.height() >= control.minimumSizeHint().height(), control.accessibleName()


def test_la_imagen_se_pinta_en_espejo_y_sin_deformar(bench) -> None:
    """@spec REQ-10"""
    rig, window = bench
    window.preview.resize(600, 600)
    image = window.preview.grab().toImage()
    assert image.width() == 600
    area = window.preview._area()
    assert area.width() == pytest.approx(area.height())  # la cámara falsa es cuadrada
    corner = window.preview.to_view(ImagePoint(0, 0))
    assert corner.x() == pytest.approx(area.right(), abs=1)


def test_la_bandeja_sigue_el_estado_y_avisa_si_se_para_sola(bench, hand) -> None:
    """@spec REQ-06, REQ-10"""
    rig, _window = bench
    tray, told = Tray(), []
    tray.tell = lambda title, text: told.append(text)
    tray.show_snapshot(rig.loop.snapshot(), False)
    assert "En pausa" in tray.icon.toolTip() and told == []
    rig.loop.toggle()
    rig.run(hand(), 10)
    tray.show_snapshot(rig.loop.snapshot(), False)
    assert "Controlando" in tray.icon.toolTip() and tray.toggle.text() == "Pausar (F8)"
    rig.source.frozen = True
    rig.run(n=20)
    late = rig.loop.snapshot()
    tray.show_snapshot(dataclasses.replace(late, notice=""), False)  # el motivo llega un poco después
    tray.show_snapshot(late, False)
    tray.show_snapshot(late, False)
    assert told == [cl.FROZEN] and not tray.toggle.isEnabled()


class SlowSource(FakeSource):
    def next_frame(self):
        time.sleep(0.005)
        return super().next_frame()


@pytest.fixture
def running(qt, monkeypatch, hand):
    """La aplicación con sus hilos, y F23 en lugar de F8 para no estorbar."""
    hotkey = win.GlobalHotkey
    monkeypatch.setattr(app_module, "GlobalHotkey", lambda pressed: hotkey(pressed, 0x86))
    tracker, pointer = FakeTracker(), FakePointer()
    tracker.hand = hand()
    application = app_module.SrClickerApp(SlowSource(time.perf_counter), tracker, pointer, SCREEN)
    assert isinstance(application.start(), Ok)
    QTest.qWait(300)
    yield application, pointer
    application.quit()


def press_hotkey(application) -> None:
    win.user32.PostThreadMessageW(application.hotkey._thread_id, win._WM_HOTKEY, 1, 0)


def test_la_tecla_pausa_aunque_la_ventana_este_bloqueada(running) -> None:
    """Este hilo es el de la ventana: mientras duerme, no atiende nada. @spec REQ-06"""
    application, pointer = running
    press_hotkey(application)
    time.sleep(0.3)
    assert application.loop.state is S.TRACKING
    press_hotkey(application)
    time.sleep(0.1)  # el máximo que admite REQ-06
    assert application.loop.state is S.PAUSED
    moves = len(pointer.path)
    time.sleep(0.2)
    assert len(pointer.path) == moves


def test_ocultar_sigue_funcionando_y_cerrar_apaga_la_camara(running) -> None:
    """@spec REQ-06, RNF-08"""
    application, _pointer = running
    application.hide_window()
    assert not application.window.isVisible()
    press_hotkey(application)
    QTest.qWait(400)
    assert application.loop.state is S.TRACKING
    assert "Controlando" in application.tray.icon.toolTip()
    application.show_window()
    assert application.window.isVisible()
    application.window.close()
    assert application.loop._source.closed == 1
    assert application.loop.state is S.PAUSED
    assert not any(t.is_alive() for t in application.loop._threads)
    assert threading.active_count() < 20


def test_minimizada_tambien_avisa_y_cerrar_dos_veces_no_espera_dos(running, monkeypatch) -> None:
    """@spec REQ-10"""
    application, _pointer = running
    told = []
    monkeypatch.setattr(application.tray, "tell", lambda title, text: told.append(text))
    application.loop.toggle()
    QTest.qWait(300)
    application.window.showMinimized()
    application.loop._source.frozen = True
    QTest.qWait(1100)
    assert told == [cl.FROZEN]
    stops = []
    stop = application.loop.stop
    monkeypatch.setattr(application.loop, "stop", lambda: stops.append(1) or stop())
    application.quit()
    application.close()
    assert stops == [1]
