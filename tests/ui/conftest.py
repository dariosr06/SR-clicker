# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Qt sin pantalla y una ventana sobre un bucle que avanza a mano."""

from __future__ import annotations

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest  # noqa: E402
from fakes import Rig  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from sr_clicker.application.settings import Appearance  # noqa: E402
from sr_clicker.ui import theme  # noqa: E402
from sr_clicker.ui.main_window import MainWindow  # noqa: E402

CAMERAS = ("Cámara", "Otra & más")


@pytest.fixture(scope="session")
def qt():
    application = QApplication.instance() or QApplication([])
    application.setQuitOnLastWindowClosed(False)
    application.setStyle("Fusion")
    theme.follow_system(application)
    theme.set_appearance(Appearance.DARK)
    return application


@pytest.fixture
def bench(qt):
    """Ventana ya empezada, sobre un bucle que avanza a mano."""
    rig = Rig()
    window = MainWindow(rig.loop, cameras=lambda: CAMERAS)
    window._timer.stop()
    window.show()
    window.enter(CAMERAS[0])
    rig.run(n=3)
    window.refresh()
    yield rig, window
    window.hide()
    window.deleteLater()
