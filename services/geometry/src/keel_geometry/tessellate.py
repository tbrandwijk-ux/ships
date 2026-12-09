"""Tessellation to binary glTF (metres, Y-up, as glTF requires)."""

from __future__ import annotations

from pathlib import Path

from build123d import Shape, Unit, export_gltf

# Chordal deviation relative to the model size. 1e-4 of the diagonal is ~14 mm on a
# 100 m ship: smooth enough to judge fairness by eye, small enough to load fast.
RELATIVE_DEFLECTION = 1e-4
ANGULAR_DEFLECTION = 0.2


def to_glb(shape: Shape, path: Path) -> None:
    diag = shape.bounding_box().diagonal
    deflection = max(diag * RELATIVE_DEFLECTION, 0.1)
    export_gltf(
        shape,
        str(path),
        unit=Unit.MM,
        binary=True,
        linear_deflection=deflection,
        angular_deflection=ANGULAR_DEFLECTION,
    )
