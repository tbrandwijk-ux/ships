"""Run the generator for a shell: plan -> geometry (parallel, cached) -> members + glTF."""

from __future__ import annotations

import hashlib
import io
import logging
import multiprocessing
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from build123d import Face, Keep, Plane, Shape, Solid, export_brep, import_brep
from keel_schema import (
    Cutout,
    DetailKind,
    DetailMark,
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
from keel_geometry.slicing import TriMesh
from keel_geometry.structure import geometry, superstructure
from keel_geometry.structure.connections import expand
from keel_geometry.structure.detail import detail, open_penetrations
from keel_geometry.structure.edits import Edits, apply_parts
from keel_geometry.structure.edits import apply as apply_edits
from keel_geometry.structure.glb import Node, write_glb
from keel_geometry.structure.plan import MemberPlan, orient, plan, resolve
from keel_geometry.structure.trim import trim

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
    MemberKind.WALL_PLATE: (0.80, 0.80, 0.76, 0.25),
    MemberKind.DECK_BEAM: (0.75, 0.35, 0.20, 1.0),
    MemberKind.STIFFENER: (0.20, 0.55, 0.60, 1.0),
    MemberKind.FLOOR: (0.36, 0.50, 0.66, 1.0),
    MemberKind.BRACKET: (0.93, 0.76, 0.25, 1.0),
    MemberKind.TANK_TOP: (0.62, 0.55, 0.42, 1.0),
    MemberKind.PILLAR: (0.45, 0.47, 0.50, 1.0),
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
        p.cuts,
        p.thickness_mm,
        prof,
        p.side,
        p.ring_start_mm,
        p.part,
        p.split_deck,
        p.split_bottom,
        p.floor_top_z,
        p.arm_mm,
        p.hole_diameter_mm,
        p.hole_spacing_mm,
        p.corner_radius_mm,
        p.snipe_angle_deg,
        p.snipe_toe_mm,
        p.slots,
        p.drains,
        p.drain_radius_mm,
        p.scallops,
        p.scallop_radius_mm,
        p.collar,
        p.collar_lap_mm,
        p.collar_thickness_mm,
        p.cutouts,
        p.fill_below_z,
        p.flange,
        p.flange_above_z,
        p.floor_holes,
        p.hole_girders,
        p.pillar,
    )


_CACHE_SIZE = 5000
# Bump when member geometry code changes, so cached meshes on disk are rebuilt.
MEMBER_CACHE_VERSION = "9"


def mesh_key(key: GeomKey) -> str:
    """Short stable name for one member's geometry: the client caches meshes by it and the
    server keeps them on disk under it, so a restart does not rebuild every member."""
    return hashlib.sha1(repr((MEMBER_CACHE_VERSION, key)).encode()).hexdigest()[:20]


def _disk_path(cache_dir: Path, key: GeomKey) -> Path:
    return cache_dir / f"{mesh_key(key)}.npz"


def _save(cache_dir: Path | None, key: GeomKey, g: geometry.MemberGeometry) -> None:
    if cache_dir is None:
        return
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = _disk_path(cache_dir, key)
    tmp = path.with_suffix(".tmp.npz")
    np.savez(
        tmp,
        vertices=g.mesh.vertices.astype(np.float32),
        triangles=g.mesh.triangles.astype(np.int32),
        area=np.float64(g.area_mm2),
        volume=np.float64(g.volume_mm3),
        error=np.str_(g.error or ""),
        id=np.str_(g.id),
        mesh_only=np.int64(g.mesh_only),
        mark_kinds=np.array([m[0] for m in g.marks], dtype=np.str_),
        mark_points=np.array([m[1:] for m in g.marks], dtype=np.float64).reshape(-1, 3),
    )
    tmp.replace(path)


def load_mesh(path: Path) -> geometry.MemberGeometry | None:
    """A member's geometry as saved on disk, or None when it is missing or unreadable."""
    try:
        with np.load(path) as d:
            return geometry.MemberGeometry(
                str(d["id"]),
                float(d["area"]),
                float(d["volume"]),
                TriMesh(d["vertices"].astype(np.float64), d["triangles"].astype(np.int64)),
                error=str(d["error"]) or None,
                mesh_only=int(d["mesh_only"]) if "mesh_only" in d else 0,
                marks=tuple(
                    (str(k), float(p[0]), float(p[1]), float(p[2]))
                    for k, p in zip(d["mark_kinds"], d["mark_points"], strict=True)
                )
                if "mark_kinds" in d
                else (),
            )
    except (OSError, ValueError, KeyError):
        return None


def _lookup(cache_dir: Path | None, key: GeomKey) -> geometry.MemberGeometry | None:
    g = _cache.get(key)
    if g is None and cache_dir is not None:
        g = load_mesh(_disk_path(cache_dir, key))
        if g is not None:
            _remember(key, g)
    return g


def _remember(key: GeomKey, g: geometry.MemberGeometry) -> None:
    _cache[key] = g
    _cache.move_to_end(key)
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)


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


Progress = Callable[[int, int], None]


def build_all(
    shell_id: str,
    solid: Shape,
    plans: Sequence[MemberPlan],
    cache_dir: Path | None = None,
    progress: Progress | None = None,
) -> list[geometry.MemberGeometry]:
    """Geometry per plan. Only members whose inputs changed are built: the rest come from
    memory, or from disk after a restart. Each member is stored as soon as it is built, so a
    run that stops halfway (machine stopped, ADR 028) resumes where it was. ``progress`` is
    called with (built, to build)."""
    todo = [p for p in plans if _lookup(cache_dir, geom_key(shell_id, p)) is None]

    def keep(p: MemberPlan, built: geometry.MemberGeometry) -> None:
        _remember(geom_key(shell_id, p), built)
        _save(cache_dir, geom_key(shell_id, p), built)

    if progress is not None:
        progress(0, len(todo))
    if todo:
        n = workers()
        if n == 1 or len(todo) < 8:
            for i, p in enumerate(todo, 1):
                keep(p, geometry.build(solid, p))
                if progress is not None:
                    progress(i, len(todo))
        else:
            buf = io.BytesIO()
            export_brep(solid, buf, binary=True, triangulation=False)
            brep = buf.getvalue()
            # Contiguous runs by plane: the parts of one frame (ADR 022) share a section and
            # its offsets, which each worker computes once (geometry._sections). A few batches
            # per worker so progress moves and finished work is stored early.
            ordered = sorted(
                todo,
                key=lambda p: (p.plane.axis.value, p.plane.position_mm) if p.plane else ("", 0.0),
            )
            size = max(8, -(-len(ordered) // (n * 4)))
            batches = [ordered[i : i + size] for i in range(0, len(ordered), size)]
            futures = {_executor().submit(_build_batch, shell_id, brep, b): b for b in batches if b}
            done = 0
            for f in as_completed(futures):
                by_id = {g.id: g for g in f.result()}
                for p in futures[f]:
                    keep(p, by_id[p.id])
                done += len(futures[f])
                if progress is not None:
                    progress(done, len(todo))
    out: list[geometry.MemberGeometry] = []
    for p in plans:
        found = _lookup(cache_dir, geom_key(shell_id, p))
        assert found is not None
        out.append(found)
    return out


class _Continued:
    """Progress of later build runs (the deckhouses), counted on after the hull's members."""

    def __init__(self, progress: Progress | None, start: int) -> None:
        self.progress, self.base = progress, start

    def report(self, done: int, total: int) -> None:
        if self.progress is None:
            return
        self.progress(self.base + done, self.base + total)
        if done == total:
            self.base += total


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

    # Hull solid only: deckhouse plating comes from superstructure.py (ADR 017).
    out: dict[ShellPartKind, list[Face]] = {ShellPartKind.HULL: [], ShellPartKind.DECK: []}
    hull = as_solid(shape) if shape.solids() else None
    for body in [hull] if hull is not None else [shape]:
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


def _split_at_z(faces: list[Face], z: float) -> tuple[list[Face], list[Face]]:
    """Faces below and above the height z (ADR 044: bottom and side plating). A face that
    straddles z is split; if the split fails it goes by its centre."""
    below: list[Face] = []
    above: list[Face] = []
    for f in faces:
        bb = f.bounding_box()
        if z + 1 >= bb.max.Z:
            below.append(f)
            continue
        if z - 1 <= bb.min.Z:
            above.append(f)
            continue
        try:
            plane = Plane.XY.offset(z)
            lo = [g for g in f.split(plane, keep=Keep.BOTTOM).faces() if g.area > 1]
            hi = [g for g in f.split(plane, keep=Keep.TOP).faces() if g.area > 1]
            if not lo or not hi:
                raise ValueError("empty split")
            below += lo
            above += hi
        except Exception:
            (below if z > f.center().Z else above).append(f)
    return below, above


def generate(
    shell: Shell,
    shape: Shape,
    grid_: Grid,
    params: GeneratorParams,
    edits: Edits,
    state_key: str,
    widest_x: float | None = None,
    cache_dir: Path | None = None,
    progress: Progress | None = None,
) -> tuple[Structure, bytes]:
    t0 = time.perf_counter()
    issues: list[ShellIssue] = []
    resolved = resolve(params, shell.bbox, grid_, widest_x)
    plans, overridden, manual = apply_edits(
        plan(resolved, shell.bbox, grid_), edits, resolved, shell.bbox, grid_
    )
    # Connections (ADR 022) split the edited frames into parts; a deleted part stays deleted.
    before = {p.id for p in plans}
    plans = [
        p for p in expand(plans, resolved, shell.bbox, edits.overrides) if p.id not in edits.deleted
    ]
    plans = apply_parts(plans, before, edits, overridden, grid_, shell.bbox)
    plans = detail(trim(orient(plans, resolved, shell.bbox, grid_), manual), resolved)

    solid = as_solid(shape)
    geoms: list[geometry.MemberGeometry] = []
    hull = _Continued(progress, 0)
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
        geoms = build_all(shell.id, solid, plans, cache_dir, hull.report)

    members: list[Member] = []
    nodes: list[Node] = []
    faces = _plate_faces(shape, shell)
    hull_faces = faces[ShellPartKind.HULL]
    bottom_faces: list[Face] = []
    z_b = resolved.bottom_to_z_mm
    if (
        z_b is not None
        and resolved.bottom_thickness_mm
        and resolved.bottom_thickness_mm != resolved.shell_thickness_mm
    ):
        bottom_faces, hull_faces = _split_at_z(hull_faces, z_b)
    plate_specs = [
        (
            "plate:bottom",
            bottom_faces,
            MemberKind.SHELL_PLATE,
            "Bottom plating",
            resolved.bottom_thickness_mm,
        ),
        (
            "plate:hull",
            hull_faces,
            MemberKind.SHELL_PLATE,
            "Shell plating",
            resolved.shell_thickness_mm,
        ),
        (
            "plate:deck",
            faces[ShellPartKind.DECK],
            MemberKind.DECK_PLATE,
            "Deck plating",
            resolved.deck_thickness_mm,
        ),
    ]
    sign = 1.0 if resolved.plating_side is PlatingSide.OUTSIDE else -1.0
    for pid, part_faces, kind, name, t in plate_specs:
        if not part_faces:
            continue
        key: GeomKey = (shell.id, pid, t, sign, z_b if pid != "plate:deck" else None)
        g = _lookup(cache_dir, key)
        if g is None:
            g = geometry.thicken_faces(part_faces, pid, sign * (t or 10.0))
            _remember(key, g)
            _save(cache_dir, key, g)
        if g.mesh_only:
            issues.append(
                ShellIssue(
                    severity="warning",
                    code="plate_mesh_only",
                    message=f"{name}: {g.mesh_only} part(s) could not be made solid and are "
                    "shown with thickness, but are not real solids.",
                )
            )
        members.append(
            Member(
                id=g.id,
                kind=kind,
                name=name,
                material=resolved.material,
                thickness_mm=t,
                body="hull",
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
                mesh_key=mesh_key(key),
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
                body=p.body,
                arm_mm=p.arm_mm if p.kind is MemberKind.BRACKET else None,
                hole_diameter_mm=p.hole_diameter_mm,
                hole_spacing_mm=p.hole_spacing_mm,
                corner_radius_mm=p.corner_radius_mm,
                snipe_angle_deg=p.snipe_angle_deg,
                snipe_toe_mm=p.snipe_toe_mm,
                deck_connection=p.deck_connection if p.kind is MemberKind.FRAME else None,
                bottom_connection=p.bottom_connection if p.kind is MemberKind.FRAME else None,
                area_m2=g.area_mm2 / 1e6,
                volume_m3=g.volume_mm3 / 1e9,
                source=MemberSource.MANUAL if p.id in manual else MemberSource.GENERATED,
                overridden=overridden.get(p.id, []),
                mesh_key=mesh_key(geom_key(shell.id, p)),
                cutouts=[
                    Cutout(u_mm=u, v_mm=v, width_mm=w, height_mm=h, radius_mm=r)
                    for u, v, w, h, r in p.cutouts
                ],
                marks=[
                    DetailMark(kind=DetailKind(k), x_mm=x, y_mm=y, z_mm=z) for k, x, y, z in g.marks
                ],
            )
        )
        nodes.append(Node(p.id, g.mesh, KINDS.index(p.kind), {"kind": p.kind.value, "id": p.id}))
    if solid is not None:

        def plate(key: GeomKey, faces: list[Face], t: float) -> tuple[geometry.MemberGeometry, str]:
            g = _lookup(cache_dir, key)
            if g is None:
                g = geometry.thicken_faces(faces, str(key[1]), t)
                _remember(key, g)
                _save(cache_dir, key, g)
            return g, mesh_key(key)

        more = _Continued(progress, hull.base)
        sup = superstructure.generate(
            shell.id,
            shape,
            grid_,
            resolved,
            edits,
            build=lambda sid, s, ps: build_all(sid, s, ps, cache_dir, more.report),
            mesh_key=lambda sid, p: mesh_key(geom_key(sid, p)),
            plate=plate,
        )
        for m, mesh in sup.members:
            nodes.append(Node(m.id, mesh, KINDS.index(m.kind), {"kind": m.kind.value, "id": m.id}))
        members += [m for m, _ in sup.members]
        failed += sup.failed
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
        bodies=sup.bodies if solid is not None else [],
        references=sup.references if solid is not None else [],
        templates=list(edits.templates.values()),
        open_penetrations=open_penetrations(plans, resolved),
    )
    log.info("structure %s: %d members in %.0f ms", shell.id, len(members), structure.compute_ms)
    return structure, glb


def members_glb(cache_dir: Path, members: Sequence[Member]) -> bytes:
    """Binary glTF with only the given members, read from the disk cache: the client asks
    for the meshes it does not have yet, so a change sends one member, not all of them."""
    nodes: list[Node] = []
    for m in members:
        if not m.mesh_key:
            continue
        g = load_mesh(cache_dir / f"{m.mesh_key}.npz")
        if g is None:
            continue
        extras = {"kind": m.kind.value, "id": m.id, "key": m.mesh_key}
        nodes.append(Node(m.id, g.mesh, KINDS.index(m.kind), extras))
    return write_glb(nodes, [(k.value, PALETTE[k]) for k in KINDS])
