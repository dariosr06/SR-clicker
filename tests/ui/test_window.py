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
from types import SimpleNamespace

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest  # noqa: E402
from fakes import SCREEN, FakePointer, FakeSource, FakeTracker, MemoryStore, Rig  # noqa: E402
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QLabel, QSlider  # noqa: E402

from sr_clicker.application import control_loop as cl  # noqa: E402
from sr_clicker.application.settings import Appearance  # noqa: E402
from sr_clicker.domain.control import ControlState  # noqa: E402
from sr_clicker.domain.geometry import ActiveZone, ImagePoint  # noqa: E402
from sr_clicker.domain.gestures import Finger  # noqa: E402
from sr_clicker.domain.hand import Handedness  # noqa: E402
from sr_clicker.infrastructure import windows_input as win  # noqa: E402
from sr_clicker.ui import app as app_module  # noqa: E402
from sr_clicker.ui import theme  # noqa: E402
from sr_clicker.ui.hand_art import Pose  # noqa: E402
from sr_clicker.ui.main_window import MainWindow  # noqa: E402
from sr_clicker.ui.preview import PreviewView  # noqa: E402
from sr_clicker.ui.tray import Tray  # noqa: E402
from sr_clicker.ui.widgets import HandPicture  # noqa: E402

S = ControlState


def contrast(a: str, b: str) -> float:
    """Contraste de WCAG 2.2."""

    def light(color: str) -> float:
        channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("p", [theme.LIGHT, theme.DARK], ids=lambda p: p.name)
def test_colores_con_contraste_suficiente(p) -> None:
    """Texto 4,5:1 y controles 3:1, en los dos temas. @spec REQ-21, RNF-12"""
    for back in (p.ground, p.surface, p.soft):
        assert all(contrast(text, back) >= 4.5 for text in (p.text, p.muted, p.error))
        assert contrast(p.line, back) >= 3 and contrast(p.accent, back) >= 3
    assert contrast(p.on_accent, p.accent) >= 4.5 and contrast(p.on_accent, p.accent_over) >= 4.5
    assert contrast(p.text, p.stage) >= 4.5
    assert contrast(theme.BONE, theme.INK) >= 4.5 and contrast(theme.LIVE, theme.INK) >= 4.5  # sobre la cámara


def test_cada_estado_tiene_texto_e_icono_propios(qt) -> None:
    """No basta el color. @spec REQ-10"""
    assert set(theme.LOOKS) == set(ControlState)
    assert len({look.name for look in theme.LOOKS.values()}) == len(ControlState)
    assert not theme.state_icon(S.TRACKING).isNull()


def test_el_boton_activa_y_pausa_y_la_ventana_lo_cuenta(bench, hand) -> None:
    """@spec REQ-06, REQ-10"""
    rig, window = bench
    assert "pausa" in window.stage.state.text() and window.stage.toggle.text() == "Activar"
    QTest.mouseClick(window.stage.toggle, Qt.MouseButton.LeftButton)
    rig.run(hand(), 10)
    window.refresh()
    assert window.stage.state.text() == "Controlando el puntero" and window.stage.toggle.text() == "Pausar"
    assert "derecha" in window.options.numbers.text()
    QTest.mouseClick(window.stage.toggle, Qt.MouseButton.LeftButton)
    assert rig.loop.state is S.PAUSED


def test_un_error_explica_que_hacer_y_no_deja_activar(bench) -> None:
    """@spec REQ-01, REQ-10"""
    rig, window = bench
    rig.source.frozen = True
    rig.run(n=20)
    window.refresh()
    assert window.stage.notice.text() == cl.FROZEN and not window.stage.toggle.isEnabled()
    assert window.options.numbers.text() == ""


def test_sin_tecla_de_pausa_lo_dice_y_no_deja_activar(qt) -> None:
    """@spec REQ-06"""
    rig = Rig(hotkey=False)
    window = MainWindow(rig.loop, win.HOTKEY_TAKEN)
    rig.run(n=3)
    window.refresh()
    assert window.stage.notice.text() == win.HOTKEY_TAKEN and not window.stage.toggle.isEnabled()


def test_dedo_bloqueado_avisa(bench, hand) -> None:
    """@spec REQ-15"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(thumb=0.9), 10)
    window.refresh()
    assert "Baja el pulgar" in window.stage.notice.text()


def zone_of(rig) -> ActiveZone:
    return rig.loop._controller.mapper.zone


@pytest.mark.parametrize("mirror", [True, False])
def test_arrastrar_la_zona_la_mueve_hacia_donde_va_el_raton(bench, mirror) -> None:
    """@spec REQ-08"""
    rig, window = bench
    window.options.mirror.setChecked(mirror)
    view = window.stage.preview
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
    view = window.stage.preview
    x = view.zone_rect().x()
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert view.zone_rect().x() > x
    QTest.keyClick(view, Qt.Key.Key_Plus)
    assert zone_of(rig).width == pytest.approx(0.55)
    window.zone.size_slider.setValue(30)
    assert zone_of(rig).width == zone_of(rig).height == pytest.approx(0.3)
    window.zone.x_slider.setValue(window.zone.x_slider.maximum())
    assert zone_of(rig).center.x == pytest.approx(0.15)  # en espejo, su derecha
    window.zone.size_slider.setValue(90)  # crece y se recoloca para caber
    assert zone_of(rig).center.x == pytest.approx(0.45)
    assert window.zone.x_slider.value() == 55


@pytest.mark.parametrize("how", ["vista", "deslizador"])
def test_arrastrar_la_zona_no_mueve_el_puntero_hasta_soltar(bench, how) -> None:
    """Con el propio dedo, la zona movería el puntero y el puntero la zona. @spec REQ-08"""
    rig, window = bench
    before = zone_of(rig)
    if how == "vista":
        view, start = window.stage.preview, window.stage.preview.zone_rect().center().toPoint()
        QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=start)
        QTest.mouseMove(view, start + QPoint(50, 0))
        assert zone_of(rig) == before != view.zone
        QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=start + QPoint(50, 0))
    else:
        window.zone.x_slider.setSliderDown(True)
        window.zone.x_slider.setValue(60)
        assert zone_of(rig) == before != window.stage.preview.zone
        window.zone.x_slider.setSliderDown(False)
    assert zone_of(rig) == window.stage.preview.zone != before


def test_un_deslizador_no_toca_lo_de_los_otros(bench) -> None:
    """@spec REQ-08"""
    rig, window = bench
    window._set_zone(ActiveZone(ImagePoint(0.3549, 0.5), 0.4037, 0.4037))
    window.zone.y_slider.setValue(60)
    assert zone_of(rig) == ActiveZone(ImagePoint(0.3549, 0.6), 0.4037, 0.4037)


def test_pausar_justo_tras_pararse_solo_no_activa(bench, hand) -> None:
    """@spec REQ-06"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(), 10)
    window.refresh()
    rig.tracker.rejects = True
    rig.run(hand())
    QTest.mouseClick(window.stage.toggle, Qt.MouseButton.LeftButton)  # el botón aún dice «Pausar»
    assert rig.loop.state is S.PAUSED


@pytest.mark.parametrize("moved", [False, True])
def test_el_foco_vuelve_al_boton_cuando_vuelve_la_camara(bench, moved) -> None:
    """@spec RNF-12"""
    rig, window = bench
    window.activateWindow()
    window.stage.open_panel("Zona")
    window.stage.toggle.setFocus()
    rig.source.frozen = True
    rig.run(n=20)
    window.refresh()
    assert window.focusWidget() is not window.stage.toggle
    if moved:
        window.zone.y_slider.setFocus()
    rig.source.frozen = False
    rig.run(n=15)
    window.refresh()
    assert window.focusWidget() is (window.zone.y_slider if moved else window.stage.toggle)


def test_quitar_el_espejo_no_mueve_la_zona_de_la_imagen(bench) -> None:
    """La cámara puede venir ya invertida: solo cambia cómo se ve. @spec REQ-08"""
    rig, window = bench
    window._set_zone(ActiveZone(ImagePoint(0.3, 0.5), 0.4, 0.4))
    window.options.mirror.setChecked(False)
    assert zone_of(rig).center == ImagePoint(0.3, 0.5) and rig.loop._controller.mapper.mirror is False
    assert window.zone.x_slider.value() == 30


def every_view(window):
    """Cada cosa que se puede tener delante, ya colocada."""
    shows = [lambda n=n: window.stage.open_panel(n) for n in window.stage.openers]
    for show in (*shows, window._open_help, lambda: window.pages.setCurrentWidget(window.start_view)):
        show()
        QApplication.processEvents()
        kinds = (QAbstractButton, QSlider, QComboBox, PreviewView)
        yield [w for kind in kinds for w in window.findChildren(kind) if w.isVisible()]


def test_todo_llega_con_el_tabulador_y_tiene_nombre(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    for controls in every_view(window):
        assert controls and all((c.accessibleName() or c.text()) for c in controls)
        seen, widget = set(), controls[0]
        for _ in range(120):
            seen.add(widget)
            widget = widget.nextInFocusChain()
        assert set(controls) <= seen
        assert all(min(c.width(), c.height()) >= 24 for c in controls)  # WCAG 2.5.8


def test_nada_se_recorta_con_la_ventana_al_minimo(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.resize(window.minimumSizeHint())
    for controls in every_view(window):
        for control in controls:
            assert control.height() >= control.minimumSizeHint().height(), control.accessibleName()
        for label in window.findChildren(QLabel):
            needed = label.heightForWidth(label.width()) if label.wordWrap() else label.sizeHint().height()
            fits = label.height() >= needed and (label.wordWrap() or label.width() >= label.sizeHint().width())
            assert not label.isVisible() or fits, label.text()


def test_la_imagen_se_pinta_en_espejo_y_sin_deformar(bench) -> None:
    """@spec REQ-10"""
    rig, window = bench
    window.stage.preview.resize(600, 600)
    image = window.stage.preview.grab().toImage()
    assert image.width() == 600
    area = window.stage.preview._area()
    assert area.width() == pytest.approx(area.height())  # la cámara falsa es cuadrada
    corner = window.stage.preview.to_view(ImagePoint(0, 0))
    assert corner.x() == pytest.approx(area.right(), abs=1)


# --- La mano ---


def acting(window) -> list[Finger]:
    window.refresh()
    return window.stage.preview._acting(window.stage.preview._snapshot)


def test_se_resalta_el_dedo_que_hace_clic(bench, hand) -> None:
    """@spec REQ-10, REQ-18"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(), 10)
    assert acting(window) == []
    before = window.stage.preview.grab().toImage()
    rig.run(hand(thumb=0.9), 5)
    assert acting(window) == [Finger.THUMB]
    assert window.stage.preview.grab().toImage() != before  # la mano falsa no mueve los puntos
    window.gestures.clicks.setChecked(False)
    assert acting(window) == []
    assert window.stage.openers["Gestos"].accessibleDescription() == "Ningún dedo hace clic."


def test_no_anuncia_clics_que_no_va_a_hacer(bench, hand) -> None:
    """@spec REQ-10, REQ-15"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(hand(thumb=0.9), 10)
    assert "Baja el pulgar" in (window.refresh() or window.stage.notice.text()) and acting(window) == []
    rig.run(hand(), 10)
    rig.run(hand(thumb=0.9, middle=170, ring=170), 10)  # la mano abierta no señala
    assert acting(window) == []


def test_el_gesto_de_rock_no_se_ensena_como_un_clic(bench, hand) -> None:
    """@spec REQ-20"""
    rig, window = bench
    rig.loop.toggle()
    rig.run(dataclasses.replace(hand(), handedness=Handedness.LEFT), 30)  # la palma
    rig.run(dataclasses.replace(hand(pinky=1.7), handedness=Handedness.LEFT), 5)
    assert acting(window) == [Finger.PINKY]
    back = dataclasses.replace(hand(pinky=1.7), handedness=Handedness.LEFT)
    rig.run(dataclasses.replace(back, world=tuple(dataclasses.replace(p, x=-p.x) for p in back.world)), 5)
    assert acting(window) == []


@pytest.mark.parametrize("pose", list(Pose), ids=lambda pose: pose.name)
def test_cada_postura_tiene_su_dibujo(qt, pose) -> None:
    picture = HandPicture(pose)
    skin = picture.grab().toImage()
    assert skin.pixelColor(26, 40).name() != skin.pixelColor(0, 0).name()


def test_sin_camara_no_dice_que_la_esta_abriendo(bench) -> None:
    """@spec REQ-01, REQ-10"""
    rig, window = bench
    rig.source.available = False
    window._set_camera("Otra & más")
    window.refresh()
    opening = window.stage.preview.waiting()
    rig.run(n=2)
    window.refresh()
    assert opening == "Abriendo la cámara…" and window.stage.preview.waiting() == "Sin imagen"


# --- El panel ---


def spin(window, widget, notches: int) -> None:
    """La rueda sobre ese control, por la ventana, como la manda Windows o el puño."""
    window.stage.panel._pages[window.stage.panel.title.text()].ensureWidgetVisible(widget)
    QApplication.processEvents()
    place = QPointF(widget.mapTo(window, widget.rect().center()))
    QTest.wheelEvent(window.windowHandle(), place, QPoint(0, notches * 120))
    QApplication.processEvents()


def test_la_rueda_mueve_el_panel_y_no_cambia_lo_elegido(bench) -> None:
    """Con el puño se gira la rueda sobre lo que haya debajo. @spec REQ-18, REQ-19"""
    _rig, window = bench
    window.resize(780, 520)
    before = window.settings
    for name, controls in (
        ("Gestos", window.gestures.choices.values()),
        ("Zona", (window.zone.size_slider, window.zone.x_slider, window.zone.y_slider)),
        ("Ajustes", (window.options.camera,)),
    ):
        window.stage.open_panel(name)
        QApplication.processEvents()
        for control in controls:
            spin(window, control, -2)
            spin(window, control, 1)
    assert window.settings == before
    window.stage.open_panel("Gestos")
    QApplication.processEvents()
    bar = window.stage.panel._pages["Gestos"].verticalScrollBar()
    bar.setValue(0)
    spin(window, window.gestures.choices[Finger.THUMB], -1)
    assert bar.value() > 0


def test_un_doble_clic_no_abre_y_cierra_el_panel(bench) -> None:
    """Un dedo puede hacer doble clic. @spec REQ-18"""
    _rig, window = bench
    window.resize(780, 520)  # así la barra no se aparta y el segundo cae en el mismo botón
    QApplication.processEvents()
    opener = window.stage.openers["Zona"]
    QTest.qWait(QApplication.doubleClickInterval() + 50)
    place = opener.mapTo(window, opener.rect().center())
    QTest.mouseDClick(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, place)
    QApplication.processEvents()
    assert window.stage.panel.isVisible()


def test_el_panel_se_abre_se_cambia_y_se_cierra(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    stage = window.stage
    window.activateWindow()
    QTest.mouseClick(stage.openers["Zona"], Qt.MouseButton.LeftButton)
    assert stage.panel.isVisible() and window.zone.isVisible() and not window.gestures.isVisible()
    QTest.mouseClick(stage.openers["Ajustes"], Qt.MouseButton.LeftButton)
    assert [n for n, opener in stage.openers.items() if opener.isChecked()] == ["Ajustes"]
    window.options.mirror.setFocus()
    QTest.keyClick(window.options.mirror, Qt.Key.Key_Escape)
    assert not stage.panel.isVisible() and window.focusWidget() is stage.openers["Ajustes"]
    QTest.mouseClick(stage.openers["Zona"], Qt.MouseButton.LeftButton)
    QTest.mouseClick(stage.openers["Zona"], Qt.MouseButton.LeftButton)  # el mismo botón lo cierra
    assert not stage.panel.isVisible()


@pytest.mark.parametrize("size", [(780, 520), (1216, 684), (1900, 1000)])
@pytest.mark.parametrize("name", ["Gestos", "Zona", "Ajustes"])
def test_ni_la_barra_ni_el_panel_se_pisan_ni_se_salen(bench, size, name) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.resize(*size)
    window.stage.open_panel(name)
    QApplication.processEvents()
    bar, panel, whole = window.stage.bar.visible_rect(), window.stage.panel.visible_rect(), window.stage.rect()
    assert whole.contains(bar) and whole.contains(panel) and not bar.intersects(panel)


def test_un_aviso_largo_cabe_en_la_barra(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.unsaved = "Un aviso que no cabe en una sola línea porque explica qué ha pasado y qué se puede hacer. " * 2
    window.refresh()
    QApplication.processEvents()
    notice = window.stage.notice
    assert notice.height() >= notice.heightForWidth(notice.width())
    assert window.stage.rect().contains(window.stage.bar.visible_rect())


def test_el_foco_del_teclado_se_ve_en_el_boton_relleno(bench) -> None:
    """@spec RNF-12"""
    _rig, window = bench
    window.activateWindow()
    QApplication.processEvents()
    window.stage.openers["Zona"].setFocus()
    plain = window.stage.toggle.grab().toImage()
    window.stage.toggle.setFocus(Qt.FocusReason.TabFocusReason)
    ring = window.stage.toggle.grab().toImage()
    middle = ring.width() // 4
    assert plain.pixelColor(middle, 3) != ring.pixelColor(middle, 3)
    colors = [ring.pixelColor(middle, 3).name(), ring.pixelColor(middle, 7).name()]
    assert contrast(*colors) >= 3


# --- El tema ---


def test_elegir_tema_cambia_la_ventana_y_se_guarda(bench) -> None:
    """@spec REQ-13, REQ-21"""
    _rig, window = bench
    assert window.options.themes[Appearance.SYSTEM].isChecked()
    changes = []
    window.settings_changed.connect(changes.append)
    for appearance, p in ((Appearance.LIGHT, theme.LIGHT), (Appearance.DARK, theme.DARK)):
        window.options.themes[appearance].click()
        assert theme.palette() is p and p.ground in QApplication.instance().styleSheet()
        assert changes[-1].appearance is appearance
        assert [a for a, button in window.options.themes.items() if button.isChecked()] == [appearance]


def test_con_el_del_pc_sigue_a_windows(qt, monkeypatch) -> None:
    """@spec REQ-21"""
    scheme = [Qt.ColorScheme.Light]
    hints = SimpleNamespace(colorScheme=lambda: scheme[0], setColorScheme=lambda _s: None)
    monkeypatch.setattr(theme, "QGuiApplication", SimpleNamespace(styleHints=lambda: hints))
    theme.set_appearance(Appearance.SYSTEM)
    assert theme.palette() is theme.LIGHT
    scheme[0] = Qt.ColorScheme.Dark
    qt.styleHints().colorSchemeChanged.emit(scheme[0])  # Windows avisa
    assert theme.palette() is theme.DARK
    theme.set_appearance(Appearance.LIGHT)
    qt.styleHints().colorSchemeChanged.emit(scheme[0])
    assert theme.palette() is theme.LIGHT  # elegido a mano, no le hace caso
    monkeypatch.undo()
    theme.set_appearance(Appearance.DARK)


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
    application = app_module.SrClickerApp(SlowSource(time.perf_counter), tracker, pointer, SCREEN, MemoryStore(), lambda: ("Cámara",))
    application.show()
    application.window.start_view.begin.click()
    assert application.window.started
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
    before = application.loop._source.closed
    application.window.close()
    assert application.loop._source.closed == before + 1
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


def test_abrirla_otra_vez_no_encoge_la_ventana_maximizada(bench) -> None:
    """@spec REQ-24"""
    _rig, window = bench
    window.showMaximized()
    window.bring_back()
    assert window.isMaximized()
    window.showMinimized()
    window.bring_back()
    assert not window.isMinimized()
