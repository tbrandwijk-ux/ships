"""Frame connections (ADR 022): split an ordinary frame ring into floor, side frame and deck
beam, joined by brackets, butt-welded, or left as one continuous ring.

Defaults follow MGN 628 Part 4 (steel and aluminium construction, small vessels): plate floors
at every transverse frame (4.4.1), frames bracketed to deck beams and to floors / tank tops
(4.8.4, 4.12.1). Bracket arm: at least 2x the stiffener depth (ICS rules for large yachts,
612.3); we use ``bracket_arm_factor`` x the frame profile height, default 2.5x (ASSUMPTION).
Bracket thickness = frame web thickness, at least 6 mm (ASSUMPTION). Floor top = girder top,
i.e. the tank-top level (ASSUMPTION).
"""

from __future__ import annotations

from dataclasses import replace

from keel_schema import (
    BoundingBox,
    ConnectionType,
    GeneratorParams,
    Joint,
    MemberKind,
    MemberOverride,
)

from keel_geometry.structure.plan import MemberPlan

MIN_BRACKET_T_MM = 6.0


def connection(
    params: GeneratorParams, frame: int, joint: Joint, override: MemberOverride | None = None
) -> ConnectionType:
    """Connection type at one joint of one frame: a hand edit of that frame wins, then the
    last matching range, then the default."""
    if override is not None:
        own = override.deck_connection if joint is Joint.DECK else override.bottom_connection
        if own is not None:
            return own
    out = params.deck_connection if joint is Joint.DECK else params.bottom_connection
    for r in params.connection_ranges:
        if r.joint is joint and r.from_frame <= frame <= r.to_frame:
            out = r.type
    return out


def _round10(v: float) -> float:
    return round(v / 10) * 10


def expand(
    plans: list[MemberPlan],
    params: GeneratorParams,
    bbox: BoundingBox,
    overrides: dict[str, MemberOverride] | None = None,
) -> list[MemberPlan]:
    """Replace every ordinary frame that is not one continuous ring by its parts. Every
    frame (split or not) records its connection types for the member card."""
    overrides = overrides or {}
    out: list[MemberPlan] = []
    floor_h = params.floor_height_mm or params.girder_height_mm or 500.0
    floor_top = bbox.min.z + floor_h
    floor_t = params.floor_thickness_mm or params.bulkhead_thickness_mm or 8.0
    for p in plans:
        if p.kind is not MemberKind.FRAME or p.frame is None or p.profile is None:
            out.append(p)
            continue
        o = overrides.get(p.id)
        deck = connection(params, p.frame, Joint.DECK, o)
        bottom = connection(params, p.frame, Joint.BOTTOM, o)
        p = replace(p, deck_connection=deck, bottom_connection=bottom)
        assert p.profile is not None
        if deck is ConnectionType.CONTINUOUS and bottom is ConnectionType.CONTINUOUS:
            out.append(p)
            continue
        base = replace(
            p,
            split_deck=deck is not ConnectionType.CONTINUOUS,
            split_bottom=bottom is not ConnectionType.CONTINUOUS,
            floor_top_z=floor_top,
        )
        n = p.frame
        out.append(replace(base, part="side"))
        if base.split_deck:
            out.append(
                replace(
                    base,
                    id=f"beam:{n}",
                    kind=MemberKind.DECK_BEAM,
                    name=f"Deck beam Fr {n}",
                    part="beam",
                )
            )
        if base.split_bottom:
            out.append(
                replace(
                    base,
                    id=f"floor:{n}",
                    kind=MemberKind.FLOOR,
                    name=f"Floor Fr {n}",
                    part="floor",
                    profile=None,
                    thickness_mm=floor_t,
                    ring_depth_mm=None,
                    web_height_mm=floor_h,
                )
            )
        arm = _round10(params.bracket_arm_factor * p.profile.height_mm)
        t = max(MIN_BRACKET_T_MM, p.profile.web_thickness_mm)
        for joint, typ, part, label in (
            (Joint.DECK, deck, "bracket_deck", "deck"),
            (Joint.BOTTOM, bottom, "bracket_bottom", "floor"),
        ):
            if typ is ConnectionType.BRACKET:
                out.append(
                    replace(
                        base,
                        id=f"bkt:{joint.value}:{n}",
                        kind=MemberKind.BRACKET,
                        name=f"Brackets {label} Fr {n}",
                        part=part,
                        profile=None,
                        thickness_mm=t,
                        arm_mm=arm,
                    )
                )
    return out
