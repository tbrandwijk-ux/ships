"""Shell statistics and basic validation."""

from __future__ import annotations

from build123d import Shape
from keel_schema import BoundingBox, ShellIssue, ShellStats, Vec3
from OCP.BRepCheck import BRepCheck_Analyzer, BRepCheck_NoError, BRepCheck_Shell

MM2_PER_M2 = 1e6
MM3_PER_M3 = 1e9

# Plausibility range for an overall length, used to catch unit mistakes (e.g. a file
# exported in metres but labelled as mm). Covers dinghies up to the largest ships.
MIN_PLAUSIBLE_LENGTH_MM = 1_000.0
MAX_PLAUSIBLE_LENGTH_MM = 500_000.0


def bounding_box(shape: Shape) -> BoundingBox:
    bb = shape.bounding_box()
    return BoundingBox(
        min=Vec3(x=bb.min.X, y=bb.min.Y, z=bb.min.Z),
        max=Vec3(x=bb.max.X, y=bb.max.Y, z=bb.max.Z),
    )


def is_closed(shell: Shape) -> bool:
    """True when the shell has no free edges (watertight)."""
    return bool(BRepCheck_Shell(shell.wrapped).Closed() == BRepCheck_NoError)


def analyse(shape: Shape) -> tuple[ShellStats, list[ShellIssue]]:
    shells = shape.shells()
    solids = shape.solids()
    faces = shape.faces()
    closed = bool(shells) and all(is_closed(s) for s in shells)

    volume_m3: float | None = None
    if closed:
        volume_m3 = abs(sum(s.volume for s in solids)) / MM3_PER_M3 if solids else None

    stats = ShellStats(
        face_count=len(faces),
        shell_count=len(shells),
        solid_count=len(solids),
        surface_area_m2=sum(f.area for f in faces) / MM2_PER_M2,
        closed=closed,
        volume_m3=volume_m3,
    )

    issues: list[ShellIssue] = []
    if not BRepCheck_Analyzer(shape.wrapped).IsValid():
        issues.append(
            ShellIssue(
                severity="warning",
                code="invalid_topology",
                message="OCCT reports invalid topology; later operations may fail.",
            )
        )
    if not closed:
        issues.append(
            ShellIssue(
                severity="info",
                code="open_shell",
                message="The shell is not closed (not watertight). Fine for viewing; "
                "volume is not computed.",
            )
        )
    bb = shape.bounding_box()
    length = bb.max.X - bb.min.X
    largest = max(length, bb.max.Y - bb.min.Y, bb.max.Z - bb.min.Z)
    if largest < MIN_PLAUSIBLE_LENGTH_MM or largest > MAX_PLAUSIBLE_LENGTH_MM:
        issues.append(
            ShellIssue(
                severity="warning",
                code="implausible_size",
                message=f"Largest dimension is {largest / 1000:.3g} m. Check the file units.",
            )
        )
    elif length < 0.5 * largest:
        issues.append(
            ShellIssue(
                severity="warning",
                code="axes",
                message="Length along x is not the largest dimension. Keel expects x forward, "
                "y to port, z up.",
            )
        )
    return stats, issues
