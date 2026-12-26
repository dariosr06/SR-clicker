# =============================================================================
# SR Clicker — Puntero de Windows controlado con el dedo índice ante una cámara
# Copyright (c) 2026 Dario
# Licensed under the GNU GPL v3.0. See LICENSE for details.
# Built with dbv-specs-ops · https://github.com/davidbuenov/dbv-specs-ops
# =============================================================================
"""Coordenadas y mapeo de la imagen a la pantalla."""

from __future__ import annotations

import math

import pytest

from sr_clicker.domain.geometry import (
    ActiveZone,
    ImagePoint,
    ScreenNorm,
    ScreenPx,
    ScreenSize,
)
from sr_clicker.domain.mapping import HomographyMapper, ZoneMapper
from sr_clicker.domain.result import Err, Ok

SCREEN = ScreenSize(1920, 1080)
CORNERS = [ScreenNorm(0, 0), ScreenNorm(1, 0), ScreenNorm(1, 1), ScreenNorm(0, 1)]
# Cámara de lado y en espejo: la esquina superior izquierda se ve a la derecha de la imagen.
TILTED = [ImagePoint(0.80, 0.20), ImagePoint(0.25, 0.30), ImagePoint(0.30, 0.70), ImagePoint(0.75, 0.85)]

# Lados largos, pero casi en línea: un píxel de cámara movería el puntero unos 76.
FLAT = [ImagePoint(0.7, 0.5), ImagePoint(0.5, 0.48), ImagePoint(0.3, 0.5), ImagePoint(0.5, 0.52)]


def test_pixel_siempre_dentro_de_la_pantalla_y_de_ida_y_vuelta() -> None:
    """@spec REQ-03"""
    assert ScreenNorm(5, -5).to_px(SCREEN) == ScreenPx(1919, 0)
    for x in range(0, 1920, 7):
        p = ScreenPx(x, x % 1080)
        assert ScreenNorm.from_px(p, SCREEN).to_px(SCREEN) == p


def test_zona_por_defecto_llega_a_las_esquinas_y_respeta_el_sentido() -> None:
    """@spec REQ-03, REQ-08"""
    zone = ZoneMapper()
    assert zone.map(ImagePoint(0.75, 0.25)) == ScreenNorm(0, 0)
    assert zone.map(ImagePoint(0.25, 0.75)) == ScreenNorm(1, 1)
    assert zone.map(ImagePoint(0.0, 1.0)) == ScreenNorm(1, 1)
    # La derecha del usuario es la izquierda de la imagen sin espejo.
    assert zone.map(ImagePoint(0.4, 0.5)).x > zone.map(ImagePoint(0.6, 0.5)).x
    assert ZoneMapper(mirror=False).map(ImagePoint(0.25, 0.25)) == ScreenNorm(0, 0)
    assert zone.map(ImagePoint(math.nan, 0.5)) is None


def test_la_zona_no_puede_salirse_de_la_imagen() -> None:
    """@spec REQ-08"""
    moved = ActiveZone().moved_to(ImagePoint(5, -3))
    assert moved.center == ImagePoint(0.75, 0.25)
    grown = moved.resized(2.0, 0.01)
    assert (grown.width, grown.height) == (0.9, 0.2)
    assert grown.center.x == pytest.approx(0.55)
    with pytest.raises(ValueError):
        ActiveZone(ImagePoint(0.1, 0.5))
    with pytest.raises(ValueError):
        ActiveZone(width=0.05)


@pytest.mark.parametrize("mirrored", [False, True])
def test_homografia_acierta_en_las_esquinas(mirrored: bool) -> None:
    """@spec REQ-09"""
    points = [ImagePoint(1 - p.x if mirrored else p.x, p.y) for p in TILTED]
    result = HomographyMapper.from_corners(points, CORNERS)
    assert isinstance(result, Ok)
    for p, target in zip(points, CORNERS):
        assert result.value.error_px(p, target, SCREEN) < 0.1


def test_homografia_corrige_la_inclinacion_que_la_zona_no_puede() -> None:
    """El centro de la pantalla se ve donde se cruzan las diagonales. @spec REQ-09"""
    a, b, c, d = TILTED
    k = ((b.x - a.x) * (b.y - d.y) - (b.y - a.y) * (b.x - d.x)) / (
        (c.x - a.x) * (b.y - d.y) - (c.y - a.y) * (b.x - d.x)
    )
    center = ImagePoint(a.x + k * (c.x - a.x), a.y + k * (c.y - a.y))
    mapper = HomographyMapper.from_corners(TILTED, CORNERS).value
    assert mapper.error_px(center, ScreenNorm(0.5, 0.5), SCREEN) < 1
    assert mapper.error_px(center, ScreenNorm(0.6, 0.5), SCREEN) > 60


@pytest.mark.parametrize(
    ("points", "text"),
    [
        ([TILTED[0], TILTED[2], TILTED[1], TILTED[3]], "cruzadas"),
        ([ImagePoint(0.5 + p.x / 10, 0.5 + p.y / 10) for p in TILTED], "pequeña"),
        ([*TILTED[:3], ImagePoint(0.35, 0.50)], "cruzadas"),
        ([*TILTED[:3], ImagePoint(math.nan, 0.5)], "medir"),
        (TILTED[:3], "cuatro"),
        (FLAT, "estrecha"),
    ],
)
def test_calibracion_rechaza_zonas_malas_y_dice_por_que(points, text: str) -> None:
    """@spec REQ-09"""
    result = HomographyMapper.from_corners(points, CORNERS)
    assert isinstance(result, Err)
    assert text in result.message


def test_homografia_nunca_salta_al_lado_contrario() -> None:
    """Con mucha perspectiva, alejarse por un lado no puede devolver el otro. @spec REQ-03"""
    strong = [ImagePoint(0.40, 0.10), ImagePoint(0.60, 0.10), ImagePoint(0.95, 0.90), ImagePoint(0.05, 0.90)]
    mapper = HomographyMapper.from_corners(strong, CORNERS).value
    ys = [mapper.map(ImagePoint(0.5, 0.9 - i / 100)) for i in range(400)]
    valid = [p.y for p in ys if p is not None]
    assert valid == sorted(valid, reverse=True)
    assert None in ys  # más allá del horizonte no hay respuesta


def test_calibra_aunque_el_horizonte_pase_por_la_imagen() -> None:
    """El origen de la imagen queda al otro lado del horizonte. @spec REQ-09"""
    points = [ImagePoint(0.42, 0.40), ImagePoint(0.58, 0.40), ImagePoint(0.98, 0.90), ImagePoint(0.02, 0.90)]
    mapper = HomographyMapper.from_corners(points, CORNERS).value
    for p, target in zip(points, CORNERS):
        assert mapper.error_px(p, target, SCREEN) < 0.1
    assert mapper.map(ImagePoint(0.0, 0.0)) is None
