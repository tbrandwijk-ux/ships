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
    Bound,
    BoundingBox,
    GeneratorParams,
    Grid,
    MemberKind,
    MemberOverride,
    MemberPlane,
    MemberTemplate,
    PlaneAxis,
)

from keel_geometry import grid as gridlib
from keel_geometry.structure import profiles
from keel_geometry.structure.plan import MemberPlan

TRANSVERSE = {MemberKind.FRAME, MemberKind.WEB_FRAME, MemberKind.BULKHEAD}
NAMES = {
    MemberKind.FRAME: "Frame",
    MemberKind.WEB_FRAME: "Web frame",
    MemberKind.BULKHEAD: "Bulkhead",
    MemberKind.LONGITUDINAL: "Longitudinal",
    MemberKind.GIRDER: "Girder",
}


PLACE_FIELDS = ("frame", "offset_mm", "position_mm")
# Members that can get lightening holes (ADR 024).
HOLED = {MemberKind.FLOOR, MemberKind.WEB_FRAME}


class EditError(ValueError):
    pass


@dataclass
class KindOverride:
    """Changes to every member of a kind (ADR 030), with the order they were made in."""

    order: int
    kind: MemberKind
    body: str | None
    changes: MemberOverride


@dataclass
class Edits:
    overrides: dict[str, MemberOverride] = field(default_factory=dict)
    deleted: set[str] = field(default_factory=set)
    added: dict[str, AddMember] = field(default_factory=dict)
    templates: dict[str, MemberTemplate] = field(default_factory=dict)
    kind_overrides: list[KindOverride] = field(default_factory=list)
    # When each field of a member override was last set, to order it against kind overrides.
    field_order: dict[str, dict[str, int]] = field(default_factory=dict)
    counter: int = 0

    def override(self, member_id: str, changes: MemberOverride) -> None:
        current = self.overrides.get(member_id, MemberOverride())
        values = changes.model_dump(exclude_none=True)
        merged = MemberOverride.model_validate({**current.model_dump(exclude_none=True), **values})
        self.overrides[member_id] = merged
        self.counter += 1
        order = self.field_order.setdefault(member_id, {})
        for f in values:
            order[f] = self.counter

    def override_kind(self, kind: MemberKind, body: str | None, changes: MemberOverride) -> None:
        values = changes.model_dump(exclude_none=True)
        if any(f in PLACE_FIELDS for f in values):
            raise EditError("A change to a whole kind can't move members (frame or position).")
        if not values:
            raise EditError("No change given.")
        self.counter += 1
        self.kind_overrides.append(KindOverride(self.counter, kind, body, changes))

    def effective(self, member_id: str, kind: MemberKind, body: str) -> MemberOverride | None:
        """The member's own override merged with the kind overrides that reach it; per field
        the most recent change wins."""
        own = self.overrides.get(member_id)
        kinds = [k for k in self.kind_overrides if k.kind is kind and k.body in (None, body)]
        if not kinds:
            return own
        best: dict[str, tuple[int, object]] = {}
        for k in kinds:
            for f, v in k.changes.model_dump(exclude_none=True).items():
                if f not in best or best[f][0] < k.order:
                    best[f] = (k.order, v)
        if own is not None:
            order = self.field_order.get(member_id, {})
            for f, v in own.model_dump(exclude_none=True).items():
                o = order.get(f, 0)
                if f not in best or best[f][0] < o:
                    best[f] = (o, v)
        return MemberOverride.model_validate({f: v for f, (_, v) in best.items()})

    def own_fields(self, member_id: str) -> set[str]:
        own = self.overrides.get(member_id)
        return set(own.model_dump(exclude_none=True)) if own else set()

    def detail(self, member_id: str) -> MemberOverride:
        """A member's hand changes without its place (frame, offset, position): what a copy
        or a template carries (ADR 025)."""
        o = self.overrides.get(member_id, MemberOverride())
        return o.model_copy(update={f: None for f in PLACE_FIELDS})

    def copy(self, member_id: str, targets: list[str]) -> None:
        changes = self.detail(member_id)
        for t in targets:
            if t != member_id:
                self.override(t, changes)

    def save_template(self, name: str, member_id: str, kind: MemberKind) -> None:
        changes = self.detail(member_id)
        if not changes.model_dump(exclude_none=True):
            raise EditError("This member has no changes to save as a template.")
        self.templates[name] = MemberTemplate(name=name, member_kind=kind, changes=changes)

    def apply_template(self, name: str, targets: list[str]) -> None:
        t = self.templates.get(name)
        if t is None:
            raise EditError(f"Unknown template '{name}'.")
        for target in targets:
            self.override(target, t.changes)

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


PLATE_NAMES = {
    PlaneAxis.X: "Bulkhead",
    PlaneAxis.Y: "Longitudinal bulkhead",
    PlaneAxis.Z: "Platform",
}


def _added_plan(
    a: AddMember,
    params: GeneratorParams,
    bbox: BoundingBox,
    frames: dict[int, tuple[float, str]],
    planes: dict[str, MemberPlane] | None = None,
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

    bounds = _bounds(a, frames, plane, planes or {})
    if bounds.x_range is not None:
        x_range = bounds.x_range
    if bounds.z_max is not None:
        z_max = bounds.z_max if z_max is None else min(z_max, bounds.z_max)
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
        y_range=bounds.y_range,
        z_min=bounds.z_min,
        **base,  # type: ignore[arg-type]
    )


@dataclass(frozen=True)
class _Box:
    x_range: tuple[float, float] | None
    y_range: tuple[float, float] | None
    z_min: float | None
    z_max: float | None


# The plane axis a referenced member must lie on to give each bound.
BOUND_AXIS = {
    Bound.FROM_FRAME: PlaneAxis.X,
    Bound.TO_FRAME: PlaneAxis.X,
    Bound.Y_MIN: PlaneAxis.Y,
    Bound.Y_MAX: PlaneAxis.Y,
    Bound.Z_MIN: PlaneAxis.Z,
    Bound.Z_MAX: PlaneAxis.Z,
}


def _bound_values(
    a: AddMember, frames: dict[int, tuple[float, str]], planes: dict[str, MemberPlane]
) -> dict[Bound, float | None]:
    """Each bound as a coordinate (mm): from a referenced member's moulded plane, else the
    numeric field. Raises EditError for an unknown frame or a reference on the wrong plane.
    A reference to a member that no longer exists is ignored here; ``validate_add`` rejects
    it when the member is placed."""
    out: dict[Bound, float | None] = {}
    for f, bound in ((a.from_frame, Bound.FROM_FRAME), (a.to_frame, Bound.TO_FRAME)):
        if f is not None and f not in frames:
            raise EditError(f"Frame {f} is not in the frame table.")
        out[bound] = frames[f][0] if f is not None else None
    out[Bound.Y_MIN], out[Bound.Y_MAX] = a.y_min_mm, a.y_max_mm
    out[Bound.Z_MIN], out[Bound.Z_MAX] = a.z_min_mm, a.z_max_mm
    for bound, ref in a.bound_refs.items():
        ref_plane = planes.get(ref)
        if ref_plane is None:
            continue
        if ref_plane.axis is not BOUND_AXIS[bound]:
            raise EditError(
                f"Member {ref} lies on an {ref_plane.axis.value} plane and can't give "
                f"bound {bound.value}."
            )
        out[bound] = ref_plane.position_mm
    return out


def _bounds(
    a: AddMember,
    frames: dict[int, tuple[float, str]],
    plane: MemberPlane,
    planes: dict[str, MemberPlane],
) -> _Box:
    """The bounding box of a bounded member. Raises
    EditError when the bounds are empty or lie along the member's own normal."""
    v = _bound_values(a, frames, planes)
    for bound, value in v.items():
        if value is not None and BOUND_AXIS[bound] is plane.axis:
            raise EditError(
                f"A member on an {plane.axis.value} plane can't be bounded in {plane.axis.value}."
            )

    def pair(lo: Bound, hi: Bound, message: str) -> tuple[float, float] | None:
        if v[lo] is None and v[hi] is None:
            return None
        x0 = v[lo] if v[lo] is not None else -_BIG
        x1 = v[hi] if v[hi] is not None else _BIG
        assert x0 is not None and x1 is not None
        if x1 <= x0:
            raise EditError(message)
        return (x0, x1)

    x_range = pair(Bound.FROM_FRAME, Bound.TO_FRAME, "Fore bound must lie forward of the aft one.")
    y_range = pair(Bound.Y_MIN, Bound.Y_MAX, "y max must be larger than y min.")
    pair(Bound.Z_MIN, Bound.Z_MAX, "z max must be larger than z min.")
    z_min, z_max = v[Bound.Z_MIN], v[Bound.Z_MAX]
    return _Box(x_range, y_range, z_min, z_max)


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
    if o.arm_mm is not None and p.kind is MemberKind.BRACKET:
        q = replace(q, arm_mm=o.arm_mm)
        fields.append("arm_mm")
    if o.hole_diameter_mm is not None and p.kind in HOLED:
        q = replace(q, hole_diameter_mm=o.hole_diameter_mm or None)
        fields.append("hole_diameter_mm")
    if o.hole_spacing_mm is not None and p.kind in HOLED:
        q = replace(q, hole_spacing_mm=o.hole_spacing_mm)
        fields.append("hole_spacing_mm")
    if o.corner_radius_mm is not None and p.kind is MemberKind.WEB_FRAME:
        q = replace(q, corner_radius_mm=o.corner_radius_mm or None)
        fields.append("corner_radius_mm")
    if o.snipe_angle_deg is not None and p.profile is not None:
        q = replace(q, snipe_angle_deg=o.snipe_angle_deg or None)
        fields.append("snipe_angle_deg")
    if o.snipe_toe_mm is not None and p.profile is not None:
        q = replace(q, snipe_toe_mm=o.snipe_toe_mm)
        fields.append("snipe_toe_mm")
    if o.cutouts is not None and p.plane is not None:
        q = replace(
            q,
            cutouts=tuple(
                (c.u_mm, c.v_mm, c.width_mm, c.height_mm, c.radius_mm) for c in o.cutouts
            ),
        )
        fields.append("cutouts")
    if p.kind is MemberKind.FRAME:
        # Applied by connections.expand, which reads the override itself.
        fields += [f for f in ("deck_connection", "bottom_connection") if getattr(o, f)]
    if p.kind is MemberKind.FLOOR and o.web_height_mm is not None:
        q = replace(q, floor_top_z=bbox.min.z + o.web_height_mm)
    return q, fields


def _own(fields: list[str], edits: Edits, member_id: str) -> list[str]:
    """Fields the member itself overrides: only those mark it as changed by hand (a kind
    change is shown in the feature list, not on every member)."""
    own = edits.own_fields(member_id)
    return [f for f in fields if f in own]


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
        o = edits.effective(p.id, p.kind, p.body)
        if o is not None:
            p, fields = _overridden(p, o, grid, frames, bbox)
            fields = _own(fields, edits, p.id)
            if fields:
                overridden[p.id] = fields
        out.append(p)
    manual: set[str] = set()
    planes = {p.id: p.plane for p in out if p.plane is not None}
    for a in edits.added.values():
        try:
            p = _added_plan(a, params, bbox, frames, planes)
        except (EditError, KeyError):
            continue  # e.g. its frame no longer exists after a big spacing change
        o = edits.effective(p.id, p.kind, p.body)
        if o is not None:
            p, fields = _overridden(p, o, grid, frames, bbox)
            overridden[p.id] = _own(fields, edits, p.id)
        out.append(p)
        manual.add(p.id)
        if p.plane is not None:
            planes[p.id] = p.plane
    # A moved transverse member replaces whatever was generated on its new frame.
    taken: dict[int, str] = {}
    for p in out:
        if p.frame is not None and (p.id in manual or "frame" in overridden.get(p.id, [])):
            taken[p.frame] = p.id
    out = [p for p in out if p.frame is None or taken.get(p.frame, p.id) == p.id]
    return out, overridden, manual


def apply_parts(
    plans: list[MemberPlan],
    before: set[str],
    edits: Edits,
    overridden: dict[str, list[str]],
    grid: Grid,
    bbox: BoundingBox,
) -> list[MemberPlan]:
    """Apply overrides to the parts that ``connections.expand`` made (deck beams, floors,
    brackets: ids not in ``before``), so every member can be edited (ADR 023). A floor with
    another height moves the floor top of its whole frame ring."""
    frames = _frame_lookup(grid)
    out: list[MemberPlan] = []
    floor_top: dict[int, float] = {}
    for p in plans:
        o = edits.effective(p.id, p.kind, p.body) if p.id not in before else None
        if o is not None:
            p, fields = _overridden(p, o, grid, frames, bbox)
            fields = _own(fields, edits, p.id)
            if fields:
                overridden[p.id] = fields
            if p.kind is MemberKind.FLOOR and p.frame is not None and p.floor_top_z is not None:
                floor_top[p.frame] = p.floor_top_z
        out.append(p)
    if floor_top:
        out = [
            replace(p, floor_top_z=floor_top[p.frame])
            if p.frame in floor_top and p.part is not None
            else p
            for p in out
        ]
    return out


def validate_add(
    a: AddMember,
    params: GeneratorParams,
    bbox: BoundingBox,
    grid: Grid,
    existing: list[MemberPlan] | None = None,
) -> None:
    """Raise EditError when the addition can't be built on the current grid, or refers to a
    member that isn't in ``existing`` (the current plans, after edits)."""
    planes = {p.id: p.plane for p in existing or [] if p.plane is not None}
    if existing is not None:
        missing = [ref for ref in a.bound_refs.values() if ref not in planes]
        if missing:
            raise EditError(f"Unknown member(s) to bound by: {', '.join(missing)}.")
    _added_plan(
        a.model_copy(update={"member_id": "check"}), params, bbox, _frame_lookup(grid), planes
    )
