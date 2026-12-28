# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Ajustes en un fichero JSON del usuario. @spec REQ-13"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from ..application.settings import Appearance, CalibrationProfile, Settings
from ..domain.geometry import ActiveZone, ImagePoint
from ..domain.gestures import DEFAULT_BINDINGS, Finger, FingerAction
from ..domain.result import Err, Ok, Result

T = TypeVar("T")
NOT_SAVED = "No he podido guardar los ajustes. Valen hasta que cierres el programa."


def default_path() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "SR Clicker" / "ajustes.json"


class JsonSettingsStore:
    """Cada ajuste se valida por separado: uno estropeado no hace perder los demás."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._suspect = False  # hay un fichero que no se pudo leer

    def load(self) -> Settings:
        """Nunca falla: lo que no se pueda leer queda por defecto."""
        raw: Any = None
        self._suspect = False
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            pass  # la primera vez
        except (OSError, ValueError):
            self._suspect = True
        usual = Settings()
        return Settings(
            _read(raw, "zona", _zone, usual.zone),
            _read(raw, "espejo", _flag, usual.mirror),
            _read(raw, "clics", _flag, usual.clicks),
            _read(raw, "dedos", _bindings, usual.bindings),
            _read(raw, "calibracion", _calibration, None),
            _read(raw, "desplazar", _flag, usual.scroll),
            _read(raw, "vista_tareas", _flag, usual.task_view),
            _read(raw, "tema", Appearance.__getitem__, usual.appearance),
            _read(raw, "camara", _text, usual.camera),
            _read(raw, "desplazar_invertido", _flag, usual.scroll_inverted),
        )

    def save(self, settings: Settings) -> Result[None]:
        """Escribe aparte y cambia el nombre: un corte a medias no estropea lo que había.

        Si al cargar no se pudo leer, lo que había se aparta en vez de pisarlo.
        """
        draft = self._path.with_suffix(".tmp")
        saved: Result[None] = Ok(None)
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text(json.dumps(_plain(settings), ensure_ascii=False, indent=2), encoding="utf-8")
            if self._suspect and self._path.exists():
                os.replace(self._path, self._path.with_suffix(".anterior.json"))
            os.replace(draft, self._path)
            self._suspect = False
        except OSError as error:
            saved = Err(NOT_SAVED, error)
        return saved


def _plain(s: Settings) -> dict[str, Any]:
    c = s.calibration
    return {
        "zona": {"x": s.zone.center.x, "y": s.zone.center.y, "ancho": s.zone.width, "alto": s.zone.height},
        "espejo": s.mirror,
        "clics": s.clicks,
        "dedos": {finger.name: action.name if action else None for finger, action in s.bindings.items()},
        "calibracion": c
        and {"esquinas": [[p.x, p.y] for p in c.corners], "camara": c.camera, "imagen": list(c.size)},
        "desplazar": s.scroll,
        "vista_tareas": s.task_view,
        "tema": s.appearance.name,
        "camara": s.camera,
        "desplazar_invertido": s.scroll_inverted,
    }


def _read(raw: Any, key: str, parse: Callable[[Any], T], usual: T) -> T:
    value = usual
    try:
        value = parse(raw[key])
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        pass
    return value


def _flag(raw: Any) -> bool:
    if not isinstance(raw, bool):
        raise ValueError(raw)
    return raw


def _text(raw: Any) -> str:
    if not isinstance(raw, str):
        raise ValueError(raw)
    return raw


def _zone(raw: Any) -> ActiveZone:
    return ActiveZone(ImagePoint(float(raw["x"]), float(raw["y"])), float(raw["ancho"]), float(raw["alto"]))


def _bindings(raw: Any) -> dict[Finger, FingerAction | None]:
    """Un dedo que falte hace lo de siempre."""
    known = {**{finger.name: action and action.name for finger, action in DEFAULT_BINDINGS.items()}, **raw}
    return {finger: FingerAction[known[finger.name]] if known[finger.name] else None for finger in Finger}


def _calibration(raw: Any) -> CalibrationProfile | None:
    profile = None
    if raw is not None:
        width, height = raw["imagen"]
        corners = tuple(ImagePoint(float(x), float(y)) for x, y in raw["esquinas"])
        profile = CalibrationProfile(corners, str(raw["camara"]), (int(width), int(height)))
        if isinstance(profile.mapper(), Err):
            raise ValueError(raw)
    return profile
