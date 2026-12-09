"""Wigley generator against closed-form values (tolerance 0.1 %)."""

import math

import pytest
from keel_geometry.analysis import is_closed
from keel_geometry.testhulls.wigley import DEFAULT_B, DEFAULT_L, DEFAULT_T, half_breadth, wigley

L, B, T = DEFAULT_L, DEFAULT_B, DEFAULT_T


@pytest.fixture(scope="module")
def hull():  # type: ignore[no-untyped-def]
    return wigley()


def test_is_closed_valid_solid(hull) -> None:  # type: ignore[no-untyped-def]
    assert hull.is_valid
    assert all(is_closed(s) for s in hull.shells())
    assert len(hull.faces()) == 3


def test_volume_block_coefficient_4_9(hull) -> None:  # type: ignore[no-untyped-def]
    assert hull.volume == pytest.approx(4 / 9 * L * B * T, rel=1e-3)


def test_waterplane_area(hull) -> None:  # type: ignore[no-untyped-def]
    deck = max(hull.faces(), key=lambda f: f.center().Z)
    assert deck.area == pytest.approx(2 / 3 * L * B, rel=1e-3)


def test_hull_side_area_matches_numeric_integral(hull) -> None:  # type: ignore[no-untyped-def]
    # Independent reference: integrate sqrt(1 + y_x^2 + y_z^2) over (x, z).
    n = 400
    dx, dz = L / n, T / n
    h = 1e-3
    area = 0.0
    for i in range(n):
        x = (i + 0.5) * dx
        for j in range(n):
            z = (j + 0.5) * dz
            yx = (half_breadth(x + h, z, L, B, T) - half_breadth(x - h, z, L, B, T)) / (2 * h)
            yz = (half_breadth(x, z + h, L, B, T) - half_breadth(x, z - h, L, B, T)) / (2 * h)
            area += math.sqrt(1 + yx * yx + yz * yz) * dx * dz
    sides = sorted(hull.faces(), key=lambda f: f.center().Z)[:2]
    for side in sides:
        assert side.area == pytest.approx(area, rel=1e-3)
