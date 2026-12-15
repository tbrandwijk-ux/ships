"""Import pipeline: bytes -> OCCT shape -> stats + glTF."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from build123d import Shape
from keel_schema import (
    AddMember,
    ApplyTemplate,
    BoundingBox,
    CopyMemberEdits,
    DeleteMember,
    Frame,
    GeneratorParams,
    Grid,
    GridLine,
    GridLineKind,
    GridOperation,
    GridView,
    History,
    MarkProductionReady,
    Operation,
    OperationAuthor,
    OverrideKind,
    OverrideMember,
    OverrideMembers,
    Production,
    ResetGrid,
    RestoreMember,
    SaveTemplate,
    SetFrameSpacing,
    SetGeneratorParams,
    SetLongitudinalSpacing,
    Shell,
    ShellPartKind,
    Structure,
    StructureProgress,
    VesselOperation,
)
from pydantic import TypeAdapter

from keel_geometry import grid as gridlib
from keel_geometry.analysis import analyse, bounding_box, classify_parts
from keel_geometry.grid import GridError
from keel_geometry.shell_io import read_bytes, read_shape
from keel_geometry.slicing import TriMesh, section, triangulate, widest_section_x
from keel_geometry.store import ShellStore
from keel_geometry.structure import profiles
from keel_geometry.structure.edits import EditError, Edits, validate_add
from keel_geometry.structure.edits import apply as apply_edits
from keel_geometry.structure.generate import _plate_faces, as_solid, generate, members_glb
from keel_geometry.structure.plan import plan, resolve
from keel_geometry.structure.production import production as _production
from keel_geometry.tessellate import to_glb

log = logging.getLogger("keel.geometry")

# Bump to rebuild stored hull meshes (tessellation settings) and structures (generator)
# the next time they are requested.
MESH_VERSION = "2"
GENERATOR_VERSION = "10"  # 10: snipes at stiffener ends (ADR 026)


def import_shell(
    data: bytes, filename: str, store: ShellStore, shell_id: str | None = None
) -> Shell:
    t0 = time.perf_counter()
    shape, fmt = read_bytes(data, filename)
    t1 = time.perf_counter()
    stats, issues = analyse(shape)

    shell_id = shell_id or uuid.uuid4().hex
    store.dir_for(shell_id).mkdir(parents=True, exist_ok=True)
    t2 = time.perf_counter()
    to_glb(shape, store.mesh_path(shell_id))
    triangulate(shape).save(str(store.trimesh_path(shell_id)))
    t3 = time.perf_counter()

    shell = Shell(
        id=shell_id,
        filename=filename,
        format=fmt,
        imported_at=datetime.now(UTC),
        bbox=bounding_box(shape),
        stats=stats,
        issues=issues,
        parts=classify_parts(shape),
        mesh_url=f"/api/shells/{shell_id}/mesh.glb?v={MESH_VERSION}",
        import_ms=(t1 - t0) * 1000,
        tessellation_ms=(t3 - t2) * 1000,
    )
    store.save(shell, data)
    (store.dir_for(shell_id) / "mesh.version").write_text(MESH_VERSION)
    log.info(
        "imported %s: %d faces, import %.0f ms, tessellation %.0f ms",
        filename,
        stats.face_count,
        shell.import_ms,
        shell.tessellation_ms,
    )
    return shell


def ensure_meshes(shell_id: str, store: ShellStore) -> Shell:
    """Rebuild the display mesh and slicing mesh of shells stored with older settings.
    Returns the shell with its current mesh URL."""
    shell = store.get(shell_id)
    marker = store.dir_for(shell_id) / "mesh.version"
    current = marker.read_text().strip() if marker.exists() else ""
    if current != MESH_VERSION or not store.trimesh_path(shell_id).exists():
        shape = read_shape(store.source_path(shell_id), shell.format)
        to_glb(shape, store.mesh_path(shell_id))
        triangulate(shape).save(str(store.trimesh_path(shell_id)))
        marker.write_text(MESH_VERSION)
        log.info("rebuilt meshes of %s (mesh version %s)", shell_id, MESH_VERSION)
    return shell.model_copy(
        update={"mesh_url": f"/api/shells/{shell_id}/mesh.glb?v={MESH_VERSION}"}
    )


def _trimesh(shell_id: str, store: ShellStore) -> TriMesh:
    ensure_meshes(shell_id, store)
    return TriMesh.load(str(store.trimesh_path(shell_id)))


@dataclass
class VesselState:
    grid: Grid
    params: GeneratorParams
    edits: Edits
    head: int
    total: int
    discarded: set[int]
    # The last applied operation marked the state production ready (ADR 042).
    production_ready: bool = False

    @property
    def key(self) -> str:
        return f"g{GENERATOR_VERSION}-{self.head}-{len(self.discarded)}"

    def history(self) -> History:
        active = self._active_seqs()
        return History(
            head=self.head,
            total=self.total,
            can_undo=any(s <= self.head for s in active),
            can_redo=any(s > self.head for s in active),
        )

    def _active_seqs(self) -> list[int]:
        return [s for s in range(1, self.total + 1) if s not in self.discarded]


_OP_ADAPTER: TypeAdapter[VesselOperation] = TypeAdapter(VesselOperation)


def parse_operation(op: Operation) -> VesselOperation:
    return _OP_ADAPTER.validate_python({"kind": op.kind, **op.params})


def _apply(state: VesselState, op: VesselOperation, bbox: BoundingBox) -> None:
    """Apply one operation to the state in place. Raises GridError/EditError when invalid."""
    state.production_ready = isinstance(op, MarkProductionReady)
    if isinstance(op, MarkProductionReady):
        return
    if isinstance(op, SetFrameSpacing):
        state.grid = gridlib.set_frame_spacing(state.grid, op)
    elif isinstance(op, SetLongitudinalSpacing):
        state.grid = gridlib.set_longitudinal_spacing(state.grid, op)
    elif isinstance(op, ResetGrid):
        state.grid = gridlib.default_grid(bbox)
    elif isinstance(op, SetGeneratorParams):
        state.params = op.params
    elif isinstance(op, OverrideMember):
        if op.changes.profile is not None:
            profiles.get(op.changes.profile)  # raises KeyError for unknown profiles
        state.edits.override(op.member_id, op.changes)
    elif isinstance(op, OverrideMembers):
        if op.changes.profile is not None:
            profiles.get(op.changes.profile)
        for member_id in op.member_ids:
            state.edits.override(member_id, op.changes)
    elif isinstance(op, OverrideKind):
        if op.changes.profile is not None:
            profiles.get(op.changes.profile)
        state.edits.override_kind(op.member_kind, op.body, op.changes)
    elif isinstance(op, CopyMemberEdits):
        state.edits.copy(op.member_id, op.targets)
    elif isinstance(op, SaveTemplate):
        state.edits.save_template(op.name, op.member_id, op.member_kind)
    elif isinstance(op, ApplyTemplate):
        state.edits.apply_template(op.name, op.targets)
    elif isinstance(op, DeleteMember):
        state.edits.delete(op.member_id)
    elif isinstance(op, RestoreMember):
        state.edits.restore(op.member_id)
    elif isinstance(op, AddMember):
        resolved = resolve(state.params, bbox, state.grid)
        existing, _, _ = apply_edits(
            plan(resolved, bbox, state.grid), state.edits, resolved, bbox, state.grid
        )
        validate_add(op, resolved, bbox, state.grid, existing)
        assert op.member_id is not None
        state.edits.added[op.member_id] = op


def vessel_state(shell_id: str, store: ShellStore) -> VesselState:
    """Replay the active part of the operation log (the log is the source of truth)."""
    bbox = store.get(shell_id).bbox
    ops = store.operations(shell_id)
    head, discarded = store.get_history_state(shell_id)
    state = VesselState(
        grid=gridlib.default_grid(bbox),
        params=GeneratorParams(),
        edits=Edits(),
        head=head,
        total=len(ops),
        discarded=discarded,
    )
    for rec in ops:
        if rec.seq > head or rec.seq in discarded:
            continue
        try:
            _apply(state, parse_operation(rec), bbox)
        except (GridError, EditError, KeyError, ValueError) as exc:
            log.warning("operation %d (%s) no longer applies: %s", rec.seq, rec.kind, exc)
    return state


def get_grid(shell_id: str, store: ShellStore) -> Grid:
    return vessel_state(shell_id, store).grid


# Section lines per (shell, mesh version, grid): a member edit leaves the grid as it is, so
# the lines are reused instead of cutting every frame again (~1 s on a 50 m yacht).
_LINES: OrderedDict[tuple[str, str, str], list[GridLine]] = OrderedDict()
_LINES_SIZE = 32


def grid_view(shell_id: str, store: ShellStore) -> GridView:
    t0 = time.perf_counter()
    state = vessel_state(shell_id, store)
    grid = state.grid
    frames = gridlib.frames(grid.frames)
    key = (shell_id, MESH_VERSION, grid.model_dump_json())
    lines = _LINES.get(key)
    if lines is None:
        lines = _grid_lines(shell_id, store, grid, frames)
        _LINES[key] = lines
        while len(_LINES) > _LINES_SIZE:
            _LINES.popitem(last=False)
    _LINES.move_to_end(key)
    view = GridView(
        shell_id=shell_id,
        grid=grid,
        frames=frames,
        lines=lines,
        compute_ms=(time.perf_counter() - t0) * 1000,
        history=state.history(),
    )
    log.info(
        "grid %s: %d frames, %d lines in %.0f ms",
        shell_id,
        len(frames),
        len(lines),
        view.compute_ms,
    )
    return view


def _grid_lines(
    shell_id: str, store: ShellStore, grid: Grid, frames: list[Frame]
) -> list[GridLine]:
    mesh = _trimesh(shell_id, store)
    bbox = store.get(shell_id).bbox
    boundaries = {z.from_frame for z in grid.frames.zones} | {z.to_frame for z in grid.frames.zones}

    lines: list[GridLine] = []
    for fr in frames:
        if not bbox.min.x < fr.x < bbox.max.x:
            continue
        polylines = section(mesh, 0, fr.x)
        if polylines:
            lines.append(
                GridLine(
                    kind=GridLineKind.FRAME,
                    label=f"Fr {fr.number}",
                    position_mm=fr.x,
                    zone_boundary=fr.number in boundaries,
                    polylines=polylines,
                )
            )
    lt = grid.longitudinals
    ys = gridlib.plane_positions(bbox.min.y, bbox.max.y, lt.y_spacing_mm)
    if lt.y_spacing_mm and bbox.min.y < 0 < bbox.max.y and 0.0 not in ys:
        ys.append(0.0)
    for y in sorted(ys):
        polylines = section(mesh, 1, y)
        if polylines:
            label = "CL" if y == 0 else f"y {y:.0f}"
            lines.append(
                GridLine(kind=GridLineKind.BUTTOCK, label=label, position_mm=y, polylines=polylines)
            )
    for z in gridlib.plane_positions(bbox.min.z, bbox.max.z, lt.z_spacing_mm):
        polylines = section(mesh, 2, z)
        if polylines:
            lines.append(
                GridLine(
                    kind=GridLineKind.WATERLINE,
                    label=f"z {z:.0f}",
                    position_mm=z,
                    polylines=polylines,
                )
            )
    return lines


def apply_operation(
    shell_id: str,
    op: VesselOperation | GridOperation,
    store: ShellStore,
    author: OperationAuthor = OperationAuthor.HUMAN,
    prompt: str | None = None,
) -> GridView:
    state = vessel_state(shell_id, store)
    ops = store.operations(shell_id)
    seq = len(ops) + 1
    if isinstance(op, AddMember):
        op = op.model_copy(update={"member_id": f"manual:{seq}"})
    _apply(state, op, store.get(shell_id).bbox)  # validates; raises before anything is saved
    # A new operation after an undo discards the undone ones (they stay in the log).
    discarded = state.discarded | {r.seq for r in ops if r.seq > state.head}
    store.append_operation(
        shell_id,
        Operation(
            id=uuid.uuid4().hex,
            seq=seq,
            author=author,
            kind=op.kind,
            params=op.model_dump(exclude={"kind"}),
            prompt=prompt,
            created_at=datetime.now(UTC),
        ),
    )
    store.save_history_state(shell_id, seq, discarded)
    return grid_view(shell_id, store)


def undo(shell_id: str, store: ShellStore) -> GridView:
    head, discarded = store.get_history_state(shell_id)
    active = [s for s in range(1, head + 1) if s not in discarded]
    if active:
        store.save_history_state(shell_id, active[-1] - 1, discarded)
    return grid_view(shell_id, store)


def redo(shell_id: str, store: ShellStore) -> GridView:
    head, discarded = store.get_history_state(shell_id)
    total = len(store.operations(shell_id))
    nxt = next((s for s in range(head + 1, total + 1) if s not in discarded), None)
    if nxt is not None:
        store.save_history_state(shell_id, nxt, discarded)
    return grid_view(shell_id, store)


def rollback(shell_id: str, store: ShellStore, seq: int) -> GridView:
    """Put the rollback bar after entry ``seq`` (ADR 018): one step instead of many undos."""
    _head, discarded = store.get_history_state(shell_id)
    total = len(store.operations(shell_id))
    if not 0 <= seq <= total:
        raise ValueError(f"No step {seq}: the history has {total} steps.")
    if seq in discarded:
        raise ValueError(f"Step {seq} was replaced and cannot come back.")
    store.save_history_state(shell_id, seq, discarded)
    return grid_view(shell_id, store)


def operations(shell_id: str, store: ShellStore) -> list[Operation]:
    head, discarded = store.get_history_state(shell_id)
    return [
        o.model_copy(
            update={
                "active": o.seq <= head and o.seq not in discarded,
                "discarded": o.seq in discarded,
            }
        )
        for o in store.operations(shell_id)
    ]


# One generation at a time: a second request for the same state waits for the first and
# then finds it cached, instead of building the same members twice on a small machine.
_generate_lock = threading.Lock()
_progress: dict[str, tuple[int, int]] = {}


def structure(shell_id: str, store: ShellStore, force: bool = False) -> Structure:
    """Current structure; regenerated whenever the operation-log state changed."""
    state = vessel_state(shell_id, store)
    cached = store.get_structure(shell_id)
    if cached is not None and cached.state_key == state.key and not force:
        return cached
    with _generate_lock:
        state = vessel_state(shell_id, store)
        cached = store.get_structure(shell_id)
        if cached is not None and cached.state_key == state.key and not force:
            return cached
        shell = store.get(shell_id)
        shape = _shape(shell_id, store)
        _progress[shell_id] = (0, 0)
        try:
            result, glb = generate(
                shell,
                shape,
                state.grid,
                state.params,
                state.edits,
                state.key,
                widest_x=_widest_x(shell_id, store),
                cache_dir=member_cache_dir(shell_id, store),
                progress=lambda done, total: _progress.__setitem__(shell_id, (done, total)),
            )
            result = result.model_copy(update={"production_ready": state.production_ready})
            store.save_structure(result, glb)
        finally:
            _progress.pop(shell_id, None)
        return result


_jobs: dict[str, Future[Structure]] = {}
_jobs_lock = threading.RLock()  # the done-callback can run inside the lock
_runner = ThreadPoolExecutor(max_workers=2, thread_name_prefix="keel-structure")


def structure_or_progress(
    shell_id: str, store: ShellStore, wait_s: float = 20.0
) -> Structure | StructureProgress:
    """The structure if it is ready within ``wait_s``, else how far its generation is (ADR 028).

    Generation runs in the background, so a long build never holds one HTTP request open:
    hosting proxies drop requests that send nothing for 60 s (Fly.io), which the browser shows
    as "Failed to fetch". The client polls until the structure is there."""
    state = vessel_state(shell_id, store)
    cached = store.get_structure(shell_id)
    if cached is not None and cached.state_key == state.key:
        return cached
    job_key = f"{shell_id}:{state.key}"
    with _jobs_lock:
        job = _jobs.get(job_key)
        if job is None:
            job = _runner.submit(structure, shell_id, store)
            _jobs[job_key] = job
            job.add_done_callback(lambda _f: _forget(job_key))
    try:
        return job.result(timeout=wait_s)
    except FutureTimeout:
        done, total = _progress.get(shell_id, (0, 0))
        return StructureProgress(done=done, total=total)


def warm_up(store: ShellStore, demo_hull: Path) -> None:
    """Import the demo hull and generate its structure in the background (ADR 028)."""
    from keel_geometry.demo import demo_shell

    def run() -> None:
        try:
            shell_id = ensure_meshes(demo_shell(store, demo_hull).id, store).id
            structure(shell_id, store)
            log.info("warm-up done for demo shell %s", shell_id)
        except Exception:
            log.exception("warm-up failed")

    _runner.submit(run)


def _forget(job_key: str) -> None:
    with _jobs_lock:
        _jobs.pop(job_key, None)


def member_cache_dir(shell_id: str, store: ShellStore) -> Path:
    return store.dir_for(shell_id) / "members"


def member_meshes(shell_id: str, keys: list[str], store: ShellStore) -> bytes:
    """Meshes of the current structure's members with these mesh keys, as one glTF."""
    current = store.get_structure(shell_id)
    if current is None:
        current = structure(shell_id, store)
    wanted = set(keys)
    members = [m for m in current.members if m.mesh_key in wanted]
    return members_glb(member_cache_dir(shell_id, store), members)


_SHAPES: OrderedDict[str, Shape] = OrderedDict()
_WIDEST: dict[str, float | None] = {}


def _shape(shell_id: str, store: ShellStore) -> Shape:
    """The shell's B-rep, kept in memory for the few most recent shells."""
    shape = _SHAPES.get(shell_id)
    if shape is None:
        shell = store.get(shell_id)
        shape = read_shape(store.source_path(shell_id), shell.format)
        _SHAPES[shell_id] = shape
        while len(_SHAPES) > 4:
            _SHAPES.popitem(last=False)
    _SHAPES.move_to_end(shell_id)
    return shape


def _widest_x(shell_id: str, store: ShellStore) -> float | None:
    if shell_id not in _WIDEST:
        _WIDEST[shell_id] = widest_section_x(_trimesh(shell_id, store))
    return _WIDEST[shell_id]


_PRODUCTION: OrderedDict[tuple[str, str], Production] = OrderedDict()


def production(shell_id: str, store: ShellStore) -> Production:
    """Plate splitting and block division for the current state (ADR 041), cached per state."""
    built = structure(shell_id, store)
    key = (shell_id, built.state_key)
    if key in _PRODUCTION:
        return _PRODUCTION[key]
    shell = store.get(shell_id)
    shape = _shape(shell_id, store)
    solid = as_solid(shape)
    if solid is None:
        raise ValueError("Production needs a closed hull.")
    faces = _plate_faces(shape, shell)
    state = vessel_state(shell_id, store)
    result = _production(
        shell_id,
        built.state_key,
        solid,
        faces[ShellPartKind.HULL],
        faces[ShellPartKind.DECK],
        gridlib.frames(state.grid.frames),
        built.resolved,
    )
    _PRODUCTION[key] = result
    while len(_PRODUCTION) > 8:
        _PRODUCTION.popitem(last=False)
    log.info(
        "production %s: %d plates, %d blocks in %.0f ms",
        shell_id,
        len(result.plates),
        len(result.blocks),
        result.compute_ms,
    )
    return result
