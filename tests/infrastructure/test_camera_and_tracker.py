# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Cámara y modelo. No enciende ninguna cámara."""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace as N

import cv2
import numpy as np
import pytest

from sr_clicker.application.ports import Frame
from sr_clicker.domain.hand import Handedness
from sr_clicker.domain.result import Err, Ok
from sr_clicker.infrastructure import camera as cam
from sr_clicker.infrastructure.camera_names import camera_names, tell_apart
from sr_clicker.infrastructure import hand_tracker as ht

ROOT = Path(__file__).resolve().parent.parent.parent
MODEL = ROOT / "models" / "hand_landmarker.task"
PHOTO = ROOT / "data" / "pointing_up.jpg"
BLACK = np.zeros((720, 1280, 3), np.uint8)
L, R = Handedness.LEFT, Handedness.RIGHT


class FakeCapture:
    def __init__(self, opened: bool, images: list) -> None:
        self.opened, self.images, self.released = opened, images, False
        self.settings: dict[int, float] = {}

    def isOpened(self) -> bool:  # noqa: N802
        return self.opened

    def set(self, prop: int, value: float) -> bool:
        self.settings[prop] = value
        return True

    def read(self):
        return (True, self.images.pop(0)) if self.images else (False, None)

    def release(self) -> None:
        self.released = True


def test_abre_la_camara_por_su_nombre_aunque_cambie_de_numero(monkeypatch) -> None:
    """@spec REQ-22"""
    opened, plugged = [], ["Iriun", "Portátil"]
    monkeypatch.setattr(cam.cv2, "VideoCapture", lambda index, _backend: opened.append(index) or FakeCapture(True, []))
    camera = cam.OpenCvCamera(names=lambda: tuple(plugged))
    camera.open()  # sin elegir, la primera
    camera.choose("Portátil")
    camera.open()
    plugged.insert(0, "Nueva")
    camera.open()
    assert opened == [0, 1, 2]
    plugged.remove("Portátil")
    assert camera.open().message == cam.NOT_THERE.format("Portátil") and len(opened) == 3


def test_nombres_de_camaras_iguales() -> None:
    assert tell_apart(["Web", "Iriun", "Web", "Web"]) == ("Web", "Iriun", "Web (2)", "Web (3)")


def test_lee_los_nombres_de_windows_muchas_veces() -> None:
    """De verdad, sin encender ninguna; repetido, por si se libera mal la memoria. @spec REQ-22"""
    first = camera_names()
    assert all(isinstance(name, str) and name for name in first)
    assert all(camera_names() == first for _ in range(5))


def test_camara_abre_lee_avisa_y_se_puede_reabrir(monkeypatch) -> None:
    """@spec REQ-01"""
    captures = [FakeCapture(True, [BLACK]), FakeCapture(True, [BLACK])]
    first = captures[0]
    monkeypatch.setattr(cam.cv2, "VideoCapture", lambda *_: captures.pop(0))
    camera = cam.OpenCvCamera(names=tuple)
    assert isinstance(camera.next_frame(), Err)  # sin abrir
    assert isinstance(camera.open(), Ok)
    assert first.settings[cv2.CAP_PROP_FRAME_WIDTH] == 1280
    assert isinstance(camera.next_frame(), Ok)
    assert camera.next_frame().message == cam.NO_IMAGE
    assert isinstance(camera.open(), Ok)
    assert first.released
    assert isinstance(camera.next_frame(), Ok)


@pytest.mark.parametrize(("denied", "message"), [(True, cam.DENIED), (False, cam.CANNOT_OPEN)])
def test_si_no_abre_dice_por_que(monkeypatch, denied, message) -> None:
    """@spec REQ-01"""
    monkeypatch.setattr(cam.cv2, "VideoCapture", lambda *_: FakeCapture(False, []))
    monkeypatch.setattr(cam, "camera_denied", lambda: denied)
    assert cam.OpenCvCamera(names=tuple).open().message == message


def found(*hands: tuple[str, float, float]):
    """Respuesta de MediaPipe con esas manos: lado, confianza y dónde está la punta del índice."""
    return N(
        hand_landmarks=[[N(x=x, y=0.5, z=0)] * 21 for _, _, x in hands],
        hand_world_landmarks=[[N(x=0.0, y=0.0, z=0.0)] * 21 for _ in hands],
        handedness=[[N(category_name=side, score=score)] for side, score, _ in hands],
    )


@pytest.mark.parametrize(
    ("hands", "preferred", "x"),
    [
        ([], None, None),
        ([("Left", 0.9, 0.1)], None, 0.1),
        ([("Left", 0.9, 0.1), ("Right", 0.8, 0.9)], R, 0.9),
        ([("Right", 0.8, 0.9), ("Left", 0.9, 0.1)], R, 0.9),
        ([("Left", 0.9, 0.1)], R, None),  # no salta a la otra
        ([("Right", 0.6, 0.2), ("Right", 0.9, 0.7)], R, 0.7),
    ],
)
def test_mano_preferente(hands, preferred, x) -> None:
    """@spec REQ-14"""
    chosen = ht.choose_hand(found(*hands), preferred)
    assert (chosen.index_tip().x if chosen else None) == x


def test_modelo_que_falta_o_esta_roto_se_explica(tmp_path) -> None:
    """@spec REQ-02"""
    broken = tmp_path / "modelo.task"
    broken.write_bytes(b"esto no es un modelo")
    assert ht.MediaPipeHandTracker(tmp_path / "nada").start(print).message == ht.NO_MODEL
    assert ht.MediaPipeHandTracker(broken).start(print).message == ht.BAD_MODEL


@pytest.mark.skipif(not (MODEL.exists() and PHOTO.exists()), reason="faltan foto o modelo")
@pytest.mark.parametrize("preferred", [None, R, L])
def test_modelo_real_encuentra_la_mano_y_devuelve_su_instante(preferred) -> None:
    """La foto es de una mano sola: con la otra como preferente no hay mano. @spec REQ-02, REQ-14"""
    answers = []
    tracker = ht.MediaPipeHandTracker(MODEL, preferred)
    assert isinstance(tracker.start(lambda h, t: answers.append((h, t))), Ok)
    photo = cv2.imread(str(PHOTO))
    sent = []
    for _ in range(12):
        frame = Frame(photo, time.perf_counter())
        sent.append(frame.captured_at)
        assert isinstance(tracker.submit(frame), Ok)
        time.sleep(0.04)
    time.sleep(0.2)
    tracker.stop()
    assert len(answers) >= 6
    assert all(t in sent for _, t in answers)
    sides = {h.handedness if h else None for h, _ in answers}
    assert len(sides) == 1
    if preferred is not None:
        assert sides <= {preferred, None}
