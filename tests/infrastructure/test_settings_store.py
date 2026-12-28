# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ajustes en disco, siempre en una carpeta temporal. @spec REQ-13"""

from __future__ import annotations

import json

import pytest

from sr_clicker.application.settings import Appearance, CalibrationProfile, Settings
from sr_clicker.domain.geometry import ActiveZone, ImagePoint
from sr_clicker.domain.gestures import Finger, FingerAction
from sr_clicker.domain.result import Err, Ok
from sr_clicker.infrastructure.settings_store import JsonSettingsStore

CORNERS = (ImagePoint(0.7, 0.3), ImagePoint(0.3, 0.3), ImagePoint(0.3, 0.7), ImagePoint(0.7, 0.7))
MINE = Settings(
    ActiveZone(ImagePoint(0.4, 0.6), 0.3, 0.35),
    False,
    False,
    {Finger.THUMB: None, Finger.MIDDLE: FingerAction.DOUBLE_CLICK, Finger.PINKY: FingerAction.LEFT_CLICK},
    CalibrationProfile(CORNERS, "0", (1280, 720)),
    scroll=False,
    task_view=False,
    appearance=Appearance.DARK,
    camera="Iriun Webcam",
    scroll_inverted=True,
)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "SR Clicker" / "ajustes.json"


@pytest.mark.parametrize("settings", [Settings(), MINE])
def test_lo_guardado_vuelve_igual(path, settings) -> None:
    assert isinstance(JsonSettingsStore(path).save(settings), Ok)
    assert JsonSettingsStore(path).load() == settings
    assert [p.name for p in path.parent.iterdir()] == ["ajustes.json"]


@pytest.mark.parametrize("content", [None, b"", b"{", b"[]", b"3", b"null", b"\xff\xfe\x00", b'{"zona": 3}'])
def test_un_fichero_danado_no_impide_arrancar(path, content) -> None:
    if content is not None:
        path.parent.mkdir()
        path.write_bytes(content)
    assert JsonSettingsStore(path).load() == Settings()


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("zona", {"x": 0.1, "y": 0.5, "ancho": 0.9, "alto": 0.9}),
        ("zona", {"x": float("nan"), "y": 0.5, "ancho": 0.5, "alto": 0.5}),
        ("espejo", "sí"),
        ("clics", 1),
        ("desplazar", 0),
        ("vista_tareas", "no"),
        ("tema", "FUCSIA"),
        ("camara", 3),
        ("desplazar_invertido", "sí"),
        ("tema", ["DARK"]),
        ("dedos", {"THUMB": "VOLAR"}),
        ("dedos", [1]),
        ("calibracion", {"esquinas": [[0, 0]] * 4, "camara": "0", "imagen": [1, 1]}),
        ("calibracion", {"esquinas": [[0.1, 0.1]], "camara": "0", "imagen": [1, 1]}),
        ("calibracion", {"esquinas": 7}),
    ],
)
def test_un_ajuste_estropeado_no_arrastra_a_los_demas(path, key, bad) -> None:
    store = JsonSettingsStore(path)
    store.save(MINE)
    raw = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(raw | {key: bad}), encoding="utf-8")
    field = {
        "zona": "zone", "espejo": "mirror", "clics": "clicks", "dedos": "bindings",
        "calibracion": "calibration", "desplazar": "scroll", "vista_tareas": "task_view", "tema": "appearance", "camara": "camera",
        "desplazar_invertido": "scroll_inverted",
    }  # fmt: skip
    loaded, usual = store.load(), Settings()
    for name in field.values():
        assert getattr(loaded, name) == getattr(usual if name == field[key] else MINE, name)


def test_lo_que_no_se_pudo_leer_se_aparta_en_vez_de_pisarlo(path) -> None:
    path.parent.mkdir()
    path.write_bytes(b"{ a medias")
    store = JsonSettingsStore(path)
    store.load()
    store.save(MINE)
    store.save(MINE)
    assert store.load() == MINE
    assert path.with_suffix(".anterior.json").read_bytes() == b"{ a medias"


def test_si_no_se_puede_escribir_lo_dice_y_conserva_lo_anterior(path) -> None:
    store = JsonSettingsStore(path)
    store.save(MINE)
    path.with_suffix(".tmp").mkdir()  # ocupa el sitio del borrador
    assert isinstance(store.save(Settings()), Err)
    assert store.load() == MINE
