# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""MediaPipe no debe conectarse a internet: las versiones nuevas mandan estadísticas a Google.

Si falla al subir de versión, no la uses: ver RNF-08 y `memory.md`. @spec RNF-08
"""

from __future__ import annotations

import subprocess
import sys
from importlib.metadata import files
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models" / "hand_landmarker.task"
SENDERS = (b"clearcut", b"play.googleapis.com", b"wininet.dll", b"winhttp.dll")
# En un proceso aparte: así solo se ven las conexiones de MediaPipe.
WATCH = """
import sys, threading, time
from pathlib import Path
import numpy as np, psutil
from sr_clicker.application.ports import Frame
from sr_clicker.infrastructure.hand_tracker import MediaPipeHandTracker

seen, done = set(), threading.Event()

def watch():
    while not done.wait(0.01):
        for c in psutil.Process().net_connections(kind="inet"):
            if c.raddr and c.raddr.ip not in ("127.0.0.1", "::1"):
                seen.add(f"{c.raddr.ip}:{c.raddr.port}")

watcher = threading.Thread(target=watch, daemon=True)
watcher.start()
answers = []
tracker = MediaPipeHandTracker(Path(sys.argv[1]))
tracker.start(lambda hand, at: answers.append(at))
for _ in range(15):
    tracker.submit(Frame(np.zeros((480, 640, 3), np.uint8), time.monotonic()))
    time.sleep(0.04)
tracker.stop()  # al cerrar es cuando envía
time.sleep(2)
done.set()
watcher.join()
print("respuestas", bool(answers), "conexiones", sorted(seen))
"""


def test_mediapipe_does_not_carry_the_statistics_component() -> None:
    """Mira los binarios: no depende de que haya red ni de cuándo decida enviar."""
    binaries = [f for f in files("mediapipe") or [] if f.suffix in (".dll", ".pyd")]
    assert binaries
    found = {
        (binary.name, sender.decode())
        for binary in binaries
        for content in [Path(binary.locate()).read_bytes().lower()]
        for sender in SENDERS
        if sender in content
    }
    assert found == set()


@pytest.mark.skipif(not MODEL.exists(), reason="falta el modelo")
def test_the_tracker_opens_no_connections() -> None:
    run = subprocess.run(
        [sys.executable, "-c", WATCH, str(MODEL)],
        cwd=ROOT / "src",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert run.stdout.strip() == "respuestas True conexiones []", run.stderr[-800:]
