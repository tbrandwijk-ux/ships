"""Section properties of a stiffener with its attached plating.

The section is a stack of rectangles measured from the plating's outer face: the attached
plate (effective width x plate thickness), the web, and the flange or bulb (see
``profiles.flange``). The rule checks use the smallest section modulus (at the extreme fibre
farthest from the neutral axis, normally the flange) and the web area for shear.
"""

from __future__ import annotations

from dataclasses import dataclass

from keel_schema import Profile

from keel_geometry.structure import profiles

# ASSUMPTION (ADR 012): effective width of attached metal plating = min(spacing, 40 t).
EFFECTIVE_WIDTH_FACTOR = 40.0


@dataclass(frozen=True)
class Rect:
    width: float  # mm, across the web
    height: float  # mm, along the web
    bottom: float  # mm, from the plating's outer face


@dataclass(frozen=True)
class Section:
    area_mm2: float
    neutral_axis_mm: float
    inertia_mm4: float
    sm_min_cm3: float
    web_area_cm2: float


def properties(rects: list[Rect], web: Rect) -> Section:
    area = sum(r.width * r.height for r in rects)
    na = sum(r.width * r.height * (r.bottom + r.height / 2) for r in rects) / area
    inertia = sum(
        r.width * r.height**3 / 12 + r.width * r.height * (r.bottom + r.height / 2 - na) ** 2
        for r in rects
    )
    top = max(r.bottom + r.height for r in rects)
    extreme = max(na, top - na)
    return Section(
        area_mm2=area,
        neutral_axis_mm=na,
        inertia_mm4=inertia,
        sm_min_cm3=inertia / extreme / 1000,
        web_area_cm2=web.width * web.height / 100,
    )


def effective_width(spacing: float, plate_t: float) -> float:
    return min(spacing, EFFECTIVE_WIDTH_FACTOR * plate_t)


def profile_section(profile: Profile, plate_t: float, spacing: float) -> Section:
    """A catalogue profile on plating. The web runs from the plating to the flange."""
    fl = profiles.flange(profile)
    h, tw = profile.height_mm, profile.web_thickness_mm
    plate = Rect(effective_width(spacing, plate_t), plate_t, 0.0)
    tf = fl.thickness_mm if fl else 0.0
    web = Rect(tw, h - tf, plate_t)
    rects = [plate, web]
    if fl is not None:
        rects.append(Rect(fl.width_mm, tf, plate_t + h - tf))
    return properties(rects, web)


def web_plate_section(height: float, thickness: float, plate_t: float, spacing: float) -> Section:
    """A plate web without face plate (web frames and girders as generated) on plating."""
    plate = Rect(effective_width(spacing, plate_t), plate_t, 0.0)
    web = Rect(thickness, height, plate_t)
    return properties([plate, web], web)
