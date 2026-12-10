"""Generated members are cut around hand-placed plates (ADR 015).

A plate placed by hand (a transverse or longitudinal bulkhead, or a platform) is continuous.
Generated frames, web frames, longitudinals and girders that cross it become intercostal:
the plate's slab is cut out of their moulded face before extrusion, so solids don't overlap
and weights don't count the crossing twice.

ASSUMPTION (to confirm with the client): a placed plate is always continuous and generated
stiffening is always intercostal at it. Generated bulkheads, shell and deck plating are not
cut; they win over a placed plate.
"""

from __future__ import annotations

from dataclasses import replace

from keel_schema import MemberKind, PlaneAxis

from keel_geometry.structure.plan import MemberPlan

CUT_KINDS = {MemberKind.FRAME, MemberKind.WEB_FRAME, MemberKind.LONGITUDINAL, MemberKind.GIRDER}
_BIG = 1e7
_AXIS = {PlaneAxis.X: 0, PlaneAxis.Y: 1, PlaneAxis.Z: 2}

Box = tuple[float, float, float, float, float, float]  # x0, x1, y0, y1, z0, z1 (mm)


def slab(p: MemberPlan) -> Box:
    """The box a planar plate occupies: its thickness interval along the plane normal (the
    same interval geometry.py extrudes over) and its bounds in the plane."""
    assert p.plane is not None
    t = p.thickness_mm or 10.0
    pos = p.plane.position_mm
    lo, hi = (
        (pos - t / 2, pos + t / 2)
        if p.side == 0
        else ((pos, pos + t) if p.side > 0 else (pos - t, pos))
    )
    x0, x1 = p.x_range or (-_BIG, _BIG)
    y0, y1 = p.y_range or (-_BIG, _BIG)
    z0 = p.z_min if p.z_min is not None else -_BIG
    z1 = p.z_max if p.z_max is not None else _BIG
    ranges = [[x0, x1], [y0, y1], [z0, z1]]
    ranges[_AXIS[p.plane.axis]] = [lo, hi]
    return (ranges[0][0], ranges[0][1], ranges[1][0], ranges[1][1], ranges[2][0], ranges[2][1])


def _crosses(box: Box, q: MemberPlan) -> bool:
    """Whether q's moulded plane passes through the box, inside q's own x range."""
    assert q.plane is not None
    i = _AXIS[q.plane.axis]
    lo, hi = box[2 * i], box[2 * i + 1]
    if not lo < q.plane.position_mm < hi:
        return False
    if q.x_range is not None and i != 0:
        return box[0] < q.x_range[1] and q.x_range[0] < box[1]
    return True


def trim(plans: list[MemberPlan], manual: set[str]) -> list[MemberPlan]:
    """Plans with the slabs of hand-placed plates added as cuts to the generated stiffening
    they cross."""
    slabs = [
        (p.plane.axis, slab(p))
        for p in plans
        if p.id in manual and p.kind is MemberKind.BULKHEAD and p.plane is not None
    ]
    if not slabs:
        return plans
    out: list[MemberPlan] = []
    for q in plans:
        if q.id in manual or q.kind not in CUT_KINDS or q.plane is None:
            out.append(q)
            continue
        cuts = tuple(b for axis, b in slabs if axis is not q.plane.axis and _crosses(b, q))
        out.append(replace(q, cuts=q.cuts + cuts) if cuts else q)
    return out
