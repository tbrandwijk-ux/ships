"""Check a generated structure against ISO 12215-5 (metal, displacement mode).

For every member: the design pressure where it sits, the required scantling, the present
scantling and the utilisation, with the working written out in Dutch for the user.

Panel and span geometry comes from the grid and the generator parameters. ASSUMPTIONS
(ADR 012):
- plating panels: b = the stiffener spacing (frame spacing in a transverse zone, the
  longitudinal spacing in a longitudinal zone), l = the other grid spacing (longitudinal
  spacing, resp. web-frame spacing);
- transverse frames and web frames span half the moulded depth (supported at the bilge or
  a floor and a stringer or the deck), and are checked at the bottom pressure at their x
  (conservative: the lower part of a frame carries bottom pressure);
- longitudinals span the web-frame spacing; bottom longitudinals carry bottom pressure,
  side longitudinals the pressure at their height;
- girders span the web-frame spacing and carry the bottom pressure over the girder
  spacing (half the distance to the neighbours on either side, or to the side);
- bulkhead plating spans the horizontal grid spacing (stiffeners are not generated yet);
- the moulded depth is the top of the hull section at midships (deckhouses excluded).
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass

from keel_schema import (
    BoundingBox,
    CheckStatus,
    GeneratorParams,
    Grid,
    Material,
    Member,
    MemberKind,
    PlaneAxis,
    RuleBasis,
    RuleCheck,
    RuleParams,
    RuleQuantity,
    RuleReport,
    ShellIssue,
    StructuralSystem,
    Structure,
)

from keel_geometry import grid as gridlib
from keel_geometry.rules import iso12215 as iso
from keel_geometry.rules import sections
from keel_geometry.rules.hydrostatics import Hydrostatics, _rings, hydrostatics
from keel_geometry.slicing import TriMesh, section

STANDARD = "ISO 12215-5:2019"
DEFAULT_DRAFT_RATIO = 0.4  # ASSUMPTION (ADR 012): draft = 0.4 x moulded depth
HULL_SPEED_FACTOR = 2.43  # V [kn] = 2.43 sqrt(LWL [m]), Froude number ~0.4
TIGHT_FROM = 0.9

PressureFn = Callable[[float], tuple[float, str]]  # design area (m²) -> (P, working)


@dataclass(frozen=True)
class Context:
    basis: RuleBasis
    hydro: Hydrostatics
    keel_z: float
    deck_z: float
    grid: Grid
    params: GeneratorParams
    bbox: BoundingBox
    shell_t: float
    deck_t: float


def moulded_deck_z(mesh: TriMesh, bbox: BoundingBox) -> float:
    """Top of the hull section at midships: the ring that reaches the keel."""
    x_mid = (bbox.min.x + bbox.max.x) / 2
    rings = _rings(section(mesh, 0, x_mid))
    if not rings:
        return bbox.max.z
    hull = min(rings, key=lambda r: float(r[:, 1].min()))
    return float(hull[:, 1].max())


def basis(
    mesh: TriMesh, bbox: BoundingBox, material: Material, rp: RuleParams
) -> tuple[RuleBasis, Hydrostatics, float]:
    deck_z = moulded_deck_z(mesh, bbox)
    depth = deck_z - bbox.min.z
    draft = rp.draft_mm or DEFAULT_DRAFT_RATIO * depth
    hydro = hydrostatics(mesh, bbox.min.z + draft)
    displacement = rp.displacement_t or hydro.displacement_t
    speed = rp.speed_kn or HULL_SPEED_FACTOR * math.sqrt(max(hydro.lwl_m, 0.1))
    yw, uw = iso.MATERIALS[material]
    return (
        RuleBasis(
            design_category=rp.design_category,
            k_dc=iso.K_DC[rp.design_category],
            lwl_m=round(hydro.lwl_m, 3),
            bwl_m=round(hydro.bwl_m, 3),
            draft_mm=round(draft, 1),
            waterline_z_mm=round(bbox.min.z + draft, 1),
            displacement_t=round(displacement, 3),
            speed_kn=round(speed, 2),
            material=material,
            yield_mpa=yw,
            uts_mpa=uw,
            plate_design_stress_mpa=iso.plate_design_stress(material),
            stiffener_design_stress_mpa=iso.stiffener_design_stress(material),
            stiffener_shear_stress_mpa=iso.stiffener_shear_stress(material),
        ),
        hydro,
        deck_z,
    )


def status(utilisation: float) -> CheckStatus:
    if utilisation > 1.0:
        return CheckStatus.FAIL
    if utilisation > TIGHT_FROM:
        return CheckStatus.TIGHT
    return CheckStatus.OK


def _fmt(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}".replace(".", ",")


class Checker:
    def __init__(self, ctx: Context) -> None:
        self.c = ctx
        b = ctx.basis
        self.m_kg = b.displacement_t * 1000
        self.frames = {f.number: f for f in gridlib.frames(ctx.grid.frames)}
        self.zones = {z.id: z for z in ctx.grid.frames.zones}
        lt = ctx.grid.longitudinals
        self.ly = lt.y_spacing_mm or 1000.0
        self.lz = lt.z_spacing_mm or 1000.0

    # ---- geometry helpers ----------------------------------------------------------------

    def k_l_at(self, x: float) -> float:
        h = self.c.hydro
        lwl = max(h.x_fore_mm - h.x_aft_mm, 1.0)
        return iso.k_l((x - h.x_aft_mm) / lwl)

    def zone_at(self, x: float) -> str:
        nearest = min(self.frames.values(), key=lambda f: abs(f.x - x))
        return nearest.zone_id

    def spacing(self, zone_id: str) -> float:
        return self.zones[zone_id].frame_spacing_mm

    def web_spacing(self, zone_id: str) -> float:
        return self.c.params.web_frame_every * self.spacing(zone_id)

    def system(self, zone_id: str) -> StructuralSystem:
        return self.c.params.systems.get(zone_id, StructuralSystem.TRANSVERSE)

    def zone_fore_x(self, zone_id: str) -> float:
        z = self.zones[zone_id]
        return min(gridlib.frame_x(self.c.grid.frames, z.to_frame), self.c.hydro.x_fore_mm)

    @property
    def depth(self) -> float:
        return self.c.deck_z - self.c.keel_z

    @property
    def freeboard(self) -> float:
        return self.c.deck_z - self.c.basis.waterline_z_mm

    @property
    def draft_m(self) -> float:
        return self.c.basis.draft_mm / 1000

    # ---- pressures ------------------------------------------------------------------------

    def p_bottom(self, x: float, ad: float, stiffener: bool) -> tuple[float, str]:
        b = self.c.basis
        kl = self.k_l_at(x)
        kar = iso.k_ar(self.m_kg, ad, iso.K_AR_MIN_HULL)
        p = iso.bottom_pressure(self.m_kg, b.lwl_m, b.k_dc, kl, kar, self.draft_m, stiffener)
        how = (
            f"bodemdruk P = max(P_BMD_BASE {_fmt(iso.p_bmd_base(self.m_kg))} × kAR {_fmt(kar, 3)}"
            f" × kDC {_fmt(b.k_dc, 2)} × kL {_fmt(kl, 3)}; minimum) = {_fmt(p)} kN/m²"
        )
        return p, how

    def p_side(self, x: float, z: float, ad: float) -> tuple[float, str]:
        if z <= self.c.basis.waterline_z_mm:
            return self.p_bottom(x, ad, stiffener=False)
        b = self.c.basis
        kl = self.k_l_at(x)
        kar = iso.k_ar(self.m_kg, ad, iso.K_AR_MIN_HULL)
        kz = iso.k_z(z - b.waterline_z_mm, self.freeboard)
        p = iso.side_pressure(self.m_kg, b.lwl_m, b.k_dc, kl, kar, kz)
        how = (
            f"zijdruk P = max((P_DM_BASE + kZ {_fmt(kz, 3)} × (P_BMD_BASE − P_DM_BASE)) × kAR"
            f" {_fmt(kar, 3)} × kDC {_fmt(b.k_dc, 2)} × kL {_fmt(kl, 3)}; minimum)"
            f" = {_fmt(p)} kN/m²"
        )
        return p, how

    def bottom_at(self, x: float, stiffener: bool) -> PressureFn:
        return lambda ad: self.p_bottom(x, ad, stiffener)

    def side_at(self, x: float, z: float) -> PressureFn:
        return lambda ad: self.p_side(x, z, ad)

    def deck_at(self, x: float) -> PressureFn:
        return lambda ad: self.p_deck(x, ad)

    def p_deck(self, x: float, ad: float) -> tuple[float, str]:
        b = self.c.basis
        kl = self.k_l_at(x)
        kar = iso.k_ar(self.m_kg, ad, iso.K_AR_MIN_DECK)
        p = iso.deck_pressure(b.lwl_m, b.k_dc, kl, kar)
        how = (
            f"dekdruk P = max(P_DM_BASE {_fmt(iso.p_dm_base(b.lwl_m))} × kAR {_fmt(kar, 3)}"
            f" × kDC {_fmt(b.k_dc, 2)} × kL {_fmt(kl, 3)}; 5) = {_fmt(p)} kN/m²"
        )
        return p, how

    # ---- checks ---------------------------------------------------------------------------

    def _check(
        self, m: Member, location: str, quantity: RuleQuantity, required: float,
        present: float, pressure: float, explanation: str, clause: str,
    ) -> RuleCheck:  # fmt: skip
        util = required / present if present > 0 else math.inf
        return RuleCheck(
            member_id=m.id,
            rule=f"{STANDARD} {clause}",
            location=location,
            quantity=quantity,
            required=round(required, 3),
            present=round(present, 3),
            utilisation=round(util, 3) if math.isfinite(util) else 99.0,
            status=status(util),
            pressure_kn_m2=round(pressure, 2),
            explanation=explanation,
        )

    def plating(
        self,
        m: Member,
        location: str,
        b: float,
        length: float,
        p_how: PressureFn,
    ) -> RuleCheck:
        short, long = min(b, length), max(b, length)
        p, how = p_how(iso.design_area_plate_m2(short, long))
        sd = iso.plate_design_stress(m.material)
        t_req = iso.plate_thickness(short, long, p, sd)
        k2 = iso.k2(long / short)
        expl = (
            f"Paneel {_fmt(short, 0)} × {_fmt(long, 0)} mm; {how}. "
            f"t = b √(P k2 / (1000 σd)) = {_fmt(short, 0)} × √({_fmt(p)} × {_fmt(k2, 3)}"
            f" / (1000 × {_fmt(sd)})) = {_fmt(t_req, 2)} mm."
        )
        return self._check(
            m, location, RuleQuantity.THICKNESS, t_req, m.thickness_mm or 0.0, p, expl,
            "§9 druk, §10 beplating",
        )  # fmt: skip

    def stiffener(
        self, m: Member, location: str, s: float, lu: float,
        p_how: PressureFn, sec: sections.Section,
    ) -> list[RuleCheck]:  # fmt: skip
        p, how = p_how(iso.design_area_stiffener_m2(s, lu))
        sd = iso.stiffener_design_stress(m.material)
        td = iso.stiffener_shear_stress(m.material)
        sm = iso.section_modulus_cm3(s, lu, p, sd)
        aw = iso.shear_area_cm2(s, lu, p, td)
        head = f"Afstand s {_fmt(s, 0)} mm, overspanning lu {_fmt(lu, 0)} mm; {how}. "
        return [
            self._check(
                m, location, RuleQuantity.SECTION_MODULUS, sm, sec.sm_min_cm3, p,
                head + f"SM = 83,33 P s lu² / σd × 1e-9 = {_fmt(sm, 2)} cm³ "
                f"(σd {_fmt(sd)} N/mm²); aanwezig met meedragende plaat {_fmt(sec.sm_min_cm3, 2)}"
                " cm³.",
                "§9 druk, §11 verstijvers",
            ),
            self._check(
                m, location, RuleQuantity.SHEAR_AREA, aw, sec.web_area_cm2, p,
                head + f"AW = 5 P s lu / τd × 1e-6 = {_fmt(aw, 2)} cm² (τd {_fmt(td)} N/mm²);"
                f" lijf aanwezig {_fmt(sec.web_area_cm2, 2)} cm².",
                "§9 druk, §11 verstijvers",
            ),
        ]  # fmt: skip

    def member(self, m: Member) -> list[RuleCheck]:
        k = m.kind
        if k is MemberKind.SHELL_PLATE:
            return self.shell_plate(m)
        if k is MemberKind.DECK_PLATE:
            return self.deck_plate(m)
        if k is MemberKind.BULKHEAD:
            return self.bulkhead(m)
        if m.plane is None:
            return []
        if k is MemberKind.FRAME and m.profile is not None:
            return self.frame(m)
        if k is MemberKind.WEB_FRAME:
            return self.web_frame(m)
        if k is MemberKind.LONGITUDINAL and m.profile is not None:
            return self.longitudinal(m)
        if k is MemberKind.GIRDER:
            return self.girder(m)
        return []

    def _zones_in_water(self) -> list[str]:
        h = self.c.hydro
        out = []
        for z in self.c.grid.frames.zones:
            x0 = gridlib.frame_x(self.c.grid.frames, z.from_frame)
            x1 = gridlib.frame_x(self.c.grid.frames, z.to_frame)
            if x1 > h.x_aft_mm and x0 < h.x_fore_mm:
                out.append(z.id)
        return out

    def shell_plate(self, m: Member) -> list[RuleCheck]:
        out = []
        for zid in self._zones_in_water():
            x = self.zone_fore_x(zid)
            name = self.zones[zid].name.lower()
            if self.system(zid) is StructuralSystem.LONGITUDINAL:
                bottom = (self.ly, self.web_spacing(zid))
                side = (self.lz, self.web_spacing(zid))
            else:
                bottom = (self.spacing(zid), self.ly)
                side = (self.spacing(zid), self.lz)
            out.append(
                self.plating(
                    m, f"bodem, {name}", *bottom,
                    self.bottom_at(x, False),
                )
            )  # fmt: skip
            z_side = self.c.basis.waterline_z_mm + min(side) / 2
            out.append(
                self.plating(
                    m, f"zijde net boven de waterlijn, {name}", *side,
                    self.side_at(x, z_side),
                )
            )  # fmt: skip
        return out

    def deck_plate(self, m: Member) -> list[RuleCheck]:
        out = []
        for zid in self._zones_in_water():
            x = self.zone_fore_x(zid)
            if self.system(zid) is StructuralSystem.LONGITUDINAL:
                panel = (self.ly, self.web_spacing(zid))
            else:
                panel = (self.spacing(zid), self.ly)
            out.append(
                self.plating(
                    m, f"dek, {self.zones[zid].name.lower()}", *panel,
                    self.deck_at(x),
                )
            )  # fmt: skip
        return out

    def bulkhead(self, m: Member) -> list[RuleCheck]:
        head_m = self.depth / 1000
        p = iso.bulkhead_pressure(head_m)
        b, length = self.lz, self.depth
        sd = iso.plate_design_stress(m.material)
        short, long = min(b, length), max(b, length)
        t_req = iso.plate_thickness(short, long, p, sd)
        expl = (
            f"Waterdicht schot, waterhoogte hB {_fmt(head_m, 2)} m: P = 7 hB = {_fmt(p)} kN/m²;"
            f" paneel {_fmt(short, 0)} × {_fmt(long, 0)} mm (verstijvers nog niet gemodelleerd,"
            f" aangenomen op {_fmt(b, 0)} mm). t = b √(P k2 / (1000 σd)) = {_fmt(t_req, 2)} mm."
        )
        return [
            self._check(
                m, "onderste schotveld", RuleQuantity.THICKNESS, t_req, m.thickness_mm or 0.0,
                p, expl, "§11 waterdichte schotten",
            )
        ]  # fmt: skip

    def _transverse_x(self, m: Member) -> tuple[float, str]:
        assert m.plane is not None
        x = m.plane.position_mm
        return x, m.zone_id or self.zone_at(x)

    def frame(self, m: Member) -> list[RuleCheck]:
        assert m.profile is not None
        x, zid = self._transverse_x(m)
        s, lu = self.spacing(zid), self.depth / 2
        sec = sections.profile_section(m.profile, self.c.shell_t, s)
        return self.stiffener(m, "spant, onderste helft", s, lu, self.bottom_at(x, True), sec)

    def web_frame(self, m: Member) -> list[RuleCheck]:
        x, zid = self._transverse_x(m)
        s, lu = self.web_spacing(zid), self.depth / 2
        sec = sections.web_plate_section(
            m.web_height_mm or 0.0, m.thickness_mm or 0.0, self.c.shell_t, s
        )
        return self.stiffener(m, "webspant, onderste helft", s, lu, self.bottom_at(x, True), sec)

    def _longitudinal_zone(self) -> str:
        longs = [z for z in self.zones if self.system(z) is StructuralSystem.LONGITUDINAL]
        return max(longs or list(self.zones), key=self.web_spacing)

    def longitudinal(self, m: Member) -> list[RuleCheck]:
        assert m.plane is not None and m.profile is not None
        zid = self._longitudinal_zone()
        lu = self.web_spacing(zid)
        x = self.zone_fore_x(zid)
        if m.plane.axis is PlaneAxis.Y:
            s = self.ly
            sec = sections.profile_section(m.profile, self.c.shell_t, s)
            return self.stiffener(m, "bodemlangsspant", s, lu, self.bottom_at(x, True), sec)
        s = self.lz
        z = m.plane.position_mm
        sec = sections.profile_section(m.profile, self.c.shell_t, s)
        return self.stiffener(m, f"zijlangsspant z {_fmt(z, 0)}", s, lu, self.side_at(x, z), sec)

    def girder(self, m: Member) -> list[RuleCheck]:
        assert m.plane is not None
        y = m.plane.position_mm
        ys = sorted(self.c.params.girder_y_mm or [0.0])
        half_b = self.c.basis.bwl_m * 500
        if half_b <= 0:
            half_b = (self.c.bbox.max.y - self.c.bbox.min.y) / 2
        edges = [-half_b, *ys, half_b]
        i = min(range(1, len(edges) - 1), key=lambda k: abs(edges[k] - y))
        s = (edges[i + 1] - edges[i - 1]) / 2
        zid = max(self.zones, key=self.web_spacing)
        lu = self.web_spacing(zid)
        x = self.c.hydro.x_aft_mm + 0.6 * self.c.basis.lwl_m * 1000  # kL = 1
        sec = sections.web_plate_section(
            m.web_height_mm or 0.0, m.thickness_mm or 0.0, self.c.shell_t, s
        )
        return self.stiffener(m, "zaathout", s, lu, self.bottom_at(x, True), sec)


def check(
    structure: Structure, mesh: TriMesh, bbox: BoundingBox, grid: Grid, rp: RuleParams
) -> RuleReport:
    t0 = time.perf_counter()
    resolved = structure.resolved
    b, hydro, deck_z = basis(mesh, bbox, resolved.material, rp)
    issues: list[ShellIssue] = [
        ShellIssue(
            severity="warning",
            code="formulas_unverified",
            message="Formules uit ISO 12215-5 zijn nog niet tegen de normtekst geverifieerd "
            "(ADR 012); gebruik de uitkomsten als indicatie.",
        )
    ]
    if b.lwl_m > iso.MAX_HULL_LENGTH_M:
        issues.append(
            ShellIssue(
                severity="warning",
                code="out_of_scope_length",
                message=f"ISO 12215-5 geldt tot 24 m romplengte; dit schip heeft LWL "
                f"{_fmt(b.lwl_m)} m. Uitkomsten zijn indicatief.",
            )
        )
    if b.lwl_m > 0 and b.speed_kn / math.sqrt(b.lwl_m) >= iso.DISPLACEMENT_MODE_MAX_SPEED_RATIO:
        issues.append(
            ShellIssue(
                severity="warning",
                code="planing_not_supported",
                message="Snelheid valt in het planeerbereik; alleen verplaatsingsmodus is "
                "geïmplementeerd.",
            )
        )
    if hydro.volume_m3 <= 0:
        issues.append(
            ShellIssue(
                severity="error",
                code="no_displacement",
                message="Geen ondergedompeld volume gevonden bij deze diepgang.",
            )
        )
        checks: list[RuleCheck] = []
    else:
        ctx = Context(
            basis=b,
            hydro=hydro,
            keel_z=bbox.min.z,
            deck_z=deck_z,
            grid=grid,
            params=resolved,
            bbox=bbox,
            shell_t=resolved.shell_thickness_mm or 0.0,
            deck_t=resolved.deck_thickness_mm or 0.0,
        )
        checker = Checker(ctx)
        checks = [c for m in structure.members for c in checker.member(m)]
    return RuleReport(
        shell_id=structure.shell_id,
        standard=STANDARD,
        state_key=structure.state_key,
        params=rp,
        basis=b,
        checks=checks,
        issues=issues,
        compute_ms=(time.perf_counter() - t0) * 1000,
    )
