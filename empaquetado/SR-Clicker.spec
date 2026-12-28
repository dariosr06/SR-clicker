# PyInstaller: una carpeta con el programa y solo lo que usa. Se lanza con empaquetado/crear.py
# ruff: noqa
from pathlib import Path

ROOT = Path(SPECPATH).parent
# MediaPipe los declara, pero el detector de manos no los usa (ver infrastructure/hand_tracker.py).
UNUSED = [
    "jax", "jaxlib", "scipy", "sentencepiece", "tkinter", "_tkinter", "pytest", "psutil", "IPython", "setuptools",
    "matplotlib", "sounddevice", "_sounddevice_data", "cffi", "PIL", "fontTools", "kiwisolver", "contourpy",
    "dateutil", "pyparsing", "cycler", "certifi", "tzdata", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick",
]
work = Analysis(
    [str(ROOT / "abrir.pyw")],
    pathex=[str(ROOT / "src")],
    datas=[
        (str(ROOT / "models" / "hand_landmarker.task"), "models"),
        (str(ROOT / "src" / "sr_clicker" / "ui" / "assets"), "sr_clicker/ui/assets"),
    ],
    excludes=UNUSED,
)
# El vídeo de FFmpeg solo hace falta para leer ficheros: la cámara va por DirectShow.
SKIP = ("opencv_videoio_ffmpeg", "opengl32sw", "qt6pdf", "qt6svgwidgets", "qt6network", "qt6qml", "qt6quick")
PLUGINS = ("qwindows.dll", "qsvg.dll", "qsvgicon.dll", "qmodernwindowsstyle.dll")  # los únicos que se usan
work.binaries = [item for item in work.binaries if not any(name in item[0].lower() for name in SKIP)]
work.binaries = [item for item in work.binaries if "plugins" not in item[0] or Path(item[0]).name in PLUGINS]
work.datas = [item for item in work.datas if "translations" not in item[0]]
program = EXE(
    PYZ(work.pure), work.scripts, [], exclude_binaries=True, name="SR Clicker", console=False, upx=False,
    icon=str(ROOT / "empaquetado" / "salida" / "logo-tienda-300.png"),
)
COLLECT(program, work.binaries, work.datas, name="SR Clicker", upx=False)
