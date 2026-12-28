# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Los avisos de licencia de todo lo que se reparte con la aplicación. @spec RNF-14"""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from ..infrastructure.packaged import resource
from .widgets import Button

ONLY_PACKAGED = "Los avisos se reúnen al crear el programa. Mira el README y empaquetado/crear.py."


def notices() -> str:
    """Desde el código no existe el fichero: lo crea empaquetado/crear.py."""
    try:
        found = resource("LICENCIAS.txt").read_text(encoding="utf-8-sig")
    except OSError:
        found = ONLY_PACKAGED
    return found


class LicensesDialog(QDialog):
    """Aquí dentro y no en el Bloc de notas: otros programas pueden no tener permiso para leer
    los ficheros de una aplicación de la Store."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Licencias")
        self.resize(720, 520)
        self.notices = QPlainTextEdit(notices(), readOnly=True)
        self.notices.setAccessibleName("Licencias")
        self.leave = Button("Cerrar")
        self.leave.clicked.connect(self.accept)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.leave)
        page = QVBoxLayout(self)
        page.setContentsMargins(20, 20, 20, 16)
        page.setSpacing(14)
        page.addWidget(self.notices, 1)
        page.addLayout(bottom)
