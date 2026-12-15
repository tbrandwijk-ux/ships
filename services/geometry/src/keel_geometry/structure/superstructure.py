"""Basic input and superstructure (iteration 8, ADR 017).

1. Recognise the bodies of the skin model: the largest solid is the hull (shell + main
   deck), every other solid is a deckhouse. All solids count, not only the largest.
2. Recognise horizontal reference planes: baseline, tank top, main deck, and floor and deck
   of every deckhouse.
3. Generate deckhouse structure on every deckhouse: deck (roof) plating, wall plating, deck
   beams on every frame and wall stiffeners (side walls on the frames, front and aft walls on
   vertical longitudinal planes). Each house stands on the deck below it: on the main deck,
   or on the deck of a lower house.

Members are real solids made with the same recipe as the hull members (``geometry.py``):
section the house solid with the member plane, keep a band along the boundary, extrude by
the profile. To keep the band off the floor (the floor is the deck below, which has its own
structure), a house is sectioned as "extended": the house fused with a copy of itself moved
down, so its walls run on below the floor and the band is clipped at the floor.

Every scantling and spacing below is an ASSUMPTION (ADR 017), to be confirmed by the client.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from build123d import Compound, Face, Shape, Solid, extrude
from keel_schema import (
    Body,
    BodyKind,
    Frame,
    GeneratorParams,
    Grid,
    Material,
    Member,
    MemberKind,
    MemberPlane,
    MemberSource,
    PlaneAxis,
    PlatingSide,
    Profile,
    ProfileType,
    ReferenceKind,
    ReferencePlane,
)

from keel_geometry import grid as gridlib
from keel_geometry.analysis import DECK_NORMAL_MIN_Z, bounding_box, is_closed
from keel_geometry.slicing import TriMesh
from keel_geometry.structure import geometry, profiles
from keel_geometry.structure.edits import Edits
from keel_geometry.structure.plan import MemberPlan, _side

# Name of each end of a deckhouse wall in English (the ids keep the original tokens).
END_NAMES = {"achter": "aft", "voor": "fore"}

log = logging.getLogger("keel.structure")

HOUSE_EXTENSION_MM = 1000.0  # how far the walls run on below the floor (sectioning only)
WALL_STIFFENER_SPACING_MM = 600.0  # ASSUMPTION: front/aft wall stiffeners, vertical planes
PARALLEL_WIDTH_FRACTION = 0.9  # side-wall stiffeners only where the house is this wide
END_CLEARANCE_MM = 50.0  # no frame member this close to a house end wall
FLOOR_NORMAL_MAX_Z = -0.9  # faces facing down this much are floors (the deck below)

Builder = Callable[[str, Shape, Sequence[MemberPlan]], list[geometry.MemberGeometry]]
MeshKey = Callable[[str, MemberPlan], str]
# Thickened plate from faces, cached by key: (geometry, mesh key).
Plater = Callable[[tuple[object, ...], list[Face], float], tuple[geometry.MemberGeometry, str]]


@dataclass(frozen=True)
class House:
    body: Body
    solid: Solid
    extended: Shape


@dataclass(frozen=True)
class Recognised:
    hull: Body | None
    houses: list[House]


@dataclass(frozen=True)
class HouseScantlings:
    """ASSUMPTION (ADR 017): placeholders until the client's practice or a dataset."""

    plate_mm: float
    beam: Profile
    stiffener: Profile


@dataclass(frozen=True)
class Output:
    bodies: list[Body]
    references: list[ReferencePlane]
    members: list[tuple[Member, TriMesh]]
    failed: int


# ---- recognition -------------------------------------------------------------------------


def _labelled_solids(shape: Shape) -> list[tuple[Solid, str | None]]:
    """The solids of the shape, with their names from the file when it has them."""
    children = [c for c in getattr(shape, "children", ()) if isinstance(c, Solid)]
    solids = shape.solids()
    if children and len(children) == len(solids):
        return [(c, c.label or None) for c in children]
    return [(s, s.label or None) for s in solids]


def _extended(house: Solid) -> Shape:
    """The house with its floor extruded straight down: the walls run on below the floor
    without a step (a moved copy would leave one where the walls have tumblehome)."""
    try:
        floors = [f for f in house.faces() if _normal_z(f) <= FLOOR_NORMAL_MAX_Z]
        out: Shape = house
        for f in floors:
            out = out.fuse(extrude(f, amount=HOUSE_EXTENSION_MM, dir=(0, 0, -1)))
        out = out.clean()
        if len(out.solids()) == 1:
            return out.solids()[0]
    except Exception as exc:  # OCCT boolean failure: walls then stop at the floor band
        log.info("house extension failed: %s", exc)
    return house


def _normal_z(f: Face) -> float:
    try:
        return float(f.normal_at(f.center()).Z)
    except Exception:
        return 0.0


_recognised: dict[tuple[str, Material, Material], Recognised] = {}


def recognise(shell_id: str, shape: Shape, resolved: GeneratorParams) -> Recognised:
    """Hull = the largest solid (ASSUMPTION, ADR 011/015); every other solid is a deckhouse,
    numbered from low to high, then aft to fore."""
    house_mat = resolved.superstructure_material or resolved.material
    key = (shell_id, resolved.material, house_mat)
    if key in _recognised:
        return _recognised[key]
    solids = _labelled_solids(shape)
    if not solids:
        shells = shape.shells()
        hull_only = len(shells) == 1 and is_closed(shells[0])
        hull = (
            Body(
                id="hull",
                name="Hull",
                kind=BodyKind.HULL,
                material=resolved.material,
                bbox=bounding_box(shape),
            )
            if hull_only
            else None
        )
        result = Recognised(hull, [])
    else:
        solids.sort(key=lambda sl: abs(sl[0].volume), reverse=True)
        hull_solid, hull_label = solids[0]
        hull = Body(
            id="hull",
            name="Hull",
            kind=BodyKind.HULL,
            label=hull_label,
            material=resolved.material,
            bbox=bounding_box(hull_solid),
        )
        rest = sorted(
            solids[1:],
            key=lambda sl: (round(sl[0].bounding_box().min.Z), sl[0].bounding_box().min.X),
        )
        houses = []
        for i, (s, label) in enumerate(rest, start=1):
            body = Body(
                id=f"house{i}",
                name=f"Deckhouse {i}",
                kind=BodyKind.DECKHOUSE,
                label=label,
                material=house_mat,
                bbox=bounding_box(s),
            )
            houses.append(House(body, s, _extended(s)))
        result = Recognised(hull, houses)
    _recognised[key] = result
    return result


def _section_bounds(solid: Shape, axis: str, position: float) -> tuple[float, ...] | None:
    """(xmin, ymin, zmin, xmax, ymax, zmax) of the section, or None when it misses."""
    faces = geometry._plane_faces(solid, axis, position)
    if not faces:
        return None
    bb = Compound(faces).bounding_box()
    return bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z


def references(
    shape: Shape, rec: Recognised, resolved: GeneratorParams, x_mid: float
) -> list[ReferencePlane]:
    out: list[ReferencePlane] = []
    if rec.hull is not None:
        base = rec.hull.bbox.min.z
        out.append(
            ReferencePlane(
                id="baseline", name="Baseline", kind=ReferenceKind.BASELINE, z_mm=base, body="hull"
            )
        )
        # ASSUMPTION (ADR 017): tank top at the top of the bottom girders.
        if resolved.girder_height_mm:
            out.append(
                ReferencePlane(
                    id="tank_top",
                    name="Tanktop",
                    kind=ReferenceKind.TANK_TOP,
                    z_mm=base + resolved.girder_height_mm,
                    body="hull",
                )
            )
        hull_solid = max(shape.solids(), key=lambda s: abs(s.volume)) if shape.solids() else None
        bounds = _section_bounds(hull_solid, "x", x_mid) if hull_solid is not None else None
        if bounds is not None:
            out.append(
                ReferencePlane(
                    id="main_deck",
                    name="Main deck (turning frame)",
                    kind=ReferenceKind.MAIN_DECK,
                    z_mm=bounds[5],
                    body="hull",
                )
            )
    for h in rec.houses:
        b = h.body
        floor = b.bbox.min.z
        if not any(abs(r.z_mm - floor) < 1.0 for r in out):  # e.g. on the deck of a lower house
            out.append(
                ReferencePlane(
                    id=f"{b.id}:floor",
                    name=f"{b.name} floor",
                    kind=ReferenceKind.HOUSE_FLOOR,
                    z_mm=floor,
                    body=b.id,
                )
            )
        out.append(
            ReferencePlane(
                id=f"{b.id}:deck",
                name=f"{b.name} deck",
                kind=ReferenceKind.HOUSE_DECK,
                z_mm=b.bbox.max.z,
                body=b.id,
            )
        )
    return out


# ---- planning ----------------------------------------------------------------------------


def scantlings(resolved: GeneratorParams, body: Body) -> HouseScantlings:
    """ASSUMPTION (ADR 017): house plating 1 mm thinner than the main deck (min 4 mm), 25 %
    thicker in aluminium on a steel hull; beams ~ 60 + 12 mm per metre of house width,
    stiffeners ~ 40 + 20 mm per metre of house height; flat bars in aluminium, bulb flats
    in steel."""
    al = body.material is Material.ALUMINIUM
    deck_t = resolved.deck_thickness_mm or 6.0
    plate = max(4.0, deck_t - 1)
    if al and resolved.material is not Material.ALUMINIUM:
        plate = max(4.0, float(round(plate * 1.25)))
    ptype = ProfileType.FB if al else ProfileType.HP
    width_m = (body.bbox.max.y - body.bbox.min.y) / 1000
    height_m = (body.bbox.max.z - body.bbox.min.z) / 1000
    return HouseScantlings(
        plate_mm=plate,
        beam=profiles.smallest_with_height(ptype, 60 + 12 * width_m),
        stiffener=profiles.smallest_with_height(ptype, 40 + 20 * height_m),
    )


_plans: dict[tuple[object, ...], list[MemberPlan]] = {}


def house_plans(
    shell_id: str, h: House, grid: Grid, resolved: GeneratorParams, x_turn: float
) -> list[MemberPlan]:
    s = scantlings(resolved, h.body)
    frames = [
        f
        for f in gridlib.frames(grid.frames)
        if h.body.bbox.min.x + END_CLEARANCE_MM < f.x < h.body.bbox.max.x - END_CLEARANCE_MM
    ]
    key = (
        shell_id,
        h.body.id,
        h.body.material,
        s.plate_mm,
        s.beam.designation,
        s.stiffener.designation,
        resolved.plating_side,
        tuple((f.number, f.x) for f in frames),
        x_turn,
    )
    cached = _plans.get(key)
    if cached is not None:
        return cached
    out = _house_plans(h, s, frames, resolved, x_turn)
    _plans[key] = out
    if len(_plans) > 200:
        _plans.pop(next(iter(_plans)))
    return out


def _house_plans(
    h: House,
    s: HouseScantlings,
    frames: list[Frame],
    resolved: GeneratorParams,
    x_turn: float,
) -> list[MemberPlan]:
    b = h.body
    t, hb, hs = s.plate_mm, s.beam.height_mm, s.stiffener.height_mm
    inside = resolved.plating_side is PlatingSide.INSIDE
    start = t if inside else 0.0
    mat = b.material
    bounds = {f.number: _section_bounds(h.solid, "x", f.x) for f in frames}
    widths = [bd[4] - bd[1] for bd in bounds.values() if bd is not None]
    max_width = max(widths, default=0.0)

    out: list[MemberPlan] = []
    parallel: list[float] = []
    for f in frames:
        bd = bounds[f.number]
        if bd is None:
            continue
        z_lo, z_hi = bd[2], bd[5]
        z_beam = z_hi - start - hb  # underside of the deck beams
        plane = MemberPlane(axis=PlaneAxis.X, position_mm=f.x)
        common = dict(material=mat, plane=plane, zone_id=f.zone_id, frame=f.number, body=b.id)
        out.append(
            MemberPlan(
                id=f"{b.id}:beam:{f.number}",
                kind=MemberKind.DECK_BEAM,
                name=f"Deck beam {b.name} Fr {f.number}",
                profile=s.beam,
                ring_depth_mm=hb,
                z_min=z_beam,
                **common,  # type: ignore[arg-type]
            )
        )
        if bd[4] - bd[1] >= PARALLEL_WIDTH_FRACTION * max_width and z_beam - z_lo > hs:
            parallel.append(f.x)
            out.append(
                MemberPlan(
                    id=f"{b.id}:stiff:{f.number}",
                    kind=MemberKind.STIFFENER,
                    name=f"Wall stiffener {b.name} Fr {f.number}",
                    profile=s.stiffener,
                    ring_depth_mm=hs,
                    z_min=z_lo,
                    z_max=z_beam,
                    **common,  # type: ignore[arg-type]
                )
            )

    # Front and aft walls: vertical stiffeners in y planes, within the width of the deck
    # (with tumblehome a plane near the side would run along the side wall).
    x_mid = (b.bbox.min.x + b.bbox.max.x) / 2
    z_top = b.bbox.max.z - start - hb - 1.0
    top = _section_bounds(h.solid, "z", z_top)
    if top is not None:
        half = min(-top[1], top[4]) - hs - END_CLEARANCE_MM
        z_lo = b.bbox.min.z
        for y in gridlib.plane_positions(-half, half, WALL_STIFFENER_SPACING_MM):
            plane = MemberPlane(axis=PlaneAxis.Y, position_mm=y)
            for end, x_range in (
                ("achter", (b.bbox.min.x - 1.0, x_mid)),
                ("voor", (x_mid, b.bbox.max.x + 1.0)),
            ):
                out.append(
                    MemberPlan(
                        id=f"{b.id}:stiff:{end}:{round(y)}",
                        kind=MemberKind.STIFFENER,
                        name=f"Wall stiffener {b.name} {END_NAMES[end]} y {round(y)}",
                        material=mat,
                        plane=plane,
                        profile=s.stiffener,
                        ring_depth_mm=hs,
                        x_range=x_range,
                        z_min=z_lo,
                        z_max=z_top,
                        body=b.id,
                    )
                )
    return [replace(p, side=_side(p, x_turn), ring_start_mm=start) for p in out]


# ---- plates ------------------------------------------------------------------------------


def house_faces(solid: Solid) -> tuple[list[Face], list[Face]]:
    """(deck faces, wall faces). Floor faces (facing down) are the deck below: left out."""
    bb = solid.bounding_box()
    mid_z = (bb.min.Z + bb.max.Z) / 2
    decks: list[Face] = []
    walls: list[Face] = []
    for f in solid.faces():
        c = f.center()
        nz = _normal_z(f)
        if nz <= FLOOR_NORMAL_MAX_Z:
            continue
        (decks if nz >= DECK_NORMAL_MIN_Z and mid_z < c.Z else walls).append(f)
    return decks, walls


# ---- all together ------------------------------------------------------------------------


def generate(
    shell_id: str,
    shape: Shape,
    grid: Grid,
    resolved: GeneratorParams,
    edits: Edits,
    build: Builder,
    mesh_key: MeshKey,
    plate: Plater,
) -> Output:
    rec = recognise(shell_id, shape, resolved)
    turning = resolved.turning_frame if resolved.turning_frame is not None else 0
    x_turn = gridlib.frame_x(grid.frames, turning)
    refs = references(shape, rec, resolved, x_turn)
    bodies = ([rec.hull] if rec.hull else []) + [h.body for h in rec.houses]
    sign = 1.0 if resolved.plating_side is PlatingSide.OUTSIDE else -1.0
    members: list[tuple[Member, TriMesh]] = []
    failed = 0
    for h in rec.houses:
        b = h.body
        s = scantlings(resolved, b)
        decks, walls = house_faces(h.solid)
        for part, kind, name, faces in (
            ("deck", MemberKind.DECK_PLATE, f"{b.name} deck plating", decks),
            ("walls", MemberKind.WALL_PLATE, f"{b.name} wall plating", walls),
        ):
            if not faces or f"{b.id}:{part}" in edits.deleted:
                continue
            key = (shell_id, f"{b.id}:{part}", s.plate_mm, sign)
            g, mkey = plate(key, faces, sign * s.plate_mm)
            member = Member(
                id=g.id,
                kind=kind,
                name=name,
                material=b.material,
                thickness_mm=s.plate_mm,
                body=b.id,
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
                mesh_key=mkey,
            )
            members.append((member, g.mesh))
        plans = [
            p for p in house_plans(shell_id, h, grid, resolved, x_turn) if p.id not in edits.deleted
        ]
        body_key = f"{shell_id}:{b.id}"
        for p, g in zip(plans, build(body_key, h.extended, plans), strict=True):
            if g.error == geometry.NO_INTERSECTION:
                continue
            if g.error:
                failed += 1
                log.info("member %s skipped: %s", p.id, g.error)
                continue
            member = Member(
                id=p.id,
                kind=p.kind,
                name=p.name,
                material=p.material,
                zone_id=p.zone_id,
                frame=p.frame,
                plane=p.plane,
                profile=p.profile,
                body=b.id,
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
                source=MemberSource.GENERATED,
                mesh_key=mesh_key(body_key, p),
            )
            members.append((member, g.mesh))
    return Output(bodies, refs, members, failed)
