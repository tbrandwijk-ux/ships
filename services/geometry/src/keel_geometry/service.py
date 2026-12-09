"""Import pipeline: bytes -> OCCT shape -> stats + glTF."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import UTC, datetime

from keel_schema import (
    GeneratorParams,
    Grid,
    GridLine,
    GridLineKind,
    GridOperation,
    GridView,
    Operation,
    OperationAuthor,
    ResetGrid,
    SetFrameSpacing,
    SetGeneratorParams,
    SetLongitudinalSpacing,
    Shell,
    Structure,
    VesselOperation,
)

from keel_geometry import grid as gridlib
from keel_geometry.analysis import analyse, bounding_box, classify_parts
from keel_geometry.shell_io import read_bytes, read_shape
from keel_geometry.slicing import TriMesh, section, triangulate
from keel_geometry.store import ShellStore
from keel_geometry.structure.generate import generate
from keel_geometry.tessellate import to_glb

log = logging.getLogger("keel.geometry")


def import_shell(data: bytes, filename: str, store: ShellStore) -> Shell:
    t0 = time.perf_counter()
    shape, fmt = read_bytes(data, filename)
    t1 = time.perf_counter()
    stats, issues = analyse(shape)

    shell_id = uuid.uuid4().hex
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
        mesh_url=f"/api/shells/{shell_id}/mesh.glb",
        import_ms=(t1 - t0) * 1000,
        tessellation_ms=(t3 - t2) * 1000,
    )
    store.save(shell, data)
    log.info(
        "imported %s: %d faces, import %.0f ms, tessellation %.0f ms",
        filename,
        stats.face_count,
        shell.import_ms,
        shell.tessellation_ms,
    )
    return shell


def _trimesh(shell_id: str, store: ShellStore) -> TriMesh:
    path = store.trimesh_path(shell_id)
    if not path.exists():  # shells imported before iteration 1
        shell = store.get(shell_id)
        triangulate(read_shape(store.source_path(shell_id), shell.format)).save(str(path))
    return TriMesh.load(str(path))


def get_grid(shell_id: str, store: ShellStore) -> Grid:
    grid = store.get_grid(shell_id)
    if grid is None:
        grid = gridlib.default_grid(store.get(shell_id).bbox)
        store.save_grid(shell_id, grid)
    return grid


def grid_view(shell_id: str, store: ShellStore) -> GridView:
    t0 = time.perf_counter()
    grid = get_grid(shell_id, store)
    mesh = _trimesh(shell_id, store)
    bbox = store.get(shell_id).bbox
    frames = gridlib.frames(grid.frames)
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

    view = GridView(
        shell_id=shell_id,
        grid=grid,
        frames=frames,
        lines=lines,
        compute_ms=(time.perf_counter() - t0) * 1000,
    )
    log.info(
        "grid %s: %d frames, %d lines in %.0f ms",
        shell_id,
        len(frames),
        len(lines),
        view.compute_ms,
    )
    return view


def apply_operation(
    shell_id: str,
    op: VesselOperation | GridOperation,
    store: ShellStore,
    author: OperationAuthor = OperationAuthor.HUMAN,
    prompt: str | None = None,
) -> GridView:
    grid = get_grid(shell_id, store)
    if isinstance(op, SetFrameSpacing):
        grid = gridlib.set_frame_spacing(grid, op)
    elif isinstance(op, SetLongitudinalSpacing):
        grid = gridlib.set_longitudinal_spacing(grid, op)
    elif isinstance(op, ResetGrid):
        grid = gridlib.default_grid(store.get(shell_id).bbox)
    elif isinstance(op, SetGeneratorParams):
        store.save_params(shell_id, op.params)
    store.save_grid(shell_id, grid)
    seq = len(store.operations(shell_id)) + 1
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
    return grid_view(shell_id, store)


def get_params(shell_id: str, store: ShellStore) -> GeneratorParams:
    return store.get_params(shell_id) or GeneratorParams()


def structure(shell_id: str, store: ShellStore, force: bool = False) -> Structure:
    """Current structure; regenerated when any operation was applied since the last run."""
    revision = len(store.operations(shell_id))
    cached = store.get_structure(shell_id)
    if cached is not None and cached.revision == revision and not force:
        return cached
    shell = store.get(shell_id)
    shape = read_shape(store.source_path(shell_id), shell.format)
    result, glb = generate(
        shell, shape, get_grid(shell_id, store), get_params(shell_id, store), revision
    )
    store.save_structure(result, glb)
    return result
