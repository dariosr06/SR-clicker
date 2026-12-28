# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Crea el programa y el paquete para la Microsoft Store. @spec REQ-24

    .venv\\Scripts\\python empaquetado\\crear.py programa    (unos minutos)
    .venv\\Scripts\\python empaquetado\\crear.py paquete     (sobre el programa ya creado)

La identidad del paquete está en identidad.json: hay que copiarla de Partner Center.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from importlib.metadata import Distribution, distribution
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT, OUT = HERE.parent, HERE / "salida"
PROGRAM = OUT / "SR Clicker"
TOOLS = HERE / "herramientas" / "buildtools"
# Lo que va dentro del programa; lo demás que hay en el entorno no se incluye.
LIBRARIES = (
    "PySide6_Essentials", "shiboken6", "mediapipe", "opencv-contrib-python", "numpy", "OneEuroFilter", "protobuf",
    "absl-py", "attrs", "flatbuffers", "pyinstaller",
)  # fmt: skip
OWN = """SR Clicker
Copyright (c) 2026 Dario
Licencia: GPL-3.0 (el texto está al final). Se ofrece sin ninguna garantía.
Código: https://github.com/dariosr06engineering-eng/sr-clicker"""
QT = """Qt 6 y PySide6 (Qt for Python), de The Qt Company, se usan sin modificar con la licencia LGPL 3.0, que
está más abajo. Su código: https://download.qt.io/official_releases/ y https://code.qt.io/pyside/
Puedes cambiarlos por tu propia versión: el código de SR Clicker es público y se vuelve a crear con otra
versión de Qt siguiendo empaquetado/crear.py: https://github.com/dariosr06engineering-eng/sr-clicker"""
RULE = "=" * 100
sys.path.insert(0, str(ROOT / "src"))


def remove(folder: Path) -> None:
    """Windows marca algunas carpetas como de solo lectura y así no se dejan borrar."""

    def unlock(retry, path, _error) -> None:
        os.chmod(path, stat.S_IWRITE)
        retry(path)

    if folder.exists():
        shutil.rmtree(folder, onexc=unlock)


def make_program() -> int:
    remove(PROGRAM)
    write_icons(OUT / "iconos")
    tool = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN"]
    places = ["--distpath", str(OUT), "--workpath", str(OUT / "trabajo")]
    return subprocess.run([*tool, *places, str(HERE / "SR-Clicker.spec")], check=False).returncode


def license_texts(library: Distribution) -> list[str]:
    names = ("licen", "copying", "notice", "authors")
    found = [f for f in library.files or [] if any(n in f.name.lower() for n in names) and f.suffix != ".py"]
    texts = [Path(f.locate()) for f in found if "dist-info" in str(f) or "cv2" in str(f)]
    return [path.read_text(encoding="utf-8", errors="replace") for path in texts if "Commercial" not in path.name]


def write_licenses(place: Path) -> None:
    """Un solo fichero con los avisos de todo lo que se reparte. @spec RNF-14"""
    python = Path(sys.base_prefix) / "LICENSE.txt"
    parts = [OWN, f"Qt y PySide6\n\n{QT}"]
    parts.append(f"Python {sys.version.split()[0]}\n\n{python.read_text(encoding='utf-8')}")
    for name in LIBRARIES:
        library = distribution(name)
        meta = library.metadata
        kind = meta.get("License-Expression") or meta.get("License", "").split("\n")[0] or "ver su página"
        head = f"{meta['Name']} {library.version}\nLicencia: {kind}\n{meta.get('Home-page', '')}".strip()
        parts.append("\n\n".join([head, *license_texts(library)]))
    for name in ("Qt-terceros", "OpenCV-3.4", "LGPL-3.0", "GPL-3.0"):
        parts.append((HERE / "licencias" / f"{name}.txt").read_text(encoding="utf-8"))
    place.write_text(f"\n\n{RULE}\n".join(parts), encoding="utf-8-sig", newline="\r\n")


def write_icons(place: Path) -> None:
    """El mismo dibujo que la bandeja, en los tamaños que pide Windows."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication

    from sr_clicker.ui.theme import app_image

    _application = QApplication.instance() or QApplication([])
    place.mkdir(parents=True, exist_ok=True)
    for name, side, filled in (("Square44x44Logo", 44, 1.0), ("Square150x150Logo", 150, 0.6), ("StoreLogo", 50, 1.0)):
        for scale in (100, 200, 400):
            app_image(side * scale // 100, filled).save(str(place / f"{name}.scale-{scale}.png"))
    for side in (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256):
        for look in ("", "_altform-unplated", "_altform-lightunplated"):
            app_image(side, 1.0).save(str(place / f"Square44x44Logo.targetsize-{side}{look}.png"))
    app_image(300, 1.0).save(str(OUT / "logo-tienda-300.png"))


def write_manifest(place: Path) -> str:
    """Devuelve la versión con los cuatro números que pide la Store."""
    import sr_clicker

    identity = json.loads((HERE / "identidad.json").read_text(encoding="utf-8"))
    version = f"{sr_clicker.__version__}.0"
    manifest = (HERE / "AppxManifest.xml").read_text(encoding="utf-8")
    for key, value in {**identity, "Version": version}.items():
        manifest = manifest.replace("{" + key + "}", escape(str(value), {'"': "&quot;"}))
    place.write_text(manifest, encoding="utf-8")
    if identity.get("provisional"):
        print("Aviso: la identidad es provisional. Con ella no se puede subir a la Store.")
    return version


def run(tool: str, *arguments: str) -> None:
    program = next(TOOLS.glob(f"bin/*/x64/{tool}.exe"))
    done = subprocess.run([str(program), *arguments], capture_output=True, text=True, errors="replace", check=False)
    if done.returncode:
        raise SystemExit(f"{tool} ha fallado:\n{done.stdout[-3000:]}{done.stderr[-1000:]}")


def make_package() -> int:
    write_licenses(PROGRAM / "_internal" / "LICENCIAS.txt")
    remove(PROGRAM / "Iconos")
    shutil.copytree(OUT / "iconos", PROGRAM / "Iconos")
    version = write_manifest(PROGRAM / "AppxManifest.xml")
    config = OUT / "priconfig.xml"
    run("makepri", "createconfig", "/cf", str(config), "/dq", "es-ES", "/o")
    # Sin esto separa los iconos grandes en otros ficheros que solo sirven en un paquete por partes.
    lines = config.read_text(encoding="utf-8-sig").splitlines()
    config.write_text("\n".join(x for x in lines if "autoResourcePackage" not in x), encoding="utf-8")
    for old in PROGRAM.glob("resources*.pri"):
        old.unlink()
    run("makepri", "new", "/pr", str(PROGRAM), "/cf", str(config), "/of", str(PROGRAM / "resources.pri"), "/o")
    package = OUT / f"SR-Clicker-{version}.msix"
    run("makeappx", "pack", "/d", str(PROGRAM), "/p", str(package), "/o")
    print(f"{package} ({package.stat().st_size / 1e6:.0f} MB)")
    return 0


def main() -> int:
    steps = {"programa": make_program, "paquete": make_package}
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    if wanted not in steps:
        print(__doc__)
        return 2
    return steps[wanted]()


if __name__ == "__main__":
    sys.exit(main())
