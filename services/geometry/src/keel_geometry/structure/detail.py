"""Detailing of generated members (ADR 040): slots, drain holes and weld scallops.

- Slots: where a longitudinal passes through a frame, web frame or floor, the transverse web
  gets a slot from the shell, as wide as the profile plus clearance and as deep as the
  profile plus clearance. ASSUMPTION: open slot without collar plate; clearance 2 mm per
  side, 20 mm over the profile height (common for HP and angle bars; Cadmatic and AVEVA
  ship slot catalogues with similar defaults). Watertight bulkheads get a slot with a
  collar plate only when ``collars`` is on (ADR 042); otherwise the longitudinal is counted
  as an open penetration.
- Drain holes: semicircles at the shell in plate floors, one per bay between girders and
  bottom longitudinals, or every 600 mm where there are no bottom longitudinals.
- Weld scallops: semicircles at the shell in plate floors where a girder meets the shell,
  so the girder's shell weld runs through.

Positions are decided here from the plans; geometry.py cuts them out of the section face.
"""

from __future__ import annotations

import itertools
from dataclasses import replace

from keel_schema import GeneratorParams, MemberKind, PlaneAxis

from keel_geometry.structure.plan import MemberPlan

SLOT_CLEARANCE_MM = 2.0  # ASSUMPTION: per side
SLOT_DEPTH_CLEARANCE_MM = 20.0  # ASSUMPTION: over the profile height
DRAIN_SPACING_MM = 600.0  # ASSUMPTION: without bottom longitudinals
DRAIN_KEEP_OFF_MM = 150.0  # no drain hole this close to a girder or longitudinal

SLOTTED = {MemberKind.FRAME, MemberKind.WEB_FRAME, MemberKind.FLOOR}


def _covers(q: MemberPlan, x: float) -> bool:
    return q.x_range is None or q.x_range[0] - 1 <= x <= q.x_range[1] + 1


def _longs(plans: list[MemberPlan]) -> list[MemberPlan]:
    return [
        q
        for q in plans
        if q.kind is MemberKind.LONGITUDINAL
        and q.profile is not None
        and q.plane is not None
        and q.plane.axis is not PlaneAxis.X
    ]


def open_penetrations(plans: list[MemberPlan], params: GeneratorParams) -> int:
    """Longitudinals passing a watertight bulkhead without a collar (ADR 042)."""
    if params.collars:
        return 0
    longs = _longs(plans)
    return sum(
        1
        for p in plans
        if p.kind is MemberKind.BULKHEAD and p.plane is not None and p.plane.axis is PlaneAxis.X
        for q in longs
        if q.body == p.body and _covers(q, p.plane.position_mm)
    )


def detail(plans: list[MemberPlan], params: GeneratorParams) -> list[MemberPlan]:
    longs = _longs(plans)
    slotted = SLOTTED | ({MemberKind.BULKHEAD} if params.collars else set())
    girders = sorted(
        q.plane.position_mm
        for q in plans
        if q.kind is MemberKind.GIRDER and q.plane is not None and q.plane.axis is PlaneAxis.Y
    )
    out: list[MemberPlan] = []
    for p in plans:
        if p.kind not in slotted or p.plane is None or p.plane.axis is not PlaneAxis.X:
            out.append(p)
            continue
        x = p.plane.position_mm
        crossing = [q for q in longs if q.body == p.body and _covers(q, x)]
        slots: tuple[tuple[str, float, float, float, float, float], ...] = ()
        collar = p.kind is MemberKind.BULKHEAD
        if params.slots or collar:
            clearance = (
                params.slot_clearance_mm
                if params.slot_clearance_mm is not None
                else SLOT_CLEARANCE_MM
            )
            over = SLOT_DEPTH_CLEARANCE_MM if clearance >= SLOT_CLEARANCE_MM else 10.0
            slots = tuple(
                (
                    q.plane.axis.value,
                    q.plane.position_mm,
                    _slot_width(q, clearance) / 2,
                    q.ring_start_mm + q.profile.height_mm + over,
                    # A y-plane longitudinal that covers only part of the height (bottom or
                    # deck, ADR 044) is slotted only there.
                    q.z_min if q.z_min is not None else -1e7,
                    q.z_max if q.z_max is not None else 1e7,
                )
                for q in crossing
                if q.plane is not None and q.profile is not None
            )
        is_floor = (
            p.kind is MemberKind.FLOOR or p.part == "floor" or p.fill_below_z is not None
        ) and not p.id.startswith("wtfloor:")
        drains: tuple[float, ...] = ()
        scallops: tuple[float, ...] = ()
        if is_floor and p.body == "hull":
            bottom = sorted(
                q.plane.position_mm for q in crossing if q.plane and q.plane.axis is PlaneAxis.Y
            )
            if params.drain_hole_radius_mm > 0:
                drains = _drain_positions(sorted({*girders, *bottom}), bool(bottom))
            if params.scallop_radius_mm > 0:
                scallops = tuple(girders)
        out.append(
            replace(
                p,
                slots=slots,
                collar=collar,
                collar_lap_mm=params.collar_lap_mm if collar else None,
                collar_thickness_mm=params.collar_thickness_mm if collar else None,
                drains=drains,
                drain_radius_mm=params.drain_hole_radius_mm or None,
                scallops=scallops,
                scallop_radius_mm=params.scallop_radius_mm or None,
            )
        )
    return out


def _slot_width(q: MemberPlan, clearance: float = SLOT_CLEARANCE_MM) -> float:
    assert q.profile is not None
    widest = max(q.profile.web_thickness_mm, q.profile.flange_width_mm or 0.0)
    return widest + 2 * clearance


def _drain_positions(
    obstacles: list[float], with_longs: bool, half: float = 20000.0
) -> tuple[float, ...]:
    """One hole midway in each bay between obstacles, out to the floor's ends; without
    bottom longitudinals every DRAIN_SPACING_MM. Holes outside the floor are skipped by the
    geometry (no shell there)."""
    if with_longs and len(obstacles) > 1:
        mids = [(a + b) / 2 for a, b in itertools.pairwise(obstacles)]
        step = obstacles[1] - obstacles[0]
        mids += [obstacles[0] - step / 2, obstacles[-1] + step / 2]
        return tuple(sorted(mids))
    out = []
    k = 0
    while (k + 0.5) * DRAIN_SPACING_MM < half:
        for y in ((k + 0.5) * DRAIN_SPACING_MM, -(k + 0.5) * DRAIN_SPACING_MM):
            if all(abs(y - o) > DRAIN_KEEP_OFF_MM for o in obstacles):
                out.append(y)
        k += 1
    return tuple(sorted(out))
