"""Minimal binary glTF writer: one node (and mesh) per member.

build123d's exporter merges everything into one node; the viewer needs one node per member
for picking and per-kind colours. Positions are written in metres and Y-up, as glTF requires
(ship (x, y, z) -> glTF (x, z, -y)); the viewer rotates back to ship axes.
"""

from __future__ import annotations

import json
import struct
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from keel_geometry.slicing import TriMesh


@dataclass(frozen=True)
class Node:
    name: str
    mesh: TriMesh
    material: int
    extras: dict[str, str]


def _pad(b: bytes, fill: bytes = b"\x00") -> bytes:
    return b + fill * ((4 - len(b) % 4) % 4)


def _vertex_normals(pos: NDArray[np.float32], tris: NDArray[np.int64]) -> NDArray[np.float32]:
    """Area-weighted vertex normals. Vertices are shared within one B-rep face only, so this
    is smooth across a curved face and sharp at plate edges, like a CAD viewer."""
    a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(b - a, c - a)
    vn = np.zeros_like(pos)
    for k in range(3):
        np.add.at(vn, tris[:, k], fn)
    length = np.linalg.norm(vn, axis=1, keepdims=True)
    length[length == 0] = 1.0
    out: NDArray[np.float32] = (vn / length).astype(np.float32)
    return out


def write_glb(
    nodes: Sequence[Node], materials: Sequence[tuple[str, tuple[float, float, float, float]]]
) -> bytes:
    buffer = bytearray()
    accessors: list[dict[str, object]] = []
    views: list[dict[str, object]] = []
    meshes: list[dict[str, object]] = []
    gl_nodes: list[dict[str, object]] = []

    for node in nodes:
        if len(node.mesh.triangles) == 0:
            continue
        v = node.mesh.vertices / 1000.0
        pos = np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]).astype(np.float32)
        idx = node.mesh.triangles.astype(np.uint32).reshape(-1)

        def add_view(data: bytes, target: int) -> int:
            offset = len(buffer)
            buffer.extend(_pad(data))
            views.append(
                {"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target}
            )
            return len(views) - 1

        pv = add_view(pos.tobytes(), 34962)
        accessors.append(
            {
                "bufferView": pv,
                "componentType": 5126,
                "count": len(pos),
                "type": "VEC3",
                "min": pos.min(axis=0).tolist(),
                "max": pos.max(axis=0).tolist(),
            }
        )
        pa = len(accessors) - 1
        nv = add_view(_vertex_normals(pos, node.mesh.triangles).tobytes(), 34962)
        accessors.append(
            {"bufferView": nv, "componentType": 5126, "count": len(pos), "type": "VEC3"}
        )
        na = len(accessors) - 1
        iv = add_view(idx.tobytes(), 34963)
        accessors.append(
            {"bufferView": iv, "componentType": 5125, "count": len(idx), "type": "SCALAR"}
        )
        ia = len(accessors) - 1
        meshes.append(
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": pa, "NORMAL": na},
                        "indices": ia,
                        "material": node.material,
                    }
                ]
            }
        )
        gl_nodes.append({"name": node.name, "mesh": len(meshes) - 1, "extras": node.extras})

    doc = {
        "asset": {"version": "2.0", "generator": "keel"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(gl_nodes)))}],
        "nodes": gl_nodes,
        "meshes": meshes,
        "materials": [
            {
                "name": name,
                "doubleSided": True,
                **({"alphaMode": "BLEND"} if rgba[3] < 1 else {}),
                "pbrMetallicRoughness": {
                    "baseColorFactor": list(rgba),
                    "metallicFactor": 0.35,
                    "roughnessFactor": 0.55,
                },
            }
            for name, rgba in materials
        ],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(buffer)}],
    }
    if not gl_nodes:  # glTF requires non-empty arrays to be omitted
        for key in ("nodes", "meshes", "accessors", "bufferViews", "buffers"):
            doc.pop(key)
        doc["scenes"] = [{"nodes": []}]
    json_chunk = _pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    bin_chunk = _pad(bytes(buffer))
    chunks = struct.pack("<II", len(json_chunk), 0x4E4F534A) + json_chunk
    if gl_nodes:
        chunks += struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    return struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks
