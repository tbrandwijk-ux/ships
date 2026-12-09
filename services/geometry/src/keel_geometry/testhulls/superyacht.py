"""Simple parametric superyacht: a ~50 m round-bilge displacement motor yacht.

A more realistic test model than the Wigley hull: transom stern, raked stem with a flared
bow, rising keel line aft and forward, a main deck with sheer, and a two-tier deckhouse.
Generated in code (own work, licence-free). It is a plausible shape, not a designed yacht:
the numbers below are rough proportions, see ADR 011 for every ASSUMPTION.

Coordinates (ADR 004): millimetres, x forward from the transom (x = 0), y to port, z up from
the baseline (underside of keel). Output is a compound of named solids, so the parts are
distinguishable in the STEP file:

- ``hull``: closed solid of the hull shell, transom and main deck;
- ``deckhouse_main``: main-deck house, its underside follows the (sheered) main deck;
- ``deckhouse_upper``: bridge/upper-deck house on top of the main-deck house.

Hull surface parametrisation: u in [0, 1] runs from the transom (u = 0) to the stem
(u = 1), v in [0, 1] runs girthwise from the keel (v = 0) to the sheer (v = 1). The lower
part of each section is a superellipse quadrant (round bilge, fuller amidships, V-shaped
forward), the topsides run from the bilge to the sheer with flare where the deck is wider
than the waterline.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import (
    Compound,
    Edge,
    Face,
    Shell,
    Solid,
    Vector,
    Wire,
)


@dataclass(frozen=True)
class YachtParams:
    """Main dimensions in mm. ASSUMPTION (ADR 011): rough 50 m motor-yacht proportions."""

    loa: float = 50_000.0  # transom to top of stem
    forefoot_x: float = 46_500.0  # where the keel line meets the stem
    half_beam: float = 4_500.0  # max half-breadth at the bilge/waterline
    half_beam_deck: float = 4_700.0  # max half-breadth at the deck (B = 9.4 m)
    transom_beam_frac: float = 0.84  # transom half-breadth / max half-breadth (waterline)
    transom_deck_frac: float = 0.90
    max_beam_u: float = 0.45  # station of maximum beam (fraction from the transom)
    draft: float = 2_800.0  # design waterline above baseline (reference only)
    bilge_top: float = 3_000.0  # where the round bilge turns into vertical topsides
    depth_aft: float = 4_400.0  # main deck at side, at the transom
    depth_fwd: float = 5_800.0  # main deck at side, at the stem (sheer)
    transom_keel_z: float = 2_350.0  # underside of the transom: ~0.45 m immersed
    forefoot_height: float = 2_300.0  # keel line height at the forefoot
    run_u: float = 0.40  # keel rises aft of this station
    entrance_u: float = 0.62  # keel rises forward of this station


DEFAULT = YachtParams()


def _keel_z(u: float, p: YachtParams) -> float:
    if u < p.run_u:
        return p.transom_keel_z * (1 - u / p.run_u) ** 2
    if u > p.entrance_u:
        return p.forefoot_height * ((u - p.entrance_u) / (1 - p.entrance_u)) ** 2
    return 0.0


def _sheer_z(u: float, p: YachtParams) -> float:
    return p.depth_aft + (p.depth_fwd - p.depth_aft) * u**2


def _beam_frac(u: float, p: YachtParams, transom: float, fwd_power: float) -> float:
    """Fraction of maximum half-breadth: ``transom`` at u = 0, 1 at max beam, 0 at the stem."""
    if u <= p.max_beam_u:
        w = (p.max_beam_u - u) / p.max_beam_u
        return 1 - (1 - transom) * w**2
    w = (u - p.max_beam_u) / (1 - p.max_beam_u)
    return max(0.0, 1 - math.pow(w, fwd_power))


def _fullness(u: float) -> float:
    """Superellipse exponent: flat run aft, round bilge amidships, V-shaped forward."""
    if u < 0.5:
        return 2.8 - 0.8 * (u / 0.5)  # 2.8 at the transom to 2.0 amidships
    return 2.0 - 0.7 * ((u - 0.5) / 0.5)  # 1.3 at the stem


def _x_end(v: float, p: YachtParams) -> float:
    """Stem profile: forefoot at v = 0, raked forward to the top of the stem at v = 1."""
    return p.forefoot_x + (p.loa - p.forefoot_x) * math.pow(v, 1.5)


def hull_point(u: float, v: float, p: YachtParams = DEFAULT) -> tuple[float, float, float]:
    """Point on the port hull surface (y >= 0)."""
    x = u * _x_end(v, p)
    zk = _keel_z(u, p)
    zb = max(p.bilge_top, zk + 200.0)
    b_wl = p.half_beam * _beam_frac(u, p, p.transom_beam_frac, 1.7)
    b_deck = p.half_beam_deck * _beam_frac(u, p, p.transom_deck_frac, 2.8)
    vb = 0.55  # share of the girth parameter spent on the bottom and bilge
    if v <= vb:
        theta = v / vb * math.pi / 2
        e = 2 / _fullness(u)
        y = b_wl * math.sin(theta) ** e
        z = zk + (zb - zk) * (1 - math.cos(theta) ** e)
    else:
        s = (v - vb) / (1 - vb)
        y = b_wl + (b_deck - b_wl) * s**2
        z = zb + (_sheer_z(u, p) - zb) * s
    return x, y, z


def _side(sign: float, p: YachtParams, nu: int, nv: int) -> Face:
    rows = []
    for j in range(nv):
        v = j / (nv - 1)
        row = []
        for i in range(nu):
            x, y, z = hull_point(i / (nu - 1), v, p)
            row.append((x, sign * y, z))
        rows.append(row)
    return Face.make_surface_from_array_of_points(rows)


def _edge_at(face: Face, predicate: str) -> Edge:
    """Pick the transom (min x) or sheer (max z) boundary edge of a hull side."""
    edges = face.edges()
    if predicate == "transom":
        return min(edges, key=lambda e: e.center().X)
    return max(edges, key=lambda e: e.center().Z)


def hull_solid(p: YachtParams = DEFAULT, nu: int = 41, nv: int = 23) -> Solid:
    port = _side(1.0, p, nu, nv)
    stbd = _side(-1.0, p, nu, nv)
    deck = Face.make_surface_from_curves(_edge_at(port, "sheer"), _edge_at(stbd, "sheer"))
    port_aft, stbd_aft = _edge_at(port, "transom"), _edge_at(stbd, "transom")
    top = Edge.make_line(port_aft.end_point(), stbd_aft.end_point())
    if port_aft.end_point().Z < port_aft.start_point().Z:
        top = Edge.make_line(port_aft.start_point(), stbd_aft.start_point())
    transom = Face(Wire([port_aft, top, stbd_aft]))
    solid = Solid(Shell([port, stbd, deck, transom]))
    if solid.volume < 0:
        solid = Solid(solid.wrapped.Reversed())
    return solid


@dataclass(frozen=True)
class House:
    """A deckhouse tier: plan from x_aft to x_fwd, rounded front, raked sides and front."""

    x_aft: float
    x_fwd: float
    half_width: float
    z_bottom: float
    z_top: float
    front_rake: float  # how far the front top sits aft of the front bottom
    side_inset: float  # how far each side top sits inboard (tumblehome)


# ASSUMPTION (ADR 011): deckhouse on the main deck from 30 % to 74 % of LOA, bridge deck
# house on top of it, each about 2.6 m deck-to-deck.
MAIN_HOUSE = House(
    x_aft=14_000.0,
    x_fwd=37_000.0,
    half_width=3_900.0,
    z_bottom=4_000.0,  # below the main deck: the hull cuts it to follow the sheer
    z_top=7_500.0,
    front_rake=2_200.0,
    side_inset=250.0,
)
UPPER_HOUSE = House(
    x_aft=19_000.0,
    x_fwd=33_000.0,
    half_width=3_300.0,
    z_bottom=7_500.0,
    z_top=10_100.0,
    front_rake=2_000.0,
    side_inset=250.0,
)


def _plan(x_aft: float, x_fwd: float, half_width: float, z: float, n: int = 9) -> Wire:
    """Closed plan outline at height z: square aft end, elliptic front."""
    nose = min(0.45 * (x_fwd - x_aft), 1.2 * half_width)
    pts = [Vector(x_aft, -half_width, z), Vector(x_fwd - nose, -half_width, z)]
    for k in range(1, n):
        a = -math.pi / 2 + math.pi * k / n
        pts.append(Vector(x_fwd - nose + nose * math.cos(a), half_width * math.sin(a), z))
    pts += [Vector(x_fwd - nose, half_width, z), Vector(x_aft, half_width, z)]
    return Wire.make_polygon(pts, close=True)


def house_solid(h: House) -> Solid:
    bottom = _plan(h.x_aft, h.x_fwd, h.half_width, h.z_bottom)
    top = _plan(h.x_aft, h.x_fwd - h.front_rake, h.half_width - h.side_inset, h.z_top)
    return Solid.loft([bottom, top], ruled=True)


def superyacht(p: YachtParams = DEFAULT) -> Compound:
    hull = hull_solid(p)
    hull.label = "hull"
    main = house_solid(MAIN_HOUSE).cut(hull)
    main = main.solids()[0] if not isinstance(main, Solid) else main
    main.label = "deckhouse_main"
    upper = house_solid(UPPER_HOUSE)
    upper.label = "deckhouse_upper"
    return Compound(label="superyacht", children=[hull, main, upper])


__all__ = [
    "DEFAULT",
    "MAIN_HOUSE",
    "UPPER_HOUSE",
    "House",
    "YachtParams",
    "house_solid",
    "hull_point",
    "hull_solid",
    "superyacht",
]
