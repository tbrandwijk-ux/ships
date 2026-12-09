"""Keel shared data model.

Pydantic models here are the single source of truth. ``keel-schema-export`` writes a JSON
Schema, from which ``packages/schema/ts/generated.ts`` is generated (see ADR 003).
"""

from keel_schema.models import (
    SCHEMA_VERSION,
    BoundingBox,
    HullFormat,
    Operation,
    OperationAuthor,
    Project,
    Shell,
    ShellIssue,
    ShellStats,
    Vec3,
    Vessel,
)

__all__ = [
    "SCHEMA_VERSION",
    "BoundingBox",
    "HullFormat",
    "Operation",
    "OperationAuthor",
    "Project",
    "Shell",
    "ShellIssue",
    "ShellStats",
    "Vec3",
    "Vessel",
]
