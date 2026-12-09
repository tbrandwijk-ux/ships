"""Tessellation to binary glTF (metres, Y-up, as glTF requires)."""

from __future__ import annotations

from pathlib import Path

from build123d import Shape, Unit, export_gltf

# Chordal deviation relative to the model size: 2e-5 of the diagonal is ~2 mm on a 100 m
# ship, plus at most ~3 degrees between facets, so the shading is smooth enough to judge
# fairness by eye and the grid lines (cut from the same settings) lie on the surface.
RELATIVE_DEFLECTION = 2e-5
ANGULAR_DEFLECTION = 0.05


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
