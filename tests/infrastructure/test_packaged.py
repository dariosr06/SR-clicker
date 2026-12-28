# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Rutas del paquete, una sola copia abierta y lo que se declara a la Store. @spec REQ-24"""

from __future__ import annotations

import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from xml.etree import ElementTree

import sr_clicker
from sr_clicker.infrastructure import camera as cam
from sr_clicker.infrastructure import packaged
from sr_clicker.infrastructure.packaged import SingleInstance, resource
from sr_clicker.ui import app as app_module

ROOT = Path(__file__).resolve().parents[2]


def test_los_ficheros_se_buscan_junto_al_programa(monkeypatch, tmp_path) -> None:
    assert resource("models") == ROOT / "models"
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert resource("models", "a.task") == tmp_path / "models" / "a.task"


def two(answer_s: float = 0.2, wait_s: float = 5.0) -> tuple[SingleInstance, SingleInstance]:
    return tuple(SingleInstance("prueba de SR Clicker", answer_s, wait_s) for _ in range(2))


def test_la_segunda_copia_no_arranca_y_avisa_a_la_primera() -> None:
    first, second = two(answer_s=5.0)
    assert first.claim() and not first.called()
    asked = []
    other = threading.Thread(target=lambda: asked.append(second.claim()))
    other.start()
    deadline = time.monotonic() + 3
    while not first.called() and time.monotonic() < deadline:
        time.sleep(0.01)
    other.join(3)
    assert asked == [False]
    assert not first.called()  # una llamada, un aviso
    first.release()
    assert second.claim()  # cerrada la primera, se puede volver a abrir
    second.release()


def test_abrirla_mientras_la_otra_se_cierra_espera_y_arranca() -> None:
    """La que se cierra ya no contesta: tarda en apagar la cámara y el modelo."""
    first, second = two()
    assert first.claim()
    closing = threading.Timer(0.6, first.release)
    closing.start()
    assert second.claim()
    closing.join()
    second.release()


def test_si_la_otra_ni_contesta_ni_se_cierra_no_se_abren_dos() -> None:
    first, second = two(answer_s=0.05, wait_s=0.2)
    assert first.claim() and not second.claim()
    first.release()


def test_mediapipe_no_carga_los_graficos() -> None:
    """Los importa sin usarlos aquí: tardaban más de un segundo y venían con diez librerías. @spec RNF-06"""
    code = "import sys, sr_clicker.infrastructure.hand_tracker; print([n for n in ('PIL', 'fontTools', 'cffi') if n in sys.modules])"
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "src", capture_output=True, text=True, timeout=30)
    assert run.stdout.strip() == "[]", run.stderr[-500:]


def test_con_otra_abierta_el_programa_termina_sin_ventana(monkeypatch) -> None:
    monkeypatch.setattr(app_module.SingleInstance, "claim", lambda _self: False)
    monkeypatch.setattr(app_module, "QApplication", None)  # crear una ventana fallaría
    assert app_module.main() == 0


def test_el_permiso_de_camara_es_el_del_paquete(monkeypatch) -> None:
    """Instalada desde la Store tiene su propio interruptor en Windows. @spec REQ-01"""
    asked = []

    def no_key(_root, path):
        asked.append(path)
        raise OSError

    monkeypatch.setattr(cam.winreg, "OpenKey", no_key)
    assert packaged.package_family() == "" and not cam.camera_denied()
    assert asked[-1].endswith(r"\webcam\NonPackaged")
    monkeypatch.setattr(cam, "package_family", lambda: "Dario.SRClicker_abc")
    cam.camera_denied()
    assert asked[-1].endswith(r"\webcam\Dario.SRClicker_abc")


def test_el_manifiesto_pide_solo_lo_necesario() -> None:
    """Sin internet: es lo que dice la política de privacidad. @spec RNF-08"""
    tree = ElementTree.parse(ROOT / "empaquetado" / "AppxManifest.xml")
    asked = {e.attrib["Name"] for e in tree.iter() if e.tag.endswith("Capability")}
    assert asked == {"runFullTrust", "webcam"}


def test_la_version_vale_para_la_store() -> None:
    assert re.fullmatch(r"[1-9]\d*\.\d+\.\d+", sr_clicker.__version__)
