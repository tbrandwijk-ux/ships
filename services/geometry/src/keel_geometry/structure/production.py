"""Production in 3D (ADR 041): plate splitting of shell and deck, and block division.

Seams and butts are plane sections of the hull plating, so they are exact lines on the
moulded surface:

- Butts (transverse joints) lie BUTT_OFFSET_MM fore of a frame, as far apart as the plate
  length allows. Block butts are a subset of the plate butts, as far apart as the block
  length allows, so a block never cuts through a plate.
- Seams (longitudinal joints) are one plate width apart along the midship girth, from a
  keel strake centred on the centreline. Where the section is flatter than 45 degrees a
  seam is a vertical plane y = const, where it is steeper a horizontal plane z = const.
  Strakes are lettered from the keel (A = keel strake); deck strakes DA, DB...; end faces
  (transom) T. Deck seams are planes y = const too.

Plate areas and sizes come from the triangulated plating: every triangle belongs to one
butt interval and one strake.

ASSUMPTION (to confirm with Thomas): planar seams and butts as above; butts 300 mm fore of a
frame; keel strake centred on the centreline; sheer strake up to the deck edge.
"""

from __future__ import annotations

import bisect
import itertools
import math
import time
from collections.abc import Callable

import numpy as np
from build123d import Compound, Face, Shape
from keel_schema import BlockDivision, Frame, GeneratorParams, PlatePiece, Production
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

from keel_geometry.slicing import triangulate
from keel_geometry.structure.geometry import _outline, _plane_faces

BUTT_OFFSET_MM = 300.0  # ASSUMPTION: butts this far fore of a frame
POINT_STEP_MM = 150.0  # seam polylines: one point per this length
_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def _spread(cands: list[float], x_min: float, x_max: float, length: float) -> list[float]:
    """Interior joints from ``cands``: as few as the length allows, spread evenly, each the
    candidate nearest its even position, with no gap longer than ``length`` if possible."""
    first = max(1, math.ceil((x_max - x_min) / length - 1e-9))
    best: list[float] = []
    for n in range(first, first + 4):
        out: list[float] = []
        last = x_min
        for k in range(1, n):
            target = x_min + k * (x_max - x_min) / n
            ok = [c for c in cands if last < c <= last + length and c < x_max]
            if not ok:
                break
            last = min(ok, key=lambda c: abs(c - target))
            out.append(last)
        best = out
        edges = [x_min, *out, x_max]
        if all(b - a <= length + 1e-6 for a, b in itertools.pairwise(edges)):
            return out
    return best


def butts(frames: list[Frame], x_min: float, x_max: float, length: float) -> list[float]:
    """Plate butts: BUTT_OFFSET_MM fore of a frame, evenly spread over the length."""
    xs = sorted(f.x + BUTT_OFFSET_MM for f in frames if x_min < f.x + BUTT_OFFSET_MM < x_max)
    return _spread(xs, x_min, x_max, length)


def block_butts(plate_butts: list[float], x_min: float, x_max: float, length: float) -> list[float]:
    """Block butts: every k-th plate butt, k plates as long as fit in the block length, so a
    block never cuts through a plate and blocks have whole plates."""
    if not plate_butts:
        return []
    mean = (x_max - x_min) / (len(plate_butts) + 1)
    k = max(1, int(length // mean))
    picked = plate_butts[k - 1 :: k]
    # A short last block joins the one before it when that still fits.
    if len(picked) > 1 and x_max - picked[-1] < 0.4 * length and x_max - picked[-2] <= length:
        picked = picked[:-1]
    return picked


def strake_layout(
    outline: list[tuple[float, float]], width: float
) -> tuple[list[tuple[str, float]], float]:
    """Seams along the midship girth, one plate width apart from a keel strake centred on
    the centreline, up to the deck edge. Each seam becomes a plane through its girth point:
    y = const where the section is flatter than 45 degrees (bottom), z = const where it is
    steeper (side). Returns the seams from keel to deck edge and the height ``z_b`` where
    the section turns past 45 degrees."""
    side = [p for p in outline if p[0] >= -1.0]
    if len(side) < 3:
        return [], 0.0
    y_max = max(p[0] for p in side)
    deck_edge = max((p for p in side if p[0] > 0.8 * y_max), key=lambda p: p[1])[1]
    z_low = min(p[1] for p in side)
    z_c = (z_low + deck_edge) / 2
    pts = sorted(
        (p for p in side if p[1] < deck_edge - 1.0),
        key=lambda p: math.atan2(p[1] - z_c, max(p[0], 1e-6)),
    )
    if len(pts) < 3:
        return [], z_low
    girth = [0.0]
    for (y0, z0), (y1, z1) in itertools.pairwise(pts):
        girth.append(girth[-1] + math.hypot(y1 - y0, z1 - z0))
    z_b = deck_edge
    for (y0, z0), (y1, z1) in itertools.pairwise(pts):
        if abs(z1 - z0) > abs(y1 - y0):
            z_b = z0
            break
    seams: list[tuple[str, float]] = []
    g = width / 2
    while g < girth[-1] - width / 3:
        i = min(bisect.bisect_left(girth, g), len(pts) - 1)
        i = max(i, 1)
        (y0, z0), (y1, z1) = pts[i - 1], pts[i]
        f = (g - girth[i - 1]) / max(girth[i] - girth[i - 1], 1e-9)
        y, z = y0 + f * (y1 - y0), z0 + f * (z1 - z0)
        seams.append(("y", y) if abs(z1 - z0) <= abs(y1 - y0) else ("z", z))
        g += width
    return seams, z_b


def strake_index(
    y: np.ndarray, z: np.ndarray, seams: list[tuple[str, float]], z_b: float
) -> np.ndarray:
    """Strake number from the keel (0 = keel strake) of plating points: bottom seams are
    passed where |y| is beyond them (below the bilge), side seams where z is above them."""
    ay = np.abs(y)
    low = z <= z_b + 1.0
    out = np.zeros(len(y), dtype=np.int64)
    for axis, v in seams:
        if axis == "y":
            out += np.where(low, ay > v, True)
        else:
            out += z > v
    return out


def _section_lines(shape: Shape, axis: str, pos: float) -> list[list[tuple[float, float, float]]]:
    """Plane section of a face compound as point lists, one per edge."""
    n = _AXES[axis]
    origin = tuple(pos * c for c in n)
    sec = BRepAlgoAPI_Section(shape.wrapped, gp_Pln(gp_Pnt(*origin), gp_Dir(*n)), False)
    sec.Approximation(True)
    sec.Build()
    out = []
    for e in Compound(sec.Shape()).edges():
        k = max(2, int(e.length / POINT_STEP_MM))
        out.append([tuple(e.position_at(i / k)) for i in range(k + 1)])
    return out


def _flat(pts: list[tuple[float, float, float]]) -> list[float]:
    return [round(c, 1) for p in pts for c in p]


def _runs(
    lines: list[list[tuple[float, float, float]]],
    keep: Callable[[tuple[float, float, float]], bool],
) -> list[list[tuple[float, float, float]]]:
    """Split point lists into runs of points that pass ``keep``."""
    out = []
    for pts in lines:
        run: list[tuple[float, float, float]] = []
        for p in pts:
            if keep(p):
                run.append(p)
            elif run:
                if len(run) > 1:
                    out.append(run)
                run = []
        if len(run) > 1:
            out.append(run)
    return out


WIDTH_TOLERANCE = 1.15  # a plate this much wider than the plate width is oversize


def split_wide(plates: list[PlatePiece], width: float) -> list[PlatePiece]:
    """Split plates wider than the plate width into equal strips along their length (ADR 042).
    ASSUMPTION: equal strips no wider than the plate width; only the plate list
    changes, the seam lines in the model stay those of the strake layout."""
    out: list[PlatePiece] = []
    for p in plates:
        wide = p.length_mm > 1000 and p.width_mm > width * WIDTH_TOLERANCE
        n = math.ceil(p.width_mm / width) if wide else 1
        if n <= 1:
            out.append(p)
            continue
        for k in range(n):
            out.append(
                p.model_copy(
                    update={
                        "id": f"{p.id}{chr(ord('a') + k)}",
                        "area_m2": p.area_m2 / n,
                        "width_mm": p.width_mm / n,
                    }
                )
            )
    return out


def production(
    shell_id: str,
    state_key: str,
    solid: Shape,
    hull_faces: list[Face],
    deck_faces: list[Face],
    frames: list[Frame],
    params: GeneratorParams,
) -> Production:
    t0 = time.perf_counter()
    bb = solid.bounding_box()
    x_min, x_max = bb.min.X, bb.max.X
    w = params.plate_width_mm
    plate_butts = butts(frames, x_min, x_max, params.plate_length_mm)
    blk = block_butts(plate_butts, x_min, x_max, params.block_length_mm)
    x_mid = (x_min + x_max) / 2
    sections = _plane_faces(solid, "x", x_mid)
    outline = _outline(max(sections, key=lambda f: f.area)) if sections else []
    layout, z_b = strake_layout(outline, w)

    hull = Compound(hull_faces)
    deck = Compound(deck_faces)
    seams: list[list[float]] = []
    for axis, v in layout:
        for vv in (v, -v) if axis == "y" else (v,):
            lines = _section_lines(hull, axis, vv)
            runs = _runs(lines, lambda p: p[2] <= z_b + 1.0) if axis == "y" else lines
            seams += [_flat(run) for run in runs]
    deck_seams = []
    dw = params.deck_plate_width_mm or w  # deck strakes can be wider (ADR 044)
    y = dw / 2
    while y < (bb.max.Y - bb.min.Y) / 2 - dw / 3:
        deck_seams.append(y)
        for yy in (y, -y):
            for run in _section_lines(deck, "y", yy):
                seams.append(_flat(run))
        y += dw
    both = Compound([*hull_faces, *deck_faces])
    for x in plate_butts:
        if x in blk:
            continue
        for run in _section_lines(both, "x", x):
            seams.append(_flat(run))
    block_lines = [_flat(run) for x in blk for run in _section_lines(both, "x", x)]

    edges = [x_min, *plate_butts, x_max]
    blocks = _blocks([x_min, *blk, x_max], frames)
    plates = [
        *_plates(hull, "shell", edges, blocks, layout, z_b),
        *_plates(deck, "deck", edges, blocks, [("y", y) for y in deck_seams], 1e9),
    ]
    if params.split_oversize:
        plates = [
            *split_wide([p for p in plates if p.part == "shell"], w),
            *split_wide([p for p in plates if p.part == "deck"], dw),
        ]
    oversize = [
        p.id
        for p in plates
        if p.length_mm > params.plate_length_mm + 1
        or (p.length_mm > 1000 and p.width_mm > (dw if p.part == "deck" else w) * WIDTH_TOLERANCE)
    ]
    return Production(
        shell_id=shell_id,
        state_key=state_key,
        butts_x_mm=plate_butts,
        blocks=blocks,
        plates=plates,
        seams=seams,
        block_lines=block_lines,
        oversize=oversize,
        compute_ms=(time.perf_counter() - t0) * 1000,
    )


MAX_EDGE_MM = 250.0  # triangles are split until no edge is longer: cells are then exact enough


def _fine(tris: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split triangles (n, 3, 3) into four until every edge is at most MAX_EDGE_MM, so each
    triangle lies in one plate cell up to half a triangle at the seams."""
    done = []
    for _ in range(12):
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        edge = np.maximum.reduce(
            [
                np.linalg.norm(b - a, axis=1),
                np.linalg.norm(c - b, axis=1),
                np.linalg.norm(a - c, axis=1),
            ]
        )
        big = edge > MAX_EDGE_MM
        done.append(tris[~big])
        if not big.any():
            break
        a, b, c = a[big], b[big], c[big]
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tris = np.concatenate(
            [np.stack(q, axis=1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
        )
    else:
        done.append(tris)
    out = np.concatenate(done)
    return out[:, 0], out[:, 1], out[:, 2]


def _blocks(edges: list[float], frames: list[Frame]) -> list[BlockDivision]:
    out = []
    for i, (x0, x1) in enumerate(itertools.pairwise(edges)):
        inside = [f.number for f in frames if x0 <= f.x < x1]
        out.append(
            BlockDivision(
                id=f"B{i + 1}",
                name=f"Block {i + 1}",
                from_frame=min(inside) if inside else None,
                to_frame=max(inside) if inside else None,
                x0_mm=x0,
                x1_mm=x1,
            )
        )
    return out


def _plates(
    shape: Compound,
    part: str,
    edges: list[float],
    blocks: list[BlockDivision],
    layout: list[tuple[str, float]],
    z_b: float,
) -> list[PlatePiece]:
    if not shape.faces():
        return []
    mesh = triangulate(shape, 2e-4, 0.2)
    if len(mesh.triangles) == 0:
        return []
    a, b, c = _fine(mesh.vertices[mesh.triangles])
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    cen = (a + b + c) / 3
    xi = np.clip(np.searchsorted(edges, cen[:, 0]) - 1, 0, len(edges) - 2)
    strake = strake_index(cen[:, 1], cen[:, 2], layout, z_b)
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    prefix = "D" if part == "deck" else ""
    names = [f"{prefix}{letters[i % len(letters)]}" for i in range(len(layout) + 1)]
    # Transom and other end faces facing fore or aft: their own strake.
    normal = np.cross(b - a, c - a)
    end = np.abs(normal[:, 0]) > 0.7 * np.linalg.norm(normal, axis=1)
    strake = np.where(end, len(names), strake)
    names.append(f"{prefix}T")
    # Port (+y) and starboard plates are separate, except the centred keel and deck strakes.
    side = np.where(strake == 0, 0, np.where(cen[:, 1] >= 0, 1, -1))
    out = []
    for s, sd in sorted({(int(a), int(b)) for a, b in zip(strake, side, strict=True)}):
        for i in np.unique(xi[(strake == s) & (side == sd)]):
            sel = (strake == s) & (side == sd) & (xi == i)
            total = float(area[sel].sum())
            if total < 0.05e6:  # slivers at the ends: under 0.05 m2
                continue
            x0, x1 = edges[int(i)], edges[int(i) + 1]
            xs = cen[sel, 0]
            length = max(float(min(x1, xs.max()) - max(x0, xs.min())), 1.0)
            name = (names[s] if s < len(names) else f"S{s}") + {0: "", 1: "P", -1: "S"}[sd]
            mid = (x0 + x1) / 2
            block = next((bk.id for bk in blocks if bk.x0_mm <= mid < bk.x1_mm), "")
            out.append(
                PlatePiece(
                    id=f"{name}-{int(i) + 1}",
                    part=part,
                    strake=name,
                    x0_mm=x0,
                    x1_mm=x1,
                    area_m2=total / 1e6,
                    length_mm=length,
                    width_mm=total / length,
                    block=block,
                )
            )
    return out
