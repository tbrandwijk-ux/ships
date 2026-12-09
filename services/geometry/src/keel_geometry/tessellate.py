"""Tessellation to binary glTF (metres, Y-up, as glTF requires)."""

from __future__ import annotations

from pathlib import Path

from build123d import Shape, Unit, export_gltf

# Chordal deviation relative to the model size: 5e-5 of the diagonal is ~5 mm on a 100 m
# ship, plus at most ~6 degrees between facets. With vertex normals the shading is smooth
# enough to judge by eye, and the grid lines (cut with the same settings) lie on the surface.
# Finer settings blow up on large B-spline faces (2e-5: 50 s and 12 MB for the superyacht).
RELATIVE_DEFLECTION = 5e-5
ANGULAR_DEFLECTION = 0.1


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
