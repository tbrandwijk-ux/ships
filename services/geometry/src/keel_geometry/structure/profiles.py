"""Stiffener profile catalogue.

Nominal dimensions of common marine profiles (mm). Bulb flats follow the usual
EN 10067 series; angles are unequal angles as used on ships; flat bars are common sizes.
Bulb dimensions are nominal (height x web thickness). The bulb is modelled as an equivalent
rectangle (see ``flange``), used both for the solid and for section properties.
"""

from __future__ import annotations

from dataclasses import dataclass

from keel_schema import Profile, ProfileType

_HP = [
    (80, 5), (100, 6), (120, 6), (140, 7), (160, 8), (180, 8), (200, 9), (220, 10),
    (240, 10), (260, 11), (280, 11), (300, 12), (320, 12), (340, 12), (370, 13),
    (400, 14), (430, 15),
]  # fmt: skip
_L = [
    (75, 50, 6), (100, 65, 7), (100, 75, 8), (120, 80, 8), (125, 75, 10), (150, 90, 10),
    (200, 100, 10), (200, 100, 12), (250, 90, 12),
]  # fmt: skip
_FB = [
    (40, 4), (50, 5), (60, 5), (60, 6), (80, 6), (80, 8), (90, 8), (100, 6), (100, 8), (100, 10),
    (120, 8), (120, 10), (120, 12), (150, 10), (150, 12), (200, 12), (200, 15),
]  # fmt: skip
_T = [
    (50, 4, 18, 4), (220, 5, 80, 10),
    (250, 10, 100, 12), (300, 10, 120, 12), (350, 11, 150, 14), (400, 12, 150, 15),
    (500, 12, 200, 16), (600, 13, 200, 18),
]  # fmt: skip


def _catalogue() -> dict[str, Profile]:
    out: dict[str, Profile] = {}
    for h, t in _HP:
        p = Profile(designation=f"HP {h}x{t}", type=ProfileType.HP, height_mm=h, web_thickness_mm=t)
        out[p.designation] = p
    for h, b, t in _L:
        p = Profile(
            designation=f"L {h}x{b}x{t}",
            type=ProfileType.L,
            height_mm=h,
            web_thickness_mm=t,
            flange_width_mm=b,
            flange_thickness_mm=t,
        )
        out[p.designation] = p
    for h, t in _FB:
        p = Profile(designation=f"FB {h}x{t}", type=ProfileType.FB, height_mm=h, web_thickness_mm=t)
        out[p.designation] = p
    for h, tw, b, tf in _T:
        p = Profile(
            designation=f"T {h}x{tw}+{b}x{tf}",
            type=ProfileType.T,
            height_mm=h,
            web_thickness_mm=tw,
            flange_width_mm=b,
            flange_thickness_mm=tf,
        )
        out[p.designation] = p
    return out


CATALOGUE: dict[str, Profile] = _catalogue()


def get(designation: str) -> Profile:
    try:
        return CATALOGUE[designation]
    except KeyError as exc:
        raise KeyError(f"Unknown profile '{designation}'.") from exc


def smallest_with_height(kind: ProfileType, min_height_mm: float) -> Profile:
    """Smallest profile of a type whose height is at least min_height (else the largest)."""
    options = sorted(
        (p for p in CATALOGUE.values() if p.type is kind),
        key=lambda p: (p.height_mm, p.web_thickness_mm),
    )
    for p in options:
        if p.height_mm >= min_height_mm:
            return p
    return options[-1]


@dataclass(frozen=True)
class Flange:
    """Rectangle on top of the web: width across the web, thickness along the web height.
    ``symmetric``: centred on the web (T); otherwise to one side of it (L, HP)."""

    width_mm: float
    thickness_mm: float
    symmetric: bool


# ASSUMPTION (ADR 010): an HP bulb is an equivalent rectangle 3.5 tw wide and 0.12 h deep.
# That adds ~0.3 h tw of area to the web, which matches EN 10067 bulb areas within ~10 %.
HP_BULB_WIDTH_FACTOR = 3.5
HP_BULB_DEPTH_FACTOR = 0.12


def flange(p: Profile) -> Flange | None:
    if p.type is ProfileType.HP:
        return Flange(
            HP_BULB_WIDTH_FACTOR * p.web_thickness_mm, HP_BULB_DEPTH_FACTOR * p.height_mm, False
        )
    if p.type in (ProfileType.L, ProfileType.T):
        assert p.flange_width_mm is not None and p.flange_thickness_mm is not None
        return Flange(p.flange_width_mm, p.flange_thickness_mm, p.type is ProfileType.T)
    return None
