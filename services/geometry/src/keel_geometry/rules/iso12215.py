"""ISO 12215-5:2019 (small craft, hull construction and scantlings, part 5: design pressures,
design stresses and scantlings of monohulls), the parts needed for metal monohulls in
displacement mode.

IMPORTANT (ADR 012): the standard's text is not in this repository and was not available
while writing this. The formulas below were transcribed from memory and cross-checked
where public sources allowed (e.g. the base pressures and kAR, which theses quote).
Every function names the clause group it implements. They must be verified against the
standard before results are used for approval. Units: mm, kg, kN/m² (kPa), N/mm² (MPa),
unless a name says otherwise.

Scope limits (reported as issues by the checker): hull length LH up to 24 m, displacement
mode only (V / sqrt(LWL) < 5), flat panels (curvature factors kC = kCS = 1, conservative).
"""

from __future__ import annotations

import math

from keel_schema import DesignCategory, Material

# §7: design category factor kDC.
K_DC = {
    DesignCategory.A: 1.0,
    DesignCategory.B: 0.8,
    DesignCategory.C: 0.6,
    DesignCategory.D: 0.4,
}

# Displacement craft: dynamic load factor nCG taken at its lower limit 3 for kL.
N_CG_MIN = 3.0
N_CG_MAX = 6.0
DISPLACEMENT_MODE_MAX_SPEED_RATIO = 5.0  # V [kn] / sqrt(LWL [m])
MAX_HULL_LENGTH_M = 24.0

# kAR lower limits. ASSUMPTION (ADR 012): 0.25 for bottom and side, 0.4 for decks.
K_AR_MIN_HULL = 0.25
K_AR_MIN_DECK = 0.4

# Welded material properties (N/mm²). ASSUMPTION (ADR 012): mild steel S235 (yield 235,
# tensile 400, unaffected by welding) and aluminium 5083-H111 in the welded condition
# (yield 125, tensile 275).
MATERIALS: dict[Material, tuple[float, float]] = {
    Material.STEEL: (235.0, 400.0),
    Material.ALUMINIUM: (125.0, 275.0),
}


def k_l(x_over_lwl: float, n_cg: float = N_CG_MIN) -> float:
    """§8 longitudinal pressure distribution factor; x measured from the aft end of LWL.
    Linear from 0.167 nCG at the aft end to 1 at 0.6 LWL, then 1."""
    n = min(max(n_cg, N_CG_MIN), N_CG_MAX)
    x = min(max(x_over_lwl, 0.0), 1.0)
    return min(1.0, (1 - 0.167 * n) / 0.6 * x + 0.167 * n)


def design_area_plate_m2(b: float, length: float) -> float:
    """§8 design area of a plate panel (short side b, long side l), at most 2.5 b²."""
    return min(b * length, 2.5 * b * b) / 1e6


def design_area_stiffener_m2(s: float, lu: float) -> float:
    """§8 design area of a stiffener (spacing s, span lu), at least 0.33 lu²."""
    return max(s * lu, 0.33 * lu * lu) / 1e6


def k_ar(m_ldc_kg: float, area_m2: float, minimum: float, k_r: float = 1.0) -> float:
    """§8 area pressure reduction factor kAR = kR 0.1 mLDC^0.15 / AD^0.3, within
    [minimum, 1]. ASSUMPTION (ADR 012): kR = 1 (displacement mode)."""
    raw = k_r * 0.1 * float(m_ldc_kg**0.15) / float(area_m2**0.3)
    return min(1.0, max(minimum, raw))


def k_z(height_above_wl_mm: float, deck_above_wl_mm: float) -> float:
    """§8 vertical pressure distribution factor kZ = (Z - h) / Z for side panels."""
    if deck_above_wl_mm <= 0:
        return 0.0
    return min(1.0, max(0.0, (deck_above_wl_mm - height_above_wl_mm) / deck_above_wl_mm))


def p_bmd_base(m_ldc_kg: float) -> float:
    """§9 base bottom pressure, displacement mode: 2.4 mLDC^0.33 + 20."""
    return 2.4 * float(m_ldc_kg**0.33) + 20


def p_bm_min(m_ldc_kg: float, lwl_m: float, k_dc: float, k_l_: float, draft_m: float) -> float:
    """§9 minimum bottom pressure for plating:
    max((0.45 mLDC^0.33 + 0.9 LWL kDC) kL, 10 Tc, 7)."""
    return max((0.45 * float(m_ldc_kg**0.33) + 0.9 * lwl_m * k_dc) * k_l_, 10 * draft_m, 7.0)


def p_dm_base(lwl_m: float) -> float:
    """§9 base deck pressure: 0.35 LWL + 14.6."""
    return 0.35 * lwl_m + 14.6


P_DM_MIN = 5.0  # §9 minimum deck pressure


def p_sm_min(lwl_m: float, k_dc: float) -> float:
    """§9 minimum side pressure. ASSUMPTION (ADR 012): max(0.9 LWL kDC, 5)."""
    return max(0.9 * lwl_m * k_dc, 5.0)


def bottom_pressure(
    m_ldc_kg: float, lwl_m: float, k_dc: float, k_l_: float, k_ar_: float, draft_m: float,
    stiffener: bool = False,
) -> float:  # fmt: skip
    """§9 bottom design pressure, displacement mode. Stiffeners: minimum x 0.85."""
    minimum = p_bm_min(m_ldc_kg, lwl_m, k_dc, k_l_, draft_m)
    if stiffener:
        minimum = max(0.85 * minimum, 7.0)
    return max(p_bmd_base(m_ldc_kg) * k_ar_ * k_dc * k_l_, minimum)


def side_pressure(
    m_ldc_kg: float, lwl_m: float, k_dc: float, k_l_: float, k_ar_: float, k_z_: float
) -> float:
    """§9 side design pressure, displacement mode: the deck pressure plus kZ times the
    difference to the bottom base pressure."""
    base = p_dm_base(lwl_m) + k_z_ * (p_bmd_base(m_ldc_kg) - p_dm_base(lwl_m))
    return max(base * k_ar_ * k_dc * k_l_, p_sm_min(lwl_m, k_dc))


def deck_pressure(lwl_m: float, k_dc: float, k_l_: float, k_ar_: float) -> float:
    """§9 weather deck design pressure."""
    return max(p_dm_base(lwl_m) * k_ar_ * k_dc * k_l_, P_DM_MIN)


def bulkhead_pressure(head_m: float) -> float:
    """§11 watertight bulkhead pressure: 7 hB (hB = head of water in m)."""
    return 7.0 * head_m


def k2(aspect_ratio: float) -> float:
    """§10 panel aspect ratio factor for bending, between 0.308 (square) and 0.5 (long).
    The rational fit holds up to l/b = 2 (where it reaches ~0.5); longer panels take 0.5,
    the value of an infinitely long panel with fixed edges."""
    ar = max(aspect_ratio, 1.0)
    if ar >= 2.0:
        return 0.5
    value = (0.271 * ar**2 + 0.910 * ar - 0.554) / (ar**2 - 0.313 * ar + 1.351)
    return min(0.5, max(0.308, value))


def plate_design_stress(material: Material) -> float:
    """§10 metal plating: sigma_d = min(0.6 sigma_uw, 0.9 sigma_yw)."""
    yw, uw = MATERIALS[material]
    return min(0.6 * uw, 0.9 * yw)


def stiffener_design_stress(material: Material) -> float:
    """§11 metal stiffeners, bending: sigma_d = 0.7 sigma_yw. ASSUMPTION (ADR 012)."""
    return 0.7 * MATERIALS[material][0]


def stiffener_shear_stress(material: Material) -> float:
    """§11 metal stiffeners, shear: tau_d = 0.4 sigma_yw. ASSUMPTION (ADR 012)."""
    return 0.4 * MATERIALS[material][0]


def plate_thickness(b: float, length: float, pressure: float, sigma_d: float) -> float:
    """§10 metal plating: t = b kC sqrt(P k2 / (1000 sigma_d)), kC = 1 (flat)."""
    short, long = min(b, length), max(b, length)
    return short * math.sqrt(pressure * k2(long / short) / (1000 * sigma_d))


def section_modulus_cm3(s: float, lu: float, pressure: float, sigma_d: float) -> float:
    """§11 stiffener section modulus: SM = 83.33 kCS P s lu² 1e-9 / sigma_d (cm³), kCS = 1.
    That is a beam fixed at both ends under uniform load: M = P s lu² / 12."""
    return 83.33 * pressure * s * lu**2 * 1e-9 / sigma_d


def shear_area_cm2(s: float, lu: float, pressure: float, tau_d: float) -> float:
    """§11 stiffener web shear area: AW = 5 P s lu 1e-6 / tau_d (cm²), from V = P s lu / 2."""
    return 5 * pressure * s * lu * 1e-6 / tau_d
