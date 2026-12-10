"""Hand edits on top of the generated plan (iteration 3, ADR 009).

Edits are keyed by member id. Generated ids are stable (``frame:42``, ``web:40``,
``long:y:1300:<x0>``), so an override or deletion still applies after the plan is
regenerated, e.g. with another frame spacing. Transverse members are tied to a frame
number, so they move with their frame.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from keel_schema import (
    AddMember,
    BoundingBox,
    GeneratorParams,
    Grid,
    MemberKind,
    MemberOverride,
    MemberPlane,
    PlaneAxis,
)

from keel_geometry import grid as gridlib
from keel_geometry.structure import profiles
from keel_geometry.structure.plan import MemberPlan

TRANSVERSE = {MemberKind.FRAME, MemberKind.WEB_FRAME, MemberKind.BULKHEAD}
NAMES = {
    MemberKind.FRAME: "Spant",
    MemberKind.WEB_FRAME: "Webspant",
    MemberKind.BULKHEAD: "Schot",
    MemberKind.LONGITUDINAL: "Langsspant",
    MemberKind.GIRDER: "Zaathout",
}


class EditError(ValueError):
    pass


@dataclass
class Edits:
    overrides: dict[str, MemberOverride] = field(default_factory=dict)
    deleted: set[str] = field(default_factory=set)
    added: dict[str, AddMember] = field(default_factory=dict)

    def override(self, member_id: str, changes: MemberOverride) -> None:
        current = self.overrides.get(member_id, MemberOverride())
        merged = current.model_copy(update=changes.model_dump(exclude_none=True))
        self.overrides[member_id] = merged

    def restore(self, member_id: str) -> None:
        self.overrides.pop(member_id, None)
        self.deleted.discard(member_id)

    def delete(self, member_id: str) -> None:
        if member_id in self.added:
            del self.added[member_id]
        else:
            self.deleted.add(member_id)
        self.overrides.pop(member_id, None)


def _frame_lookup(grid: Grid) -> dict[int, tuple[float, str]]:
    return {f.number: (f.x, f.zone_id) for f in gridlib.frames(grid.frames)}


PLATE_NAMES = {PlaneAxis.X: "Schot", PlaneAxis.Y: "Langsschot", PlaneAxis.Z: "Platform"}


def _added_plan(
    a: AddMember, params: GeneratorParams, bbox: BoundingBox, frames: dict[int, tuple[float, str]]
) -> MemberPlan:
    assert a.member_id is not None
    kind = a.member_kind
    # A plate with a y or z plane is a longitudinal bulkhead or platform (ADR 015).
    on_frame = kind in TRANSVERSE and not (
        kind is MemberKind.BULKHEAD and a.axis not in (None, PlaneAxis.X)
    )
    if on_frame:
        if a.frame is None or a.frame not in frames:
            raise EditError(f"Frame {a.frame} is not in the frame table.")
        x, zone = frames[a.frame]
        plane = MemberPlane(axis=PlaneAxis.X, position_mm=x)
        base = dict(zone_id=zone, frame=a.frame, plane=plane, name=f"{NAMES[kind]} Fr {a.frame}")
    else:
        if a.axis is None or a.position_mm is None or a.axis is PlaneAxis.X:
            raise EditError("Longitudinal members need axis y or z and a position.")
        plane = MemberPlane(axis=a.axis, position_mm=a.position_mm)
        label = PLATE_NAMES[a.axis] if kind is MemberKind.BULKHEAD else NAMES.get(kind, kind.value)
        base = dict(plane=plane, name=f"{label} {a.axis.value} {round(a.position_mm)}")

    profile = None
    ring: float | None = None
    thickness = a.thickness_mm
    web = a.web_height_mm
    z_max = None
    x_range = None
    if kind in (MemberKind.FRAME, MemberKind.LONGITUDINAL):
        designation = a.profile or (
            params.frame_profile if kind is MemberKind.FRAME else params.longitudinal_profile
        )
        profile = profiles.get(designation or "")
        ring = profile.height_mm
        if kind is MemberKind.LONGITUDINAL:
            x_range = (bbox.min.x, bbox.max.x)
    elif kind is MemberKind.WEB_FRAME:
        web = web or params.web_frame_height_mm
        ring = web
        thickness = thickness or params.bulkhead_thickness_mm
    elif kind is MemberKind.BULKHEAD:
        thickness = thickness or params.bulkhead_thickness_mm
    elif kind is MemberKind.GIRDER:
        web = web or params.girder_height_mm
        thickness = thickness or params.bulkhead_thickness_mm
        z_max = bbox.min.z + (web or 0)
    else:
        raise EditError(f"Members of kind '{kind.value}' can't be added by hand.")

    bounds = _bounds(a, frames, plane)
    if bounds["x_range"] is not None:
        x_range = bounds["x_range"]
    if a.z_max_mm is not None:
        z_max = a.z_max_mm if z_max is None else min(z_max, a.z_max_mm)
    return MemberPlan(
        id=a.member_id,
        kind=kind,
        material=params.material,
        thickness_mm=thickness,
        web_height_mm=web,
        profile=profile,
        ring_depth_mm=ring,
        x_range=x_range,
        z_max=z_max,
        y_range=bounds["y_range"],
        z_min=a.z_min_mm,
        **base,  # type: ignore[arg-type]
    )


def _bounds(
    a: AddMember, frames: dict[int, tuple[float, str]], plane: MemberPlane
) -> dict[str, tuple[float, float] | None]:
    """The x range (between frames) and y range of a bounded member. Raises EditError when
    the bounds are empty or don't cross the member's own plane."""
    x_range: tuple[float, float] | None = None
    if a.from_frame is not None or a.to_frame is not None:
        if plane.axis is PlaneAxis.X:
            raise EditError("A member on a frame can't be bounded by frames.")
        for f in (a.from_frame, a.to_frame):
            if f is not None and f not in frames:
                raise EditError(f"Frame {f} is not in the frame table.")
        x0 = frames[a.from_frame][0] if a.from_frame is not None else -_BIG
        x1 = frames[a.to_frame][0] if a.to_frame is not None else _BIG
        if x1 <= x0:
            raise EditError("The fore frame must lie forward of the aft frame.")
        x_range = (x0, x1)
    y_range: tuple[float, float] | None = None
    if a.y_min_mm is not None or a.y_max_mm is not None:
        if plane.axis is PlaneAxis.Y:
            raise EditError("A member on a y plane can't be bounded in y.")
        y0 = a.y_min_mm if a.y_min_mm is not None else -_BIG
        y1 = a.y_max_mm if a.y_max_mm is not None else _BIG
        if y1 <= y0:
            raise EditError("y max must be larger than y min.")
        y_range = (y0, y1)
    z0 = a.z_min_mm if a.z_min_mm is not None else -_BIG
    z1 = a.z_max_mm if a.z_max_mm is not None else _BIG
    if z1 <= z0:
        raise EditError("z max must be larger than z min.")
    if plane.axis is PlaneAxis.Z and (a.z_min_mm is not None or a.z_max_mm is not None):
        raise EditError("A member on a z plane can't be bounded in z.")
    return {"x_range": x_range, "y_range": y_range}


_BIG = 1e7


def _overridden(
    p: MemberPlan,
    o: MemberOverride,
    grid: Grid,
    frames: dict[int, tuple[float, str]],
    bbox: BoundingBox,
) -> tuple[MemberPlan, list[str]]:
    fields: list[str] = []
    q = p
    if o.frame is not None and p.kind in TRANSVERSE and o.frame in frames:
        x, zone = frames[o.frame]
        label = NAMES.get(p.kind, "")
        q = replace(
            q,
            frame=o.frame,
            zone_id=zone,
            plane=MemberPlane(axis=PlaneAxis.X, position_mm=x),
            name=f"{label} Fr {o.frame}" if label else q.name,
        )
        fields.append("frame")
    if o.offset_mm is not None and p.kind in TRANSVERSE and q.frame in frames:
        x = frames[q.frame][0] + o.offset_mm
        q = replace(q, plane=MemberPlane(axis=PlaneAxis.X, position_mm=x))
        if o.offset_mm:
            label = NAMES.get(p.kind, "")
            sign = "+" if o.offset_mm > 0 else "-"
            q = replace(q, name=f"{label} Fr {q.frame} {sign}{abs(o.offset_mm):.0f}")
        fields.append("offset_mm")
    if o.position_mm is not None and p.plane is not None and p.plane.axis is not PlaneAxis.X:
        q = replace(q, plane=MemberPlane(axis=p.plane.axis, position_mm=o.position_mm))
        if p.kind is MemberKind.GIRDER and q.web_height_mm:
            q = replace(q, z_max=bbox.min.z + q.web_height_mm)
        fields.append("position_mm")
    if o.thickness_mm is not None:
        q = replace(q, thickness_mm=o.thickness_mm)
        fields.append("thickness_mm")
    if o.web_height_mm is not None:
        q = replace(q, web_height_mm=o.web_height_mm)
        if p.kind is MemberKind.WEB_FRAME:
            q = replace(q, ring_depth_mm=o.web_height_mm)
        if p.kind is MemberKind.GIRDER:
            q = replace(q, z_max=bbox.min.z + o.web_height_mm)
        fields.append("web_height_mm")
    if o.profile is not None:
        prof = profiles.get(o.profile)
        q = replace(q, profile=prof, ring_depth_mm=prof.height_mm)
        fields.append("profile")
    if o.material is not None:
        q = replace(q, material=o.material)
        fields.append("material")
    return q, fields


def apply(
    plans: list[MemberPlan],
    edits: Edits,
    params: GeneratorParams,
    bbox: BoundingBox,
    grid: Grid,
) -> tuple[list[MemberPlan], dict[str, list[str]], set[str]]:
    """Plans with edits applied, the overridden fields per id, and the manual ids."""
    frames = _frame_lookup(grid)
    out: list[MemberPlan] = []
    overridden: dict[str, list[str]] = {}
    for p in plans:
        if p.id in edits.deleted:
            continue
        o = edits.overrides.get(p.id)
        if o is not None:
            p, fields = _overridden(p, o, grid, frames, bbox)
            if fields:
                overridden[p.id] = fields
        out.append(p)
    manual: set[str] = set()
    for a in edits.added.values():
        try:
            p = _added_plan(a, params, bbox, frames)
        except (EditError, KeyError):
            continue  # e.g. its frame no longer exists after a big spacing change
        o = edits.overrides.get(p.id)
        if o is not None:
            p, fields = _overridden(p, o, grid, frames, bbox)
            overridden[p.id] = fields
        out.append(p)
        manual.add(p.id)
    # A moved transverse member replaces whatever was generated on its new frame.
    taken: dict[int, str] = {}
    for p in out:
        if p.frame is not None and (p.id in manual or "frame" in overridden.get(p.id, [])):
            taken[p.frame] = p.id
    out = [p for p in out if p.frame is None or taken.get(p.frame, p.id) == p.id]
    return out, overridden, manual


def validate_add(a: AddMember, params: GeneratorParams, bbox: BoundingBox, grid: Grid) -> None:
    """Raise EditError when the addition can't be built on the current grid."""
    _added_plan(a.model_copy(update={"member_id": "check"}), params, bbox, _frame_lookup(grid))
