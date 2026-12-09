"""Frame table logic (pure, no kernel)."""

import pytest
from keel_geometry import grid as g
from keel_schema import (
    BoundingBox,
    FrameTable,
    Grid,
    LongitudinalTable,
    SetFrameSpacing,
    SetLongitudinalSpacing,
    Vec3,
    Zone,
)


def _grid(*zones: tuple[str, int, int, float]) -> Grid:
    return Grid(
        frames=FrameTable(
            zones=[
                Zone(id=i, name=i, from_frame=a, to_frame=b, frame_spacing_mm=s)
                for i, a, b, s in zones
            ]
        ),
        longitudinals=LongitudinalTable(),
    )


@pytest.mark.parametrize(("length_m", "spacing"), [(20, 500), (100, 650), (300, 900), (5, 450)])
def test_default_spacing(length_m: float, spacing: float) -> None:
    assert g.default_frame_spacing_mm(length_m * 1000) == spacing


def test_default_grid_wigley() -> None:
    bbox = BoundingBox(min=Vec3(x=0, y=-5000, z=0), max=Vec3(x=100_000, y=5000, z=6250))
    grid = g.default_grid(bbox)
    zones = grid.frames.zones
    assert [(z.from_frame, z.to_frame) for z in zones] == [(0, 31), (31, 123), (123, 154)]
    assert all(z.frame_spacing_mm == 650 for z in zones)
    frames = g.frames(grid.frames)
    assert frames[0].number == 0 and frames[0].x == 0
    assert frames[-1].number == 154 and frames[-1].x == pytest.approx(154 * 650)
    assert len(frames) == 155
    assert grid.longitudinals.y_spacing_mm == 1300


def test_frames_with_negative_numbers_and_zone_spacings() -> None:
    table = _grid(("aft", -4, 10, 500), ("mid", 10, 20, 600)).frames
    xs = {f.number: f.x for f in g.frames(table)}
    assert xs[-4] == -2000
    assert xs[0] == 0
    assert xs[10] == 5000
    assert xs[20] == 5000 + 10 * 600
    assert g.frame_x(table, 15) == 8000
    assert g.frame_x(table, -2) == -1000
    # boundary frame belongs to the aft zone, next frame to the next zone
    zone_of = {f.number: f.zone_id for f in g.frames(table)}
    assert zone_of[10] == "aft" and zone_of[11] == "mid"


def test_set_frame_spacing_keeps_zone_length_and_renumbers_forward() -> None:
    grid = _grid(("aft", 0, 30, 600), ("mid", 30, 90, 600), ("fore", 90, 120, 600))
    new = g.set_frame_spacing(grid, SetFrameSpacing(zone_id="mid", spacing_mm=700))
    zones = {z.id: z for z in new.frames.zones}
    # 60 * 600 = 36 m -> round(36000 / 700) = 51 spacings
    assert (zones["mid"].from_frame, zones["mid"].to_frame) == (30, 81)
    assert zones["mid"].frame_spacing_mm == 700
    assert (zones["fore"].from_frame, zones["fore"].to_frame) == (81, 111)
    assert (zones["aft"].from_frame, zones["aft"].to_frame) == (0, 30)
    # fore zone starts within half a spacing of where it did
    assert abs(g.frame_x(new.frames, 81) - 90 * 600) <= 350


def test_set_frame_spacing_aft_of_zero_and_straddling() -> None:
    grid = _grid(("aft", -10, 5, 500), ("mid", 5, 40, 500))
    new = g.set_frame_spacing(grid, SetFrameSpacing(zone_id="aft", spacing_mm=1000))
    z = new.frames.zones[0]
    assert (z.from_frame, z.to_frame) == (-5, 2)  # 10*500/1000 = 5 aft, round(2.5) = 2 fwd
    assert new.frames.zones[1].from_frame == 2
    g.validate(new.frames)


def test_unknown_zone_and_invalid_table() -> None:
    grid = _grid(("a", 0, 10, 500))
    with pytest.raises(g.GridError):
        g.set_frame_spacing(grid, SetFrameSpacing(zone_id="x", spacing_mm=600))
    with pytest.raises(g.GridError):
        g.validate(_grid(("a", 0, 10, 500), ("b", 11, 20, 500)).frames)


def test_longitudinal_spacing_and_planes() -> None:
    grid = _grid(("a", 0, 10, 500))
    new = g.set_longitudinal_spacing(grid, SetLongitudinalSpacing(y_spacing_mm=800))
    assert new.longitudinals.y_spacing_mm == 800 and new.longitudinals.z_spacing_mm is None
    assert g.plane_positions(-2000, 2000, 800) == [-1600, -800, 0, 800, 1600]
    assert g.plane_positions(0, 1600, 800) == [800]
    assert g.plane_positions(0, 1000, None) == []
