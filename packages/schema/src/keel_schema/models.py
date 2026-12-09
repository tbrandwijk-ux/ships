"""Keel data model, iteration 0.

Only the part needed to import and show a shell is filled in. Grid, members and rules follow
in later iterations and will hang off :class:`Vessel` (see docs/VISION.md section 4).

Conventions (ADR 004):
- Internal length unit is millimetre (OCCT default). Areas in m2 and volumes in m3 are
  reported for readability and are labelled as such.
- Ship axes: x forward, y to port, z up.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "0.1.0"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class Vec3(_Model):
    x: float
    y: float
    z: float


class BoundingBox(_Model):
    """Axis-aligned bounding box in millimetres, ship axes."""

    min: Vec3
    max: Vec3


class HullFormat(StrEnum):
    STEP = "step"
    IGES = "iges"


class ShellIssue(_Model):
    severity: Literal["info", "warning", "error"]
    code: str = Field(description="Stable machine-readable code, e.g. 'open_shell'.")
    message: str


class ShellStats(_Model):
    face_count: int
    shell_count: int
    solid_count: int
    surface_area_m2: float
    closed: bool = Field(description="True if every shell in the import is closed (watertight).")
    volume_m3: float | None = Field(
        default=None, description="Enclosed volume, only when the shell is closed."
    )


class Shell(_Model):
    """The imported hull/deck/superstructure surfaces. Read-only after import."""

    id: str
    filename: str
    format: HullFormat
    imported_at: datetime
    bbox: BoundingBox
    stats: ShellStats
    issues: list[ShellIssue] = Field(default_factory=list)
    mesh_url: str = Field(description="URL of the binary glTF tessellation (metres, Y-up).")
    tessellation_ms: float
    import_ms: float


class Vessel(_Model):
    id: str
    name: str
    shell: Shell | None = None


class OperationAuthor(StrEnum):
    HUMAN = "human"
    AI = "ai"


class Operation(_Model):
    """One entry in the shared operation log (human and AI edits alike).

    Not used yet in iteration 0; defined now so the log format is fixed early.
    """

    id: str
    seq: int
    author: OperationAuthor
    kind: str = Field(description="Operation type, e.g. 'import_shell', 'set_frame_spacing'.")
    params: dict[str, Any] = Field(default_factory=dict)
    prompt: str | None = Field(default=None, description="User prompt, when author is ai.")
    created_at: datetime


class Project(_Model):
    schema_version: str = SCHEMA_VERSION
    id: str
    name: str
    vessels: list[Vessel] = Field(default_factory=list)
    operations: list[Operation] = Field(default_factory=list)
