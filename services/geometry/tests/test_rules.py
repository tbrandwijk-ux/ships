"""Rule check (ISO 12215-5, ADR 012): formulas against hand calculations, section
properties, hydrostatics and the API."""

from pathlib import Path

import pytest
from build123d import import_step
from fastapi.testclient import TestClient
from keel_geometry.app import create_app
from keel_geometry.rules import iso12215 as iso
from keel_geometry.rules import sections
from keel_geometry.rules.hydrostatics import hydrostatics
from keel_geometry.slicing import triangulate
from keel_geometry.store import ShellStore
from keel_geometry.structure import profiles
from keel_schema import DesignCategory, Material, RuleReport

# ---- hand calculation 1: steel bottom plating ---------------------------------------------
# mLDC 38 000 kg, LWL 19.75 m, category A, panel 500 x 1000 mm at x = 0.3 LWL, Tc 1.04 m,
# steel S235. Worked by hand:
#   P_BMD_BASE = 2.4 x 38000^0.33 + 20         = 2.4 x 32.46 + 20         = 97.90 kN/m²
#   kL         = (1 - 0.167 x 3) / 0.6 x 0.3 + 0.501                    = 0.7505
#   AD         = min(0.5 x 1.0, 2.5 x 0.5²)                             = 0.5 m²
#   kAR        = 0.1 x 38000^0.15 / 0.5^0.3    = 0.1 x 4.8637 / 0.8123   = 0.5988
#   P          = 97.90 x 0.5988 x 1.0 x 0.7505                         = 43.99 kN/m²
#   minimum    = max((0.45 x 32.46 + 0.9 x 19.75) x 0.7505, 10.4, 7)    = 24.30 kN/m²
#   k2 (AR 2)  = 0.5 (l/b >= 2; the fit gives 0.4974 there)
#   sigma_d    = min(0.6 x 400, 0.9 x 235)                              = 211.5 N/mm²
#   t          = 500 x sqrt(43.99 x 0.5 / (1000 x 211.5))             = 5.099 mm
HAND_1 = {"p_base": 97.90, "k_l": 0.7505, "k_ar": 0.5988, "p": 43.99, "k2": 0.5, "t": 5.099}


def test_hand_calculation_steel_bottom_plate() -> None:
    m, lwl = 38_000.0, 19.75
    k_dc = iso.K_DC[DesignCategory.A]
    k_l = iso.k_l(0.3)
    k_ar = iso.k_ar(m, iso.design_area_plate_m2(500, 1000), iso.K_AR_MIN_HULL)
    p = iso.bottom_pressure(m, lwl, k_dc, k_l, k_ar, 1.04)
    t = iso.plate_thickness(500, 1000, p, iso.plate_design_stress(Material.STEEL))
    assert iso.p_bmd_base(m) == pytest.approx(HAND_1["p_base"], rel=0.02)
    assert k_l == pytest.approx(HAND_1["k_l"], rel=0.02)
    assert k_ar == pytest.approx(HAND_1["k_ar"], rel=0.02)
    assert p == pytest.approx(HAND_1["p"], rel=0.02)
    assert iso.k2(2.0) == pytest.approx(HAND_1["k2"], rel=0.02)
    assert t == pytest.approx(HAND_1["t"], rel=0.02)


# ---- hand calculation 2: aluminium flat-bar stiffener ---------------------------------------
# FB 100x8 on 6 mm plating, s = 500 mm, lu = 2000 mm, P = 30 kN/m², 5083-H111 welded
# (yield 125 N/mm²). Worked by hand:
#   sigma_d = 0.7 x 125 = 87.5 N/mm²;  tau_d = 0.4 x 125 = 50 N/mm²
#   SM required = 83.33 x 30 x 500 x 2000² x 1e-9 / 87.5               = 57.14 cm³
#   AW required = 5 x 30 x 500 x 2000 x 1e-6 / 50                      = 3.00 cm²
#   attached plate be = min(500, 40 x 6) = 240 mm
#   A  = 240 x 6 + 8 x 100 = 2240 mm²;  NA = (1440 x 3 + 800 x 56) / 2240 = 21.93 mm
#   I  = 240 x 6³/12 + 1440 x 18.93² + 8 x 100³/12 + 800 x 34.07²       = 2.1156e6 mm⁴
#   SM present = I / (106 - 21.93)                                     = 25.17 cm³
#   AW present = 8 x 100 / 100                                         = 8.00 cm²
HAND_2 = {"sm_req": 57.14, "aw_req": 3.00, "na": 21.93, "sm": 25.17, "aw": 8.00}


def test_hand_calculation_aluminium_flat_bar() -> None:
    sd = iso.stiffener_design_stress(Material.ALUMINIUM)
    td = iso.stiffener_shear_stress(Material.ALUMINIUM)
    assert iso.section_modulus_cm3(500, 2000, 30, sd) == pytest.approx(HAND_2["sm_req"], rel=0.02)
    assert iso.shear_area_cm2(500, 2000, 30, td) == pytest.approx(HAND_2["aw_req"], rel=0.02)
    sec = sections.profile_section(profiles.get("FB 100x8"), 6.0, 500)
    assert sec.neutral_axis_mm == pytest.approx(HAND_2["na"], rel=0.02)
    assert sec.sm_min_cm3 == pytest.approx(HAND_2["sm"], rel=0.02)
    assert sec.web_area_cm2 == pytest.approx(HAND_2["aw"], rel=0.02)


def test_factor_limits() -> None:
    assert iso.k_l(0.0) == pytest.approx(0.501)
    assert iso.k_l(0.6) == pytest.approx(1.0, abs=1e-3)
    assert iso.k_l(0.9) == 1.0
    assert iso.k2(1.0) == pytest.approx(0.308, abs=0.01)
    assert iso.k2(10.0) == 0.5
    assert iso.k2(1.5) == pytest.approx((0.271 * 2.25 + 1.365 - 0.554) / (2.25 - 0.4695 + 1.351))
    assert iso.k_ar(1e6, 0.001, 0.25) == 1.0  # tiny panel: no reduction
    assert iso.k_ar(100.0, 100.0, 0.25) == 0.25  # huge panel: floor
    assert iso.k_z(0, 2000) == 1.0 and iso.k_z(2000, 2000) == 0.0


def test_hp_section_larger_than_its_web() -> None:
    hp = sections.profile_section(profiles.get("HP 200x9"), 8.0, 600)
    fb = sections.profile_section(profiles.get("FB 200x12"), 8.0, 600)
    web_only = sections.web_plate_section(200, 9, 8.0, 600)
    assert hp.sm_min_cm3 > web_only.sm_min_cm3
    assert fb.sm_min_cm3 > 0


def test_wigley_displacement(hulls_dir: Path) -> None:
    """Wigley: volume = 4/9 L B T (analytic). Station integration within 1 %."""
    shape = import_step(str(hulls_dir / "wigley.step"))
    h = hydrostatics(triangulate(shape), shape.bounding_box().min.Z + 6250 * 0.999)
    assert h.volume_m3 == pytest.approx(4 / 9 * 100 * 10 * 6.25, rel=0.01)
    assert h.lwl_m == pytest.approx(100, rel=0.02)
    assert h.bwl_m == pytest.approx(10, rel=0.01)


def test_rules_api(hulls_dir: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store))
    with (hulls_dir / "yacht20.step").open("rb") as fh:
        shell = client.post("/api/shells", files={"file": ("yacht20.step", fh)}).json()
    report = RuleReport.model_validate(client.get(f"/api/shells/{shell['id']}/rules").json())
    assert report.basis.lwl_m == pytest.approx(20, rel=0.05)
    kinds = {c.member_id.split(":")[0] for c in report.checks}
    assert {"plate", "frame", "web", "bhd", "girder"} <= kinds
    assert all(c.explanation and c.required > 0 for c in report.checks)
    # Rule parameters are operations: category C lowers the bottom pressure.
    bottom = next(c for c in report.checks if c.location.startswith("bodem"))
    r = client.post(
        f"/api/shells/{shell['id']}/operations",
        json={"kind": "set_rule_params", "params": {"design_category": "C"}},
    )
    assert r.status_code == 200
    report_c = RuleReport.model_validate(client.get(f"/api/shells/{shell['id']}/rules").json())
    bottom_c = next(c for c in report_c.checks if c.location == bottom.location)
    assert report_c.basis.k_dc == 0.6
    assert bottom_c.pressure_kn_m2 is not None and bottom.pressure_kn_m2 is not None
    assert bottom_c.pressure_kn_m2 < bottom.pressure_kn_m2
