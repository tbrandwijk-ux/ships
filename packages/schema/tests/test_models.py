from datetime import UTC, datetime

from keel_schema import BoundingBox, HullFormat, Shell, ShellStats, Vec3
from keel_schema.export import build_schema


def test_shell_roundtrip() -> None:
    shell = Shell(
        id="abc",
        filename="wigley.step",
        format=HullFormat.STEP,
        imported_at=datetime.now(UTC),
        bbox=BoundingBox(min=Vec3(x=0, y=-5000, z=0), max=Vec3(x=100000, y=5000, z=6250)),
        stats=ShellStats(
            face_count=3, shell_count=1, solid_count=1, surface_area_m2=1.0, closed=True
        ),
        mesh_url="/api/shells/abc/mesh.glb",
        tessellation_ms=1.0,
        import_ms=1.0,
    )
    assert Shell.model_validate_json(shell.model_dump_json()) == shell


def test_schema_has_root_models() -> None:
    defs = build_schema()["$defs"]
    assert isinstance(defs, dict)
    for name in ("Project", "Vessel", "Shell", "Operation", "ShellStats"):
        assert name in defs
