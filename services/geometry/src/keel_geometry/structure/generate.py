"""Run the generator for a shell: plan -> geometry (parallel, cached) -> members + glTF."""

from __future__ import annotations

import io
import logging
import multiprocessing
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor

from build123d import Face, Shape, Solid, export_brep, import_brep
from keel_schema import (
    GeneratorParams,
    Grid,
    Member,
    MemberKind,
    MemberSource,
    PlatingSide,
    Shell,
    ShellIssue,
    ShellPartKind,
    Structure,
)

from keel_geometry.analysis import is_closed
from keel_geometry.structure import geometry
from keel_geometry.structure.edits import Edits
from keel_geometry.structure.edits import apply as apply_edits
from keel_geometry.structure.glb import Node, write_glb
from keel_geometry.structure.plan import MemberPlan, orient, plan, resolve

log = logging.getLogger("keel.structure")

# Colours per member kind (RGBA). Plates are translucent so the structure shows through.
PALETTE: dict[MemberKind, tuple[float, float, float, float]] = {
    MemberKind.SHELL_PLATE: (0.78, 0.82, 0.86, 0.18),
    MemberKind.DECK_PLATE: (0.70, 0.74, 0.78, 0.25),
    MemberKind.BULKHEAD: (0.91, 0.64, 0.24, 0.85),
    MemberKind.FRAME: (0.18, 0.43, 0.71, 1.0),
    MemberKind.WEB_FRAME: (0.11, 0.31, 0.54, 1.0),
    MemberKind.LONGITUDINAL: (0.17, 0.58, 0.28, 1.0),
    MemberKind.GIRDER: (0.42, 0.30, 0.58, 1.0),
}
KINDS = list(PALETTE)

# ---- worker side -------------------------------------------------------------------------

_worker_shapes: dict[str, Shape] = {}


def _load(key: str, brep: bytes) -> Shape:
    shape = _worker_shapes.get(key)
    if shape is None:
        _worker_shapes.clear()
        shape = import_brep(io.BytesIO(brep), binary=True)
        _worker_shapes[key] = shape
    return shape


def _build_batch(key: str, brep: bytes, plans: list[MemberPlan]) -> list[geometry.MemberGeometry]:
    solid = _load(key, brep)
    return [geometry.build(solid, p) for p in plans]


# ---- caller side -------------------------------------------------------------------------

_pool: ProcessPoolExecutor | None = None
_pool_lock = threading.Lock()
GeomKey = tuple[object, ...]
_cache: OrderedDict[GeomKey, geometry.MemberGeometry] = OrderedDict()


def geom_key(shell_id: str, p: MemberPlan) -> GeomKey:
    """Everything that changes a member's solid."""
    plane = (p.plane.axis.value, p.plane.position_mm) if p.plane else None
    prof = p.profile.designation if p.profile else None
    return (
        shell_id,
        p.id,
        plane,
        p.ring_depth_mm,
        p.x_range,
        p.z_max,
        p.y_range,
        p.z_min,
        p.thickness_mm,
        prof,
        p.side,
        p.ring_start_mm,
    )


_CACHE_SIZE = 5000


def workers() -> int:
    configured = os.environ.get("KEEL_GEOMETRY_WORKERS")
    if configured:
        return max(1, int(configured))
    return max(1, min(4, os.cpu_count() or 1))


def _executor() -> ProcessPoolExecutor:
    global _pool
    with _pool_lock:
        if _pool is None:
            # spawn, not fork: OCCT keeps worker threads, and forking them deadlocks.
            _pool = ProcessPoolExecutor(
                max_workers=workers(), mp_context=multiprocessing.get_context("spawn")
            )
        return _pool


def build_all(
    shell_id: str, solid: Shape, plans: Sequence[MemberPlan]
) -> list[geometry.MemberGeometry]:
    todo = [p for p in plans if geom_key(shell_id, p) not in _cache]
    if todo:
        n = workers()
        if n == 1 or len(todo) < 8:
            results = [geometry.build(solid, p) for p in todo]
        else:
            buf = io.BytesIO()
            export_brep(solid, buf, binary=True, triangulation=False)
            brep = buf.getvalue()
            batches = [todo[i::n] for i in range(n)]
            futures = [_executor().submit(_build_batch, shell_id, brep, b) for b in batches if b]
            by_id = {g.id: g for f in futures for g in f.result()}
            results = [by_id[p.id] for p in todo]
        for p, g in zip(todo, results, strict=True):
            _cache[geom_key(shell_id, p)] = g
            while len(_cache) > _CACHE_SIZE:
                _cache.popitem(last=False)
    return [_cache[geom_key(shell_id, p)] for p in plans]


def as_solid(shape: Shape) -> Solid | None:
    """The hull solid: the only solid, or the largest one when the file also holds
    superstructure solids (e.g. the superyacht test hull, ADR 011)."""
    solids = shape.solids()
    if solids:
        return max(solids, key=lambda s: abs(s.volume))
    shells = shape.shells()
    if len(shells) == 1 and is_closed(shells[0]):
        return Solid(shells[0])
    return None


def _plate_faces(shape: Shape, shell: Shell) -> dict[ShellPartKind, list[Face]]:
    # Same rule as analysis.classify_parts, applied to faces.
    from keel_geometry.analysis import DECK_NORMAL_MIN_Z

    out: dict[ShellPartKind, list[Face]] = {ShellPartKind.HULL: [], ShellPartKind.DECK: []}
    for body in shape.solids() or [shape]:
        bb = body.bounding_box()
        mid_z = (bb.min.Z + bb.max.Z) / 2
        for f in body.faces():
            c = f.center()
            try:
                nz = f.normal_at(c).Z
            except Exception:
                nz = 0.0
            is_deck = nz >= DECK_NORMAL_MIN_Z and mid_z < c.Z
            out[ShellPartKind.DECK if is_deck else ShellPartKind.HULL].append(f)
    return out


def generate(
    shell: Shell,
    shape: Shape,
    grid_: Grid,
    params: GeneratorParams,
    edits: Edits,
    state_key: str,
    widest_x: float | None = None,
) -> tuple[Structure, bytes]:
    t0 = time.perf_counter()
    issues: list[ShellIssue] = []
    resolved = resolve(params, shell.bbox, grid_, widest_x)
    plans, overridden, manual = apply_edits(
        plan(resolved, shell.bbox, grid_), edits, resolved, shell.bbox, grid_
    )
    plans = orient(plans, resolved, shell.bbox, grid_)

    solid = as_solid(shape)
    geoms: list[geometry.MemberGeometry] = []
    if solid is None:
        issues.append(
            ShellIssue(
                severity="error",
                code="not_closed",
                message="Internal structure needs a closed shell (hull + deck). "
                "Only plating is shown.",
            )
        )
        plans = []
    else:
        geoms = build_all(shell.id, solid, plans)

    members: list[Member] = []
    nodes: list[Node] = []
    faces = _plate_faces(shape, shell)
    plate_specs = [
        (ShellPartKind.HULL, MemberKind.SHELL_PLATE, "Huidbeplating", resolved.shell_thickness_mm),
        (ShellPartKind.DECK, MemberKind.DECK_PLATE, "Dekbeplating", resolved.deck_thickness_mm),
    ]
    sign = 1.0 if resolved.plating_side is PlatingSide.OUTSIDE else -1.0
    for part, kind, name, t in plate_specs:
        if not faces[part]:
            continue
        key: GeomKey = (shell.id, f"plate:{part.value}", t, sign)
        g = _cache.get(key)
        if g is None:
            g = geometry.thicken_faces(faces[part], f"plate:{part.value}", sign * (t or 10.0))
            _cache[key] = g
        members.append(
            Member(
                id=g.id,
                kind=kind,
                name=name,
                material=resolved.material,
                thickness_mm=t,
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
            )
        )
        nodes.append(Node(g.id, g.mesh, KINDS.index(kind), {"kind": kind.value, "id": g.id}))

    failed = 0
    for p, g in zip(plans, geoms, strict=True):
        if g.error == geometry.NO_INTERSECTION:
            continue  # e.g. a side girder below a V-shaped bottom: the member doesn't exist
        if g.error:
            failed += 1
            log.info("member %s skipped: %s", p.id, g.error)
            continue
        members.append(
            Member(
                id=p.id,
                kind=p.kind,
                name=p.name,
                material=p.material,
                zone_id=p.zone_id,
                frame=p.frame,
                plane=p.plane,
                thickness_mm=p.thickness_mm,
                web_height_mm=p.web_height_mm,
                profile=p.profile,
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
                source=MemberSource.MANUAL if p.id in manual else MemberSource.GENERATED,
                overridden=overridden.get(p.id, []),
            )
        )
        nodes.append(Node(p.id, g.mesh, KINDS.index(p.kind), {"kind": p.kind.value, "id": p.id}))
    if failed:
        issues.append(
            ShellIssue(
                severity="warning",
                code="members_skipped",
                message=f"{failed} member(s) could not be built and are left out.",
            )
        )

    materials = [(k.value, PALETTE[k]) for k in KINDS]
    glb = write_glb(nodes, materials)
    structure = Structure(
        shell_id=shell.id,
        params=params,
        resolved=resolved,
        members=members,
        mesh_url=f"/api/shells/{shell.id}/structure.glb?state={state_key}",
        compute_ms=(time.perf_counter() - t0) * 1000,
        issues=issues,
        deleted=sorted(edits.deleted),
        state_key=state_key,
    )
    log.info("structure %s: %d members in %.0f ms", shell.id, len(members), structure.compute_ms)
    return structure, glb
