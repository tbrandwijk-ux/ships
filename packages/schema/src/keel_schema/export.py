"""Write the JSON Schema for all shared models (input for TS type generation)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import BaseModel
from pydantic.json_schema import models_json_schema

from keel_schema.models import (
    SCHEMA_VERSION,
    AddMember,
    AgentCheck,
    AgentQuestion,
    AgentReply,
    AgentRequest,
    AgentStatus,
    ApplyTemplate,
    CopyMemberEdits,
    DeleteMember,
    GridView,
    MarkProductionReady,
    Operation,
    OverrideKind,
    OverrideMember,
    OverrideMembers,
    Production,
    Project,
    ResetGrid,
    RestoreMember,
    Rollback,
    SaveTemplate,
    SetFrameSpacing,
    SetGeneratorParams,
    SetLongitudinalSpacing,
    Shell,
    Structure,
    StructureProgress,
    Vessel,
)

ROOT_MODELS: list[type[BaseModel]] = [
    Project,
    Vessel,
    Shell,
    Operation,
    GridView,
    SetFrameSpacing,
    SetLongitudinalSpacing,
    ResetGrid,
    SetGeneratorParams,
    Structure,
    StructureProgress,
    OverrideKind,
    OverrideMembers,
    OverrideMember,
    DeleteMember,
    RestoreMember,
    AddMember,
    CopyMemberEdits,
    SaveTemplate,
    ApplyTemplate,
    MarkProductionReady,
    AgentRequest,
    Rollback,
    AgentReply,
    AgentQuestion,
    AgentCheck,
    AgentStatus,
    Production,
]


def _strip_property_titles(node: object) -> None:
    """Drop per-field titles; they make json2ts emit one alias type per field."""
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict):
            for prop in props.values():
                if isinstance(prop, dict):
                    prop.pop("title", None)
                    if "$ref" in prop:  # a described $ref makes json2ts emit a duplicate type
                        prop.pop("description", None)
        for value in node.values():
            _strip_property_titles(value)
    elif isinstance(node, list):
        for item in node:
            _strip_property_titles(item)


def build_schema() -> dict[str, object]:
    _, schema = models_json_schema(
        [(m, "serialization") for m in ROOT_MODELS],
        title="Keel",
    )
    _strip_property_titles(schema)
    # json-schema-to-typescript only emits types reachable from the root, so reference
    # every definition from a root object.
    defs = schema.get("$defs", {})
    assert isinstance(defs, dict)
    schema["type"] = "object"
    schema["properties"] = {name: {"$ref": f"#/$defs/{name}"} for name in sorted(defs)}
    schema["additionalProperties"] = False
    schema["$comment"] = f"Generated from keel_schema {SCHEMA_VERSION}. Do not edit."
    return schema


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[2] / "schema.json"
    out.write_text(json.dumps(build_schema(), indent=2, sort_keys=True) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
