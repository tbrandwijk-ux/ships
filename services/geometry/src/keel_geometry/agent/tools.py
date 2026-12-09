"""The agent's tools. Every edit goes through the same operation DSL and log as a human edit
(author ai, with the prompt), so the agent cannot do anything the UI cannot (ADR 013)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from keel_schema import (
    AgentStep,
    CheckStatus,
    MemberKind,
    Operation,
    OperationAuthor,
    RuleReport,
    Structure,
    VesselOperation,
)
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from keel_geometry import service
from keel_geometry.grid import GridError
from keel_geometry.store import ShellStore
from keel_geometry.structure import profiles
from keel_geometry.structure.edits import EditError

MAX_MEMBER_ROWS = 150
MAX_CHECK_ROWS = 80
MAX_OPERATIONS_PER_CALL = 20

_OPS: TypeAdapter[list[VesselOperation]] = TypeAdapter(list[VesselOperation])


class ToolInputError(ValueError):
    """The model sent input that does not fit the tool; reported back as an error result."""


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListMembersInput(_Input):
    kind: MemberKind | None = None
    frame_from: int | None = None
    frame_to: int | None = None
    status: CheckStatus | None = Field(
        default=None, description="Only members whose worst rule check has this status."
    )


class RuleReportInput(_Input):
    only_problems: bool = Field(default=True, description="Only 'fail' and 'tight' checks.")


class ApplyInput(_Input):
    operations: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_OPERATIONS_PER_CALL)
    reason: str = Field(description="One sentence: why, for the operation log.")


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()
    schema.pop("title", None)
    return schema


def _drop_key(node: Any, key: str) -> None:
    if isinstance(node, dict):
        node.pop(key, None)
        for value in node.values():
            _drop_key(value, key)
    elif isinstance(node, list):
        for value in node:
            _drop_key(value, key)


def _operations_schema() -> dict[str, Any]:
    """apply_operations input: a list of VesselOperation (JSON Schema from the Pydantic DSL)."""
    item = TypeAdapter(VesselOperation).json_schema()
    _drop_key(item, "discriminator")  # OpenAPI keyword, not JSON Schema; "kind" is a const
    defs = item.pop("$defs", {})
    # The server assigns ids of added members; keep the model from inventing them.
    add = defs.get("AddMember", {}).get("properties", {})
    add.pop("member_id", None)
    return {
        "type": "object",
        "properties": {
            "operations": {
                "type": "array",
                "items": item,
                "minItems": 1,
                "maxItems": MAX_OPERATIONS_PER_CALL,
            },
            "reason": {"type": "string", "description": "One sentence: why, for the log."},
        },
        "required": ["operations", "reason"],
        "additionalProperties": False,
        "$defs": defs,
    }


TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_vessel_state",
        "description": (
            "Current state of the vessel: hull size, frame zones and spacings, longitudinal "
            "spacings, generator parameters (as set and with defaults resolved), rule-check "
            "inputs, member counts per kind, rule-check status counts, the profile catalogue "
            "and the last operations in the log. Call this first."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "list_members",
        "description": (
            "List structural members (id, kind, frame, plane, scantlings, worst rule-check "
            f"status and utilisation), optionally filtered. At most {MAX_MEMBER_ROWS} rows."
        ),
        "input_schema": _schema(ListMembersInput),
    },
    {
        "name": "get_rule_report",
        "description": (
            "ISO 12215-5 scantling check of the current structure: basis (LWL, draft, design "
            "category, pressures' inputs), issues, and per-member checks with required vs "
            "present values. The formulas are not yet verified against the standard: say so "
            "when you rely on them."
        ),
        "input_schema": _schema(RuleReportInput),
    },
    {
        "name": "apply_operations",
        "description": (
            "Apply edits to the vessel, in order, through the same operation log as manual "
            "edits (the user can undo each one). set_generator_params and set_rule_params "
            "REPLACE all parameters: copy the current values from get_vessel_state and change "
            "only what is asked. Units are mm. Stops at the first invalid operation; earlier "
            "ones stay applied. Returns the regenerated structure summary and rule-check "
            "counts, so you can see the effect."
        ),
        "input_schema": _operations_schema(),
    },
]


@dataclass
class ToolContext:
    shell_id: str
    store: ShellStore
    prompt: str
    applied: list[Operation] = field(default_factory=list)
    steps: list[AgentStep] = field(default_factory=list)


def _rules(ctx: ToolContext) -> RuleReport:
    return service.rules(ctx.shell_id, ctx.store)


def _worst(report: RuleReport) -> dict[str, tuple[CheckStatus, float | None]]:
    order = {
        CheckStatus.FAIL: 3,
        CheckStatus.TIGHT: 2,
        CheckStatus.OK: 1,
        CheckStatus.NOT_CHECKED: 0,
    }
    worst: dict[str, tuple[CheckStatus, float | None]] = {}
    for c in report.checks:
        current = worst.get(c.member_id)
        if current is None or (order[c.status], c.utilisation or 0) > (
            order[current[0]],
            current[1] or 0,
        ):
            worst[c.member_id] = (c.status, c.utilisation)
    return worst


def _counts(structure: Structure, report: RuleReport) -> dict[str, Any]:
    return {
        "members_per_kind": dict(Counter(m.kind.value for m in structure.members)),
        "rule_status_per_check": dict(Counter(c.status.value for c in report.checks)),
        "deleted_members": structure.deleted,
    }


def get_vessel_state(ctx: ToolContext, _: dict[str, Any]) -> dict[str, Any]:
    shell = ctx.store.get(ctx.shell_id)
    state = service.vessel_state(ctx.shell_id, ctx.store)
    structure = service.structure(ctx.shell_id, ctx.store)
    report = _rules(ctx)
    ops = service.operations(ctx.shell_id, ctx.store)
    b = shell.bbox
    return {
        "hull": {
            "file": shell.filename,
            "length_mm": round(b.max.x - b.min.x),
            "breadth_mm": round(b.max.y - b.min.y),
            "depth_mm": round(b.max.z - b.min.z),
            "bbox_mm": b.model_dump(),
        },
        "grid": state.grid.model_dump(),
        "generator_params": structure.params.model_dump(mode="json"),
        "generator_params_resolved": structure.resolved.model_dump(mode="json"),
        "rule_params": state.rule_params.model_dump(mode="json"),
        "rule_basis": report.basis.model_dump(mode="json"),
        **_counts(structure, report),
        "profile_catalogue": sorted(profiles.CATALOGUE),
        "recent_operations": [
            {
                "seq": o.seq,
                "author": o.author.value,
                "kind": o.kind,
                "params": o.params,
                "active": o.active,
            }
            for o in ops[-10:]
        ],
    }


def list_members(ctx: ToolContext, raw: dict[str, Any]) -> dict[str, Any]:
    args = ListMembersInput.model_validate(raw)
    structure = service.structure(ctx.shell_id, ctx.store)
    worst = _worst(_rules(ctx))
    rows = []
    for m in structure.members:
        if args.kind and m.kind != args.kind:
            continue
        if args.frame_from is not None and (m.frame is None or m.frame < args.frame_from):
            continue
        if args.frame_to is not None and (m.frame is None or m.frame > args.frame_to):
            continue
        status, util = worst.get(m.id, (CheckStatus.NOT_CHECKED, None))
        if args.status and status != args.status:
            continue
        row: dict[str, Any] = {"id": m.id, "kind": m.kind.value, "name": m.name}
        if m.frame is not None:
            row["frame"] = m.frame
        if m.plane is not None:
            row["plane"] = f"{m.plane.axis.value} = {m.plane.position_mm:.0f}"
        if m.thickness_mm is not None:
            row["thickness_mm"] = m.thickness_mm
        if m.web_height_mm is not None:
            row["web_height_mm"] = m.web_height_mm
        if m.profile is not None:
            row["profile"] = m.profile.designation
        row["material"] = m.material.value
        row["rule_status"] = status.value
        if util is not None:
            row["utilisation"] = round(util, 2)
        if m.overridden:
            row["overridden"] = m.overridden
        if m.source.value != "generated":
            row["source"] = m.source.value
        rows.append(row)
    return {
        "count": len(rows),
        "members": rows[:MAX_MEMBER_ROWS],
        "truncated": len(rows) > MAX_MEMBER_ROWS,
    }


def get_rule_report(ctx: ToolContext, raw: dict[str, Any]) -> dict[str, Any]:
    args = RuleReportInput.model_validate(raw)
    report = _rules(ctx)
    checks = [
        c
        for c in report.checks
        if not args.only_problems or c.status in (CheckStatus.FAIL, CheckStatus.TIGHT)
    ]
    checks.sort(key=lambda c: -(c.utilisation or 0))
    return {
        "standard": report.standard,
        "basis": report.basis.model_dump(mode="json"),
        "issues": [i.model_dump(mode="json") for i in report.issues],
        "status_counts": dict(Counter(c.status.value for c in report.checks)),
        "checks": [
            {
                "member_id": c.member_id,
                "rule": c.rule,
                "location": c.location,
                "quantity": c.quantity.value,
                "required": round(c.required, 2),
                "present": round(c.present, 2),
                "utilisation": round(c.utilisation, 2),
                "status": c.status.value,
                "pressure_kn_m2": c.pressure_kn_m2,
            }
            for c in checks[:MAX_CHECK_ROWS]
        ],
        "truncated": len(checks) > MAX_CHECK_ROWS,
    }


def apply_operations(ctx: ToolContext, raw: dict[str, Any]) -> dict[str, Any]:
    args = ApplyInput.model_validate(raw)
    try:
        ops = _OPS.validate_python(args.operations)
    except ValidationError as exc:
        raise ToolInputError(f"Invalid operation: {exc}") from exc
    done: list[str] = []
    error: str | None = None
    for i, op in enumerate(ops):
        member_id = getattr(op, "member_id", None)
        if op.kind != "add_member" and member_id is not None:
            # The log accepts any id (members can disappear after a regeneration); the
            # agent must name one that exists now.
            current = service.structure(ctx.shell_id, ctx.store)
            if member_id not in {m.id for m in current.members} | set(current.deleted):
                error = f"operation {i} ({op.kind}) rejected: no member {member_id!r}"
                break
        try:
            service.apply_operation(
                ctx.shell_id, op, ctx.store, author=OperationAuthor.AI, prompt=ctx.prompt
            )
        except (GridError, EditError, ValueError) as exc:
            error = f"operation {i} ({op.kind}) rejected: {exc}"
            break
        except KeyError as exc:
            error = (
                f"operation {i} ({op.kind}) rejected: unknown {exc.args[0] if exc.args else 'key'}"
            )
            break
        ctx.applied.append(service.operations(ctx.shell_id, ctx.store)[-1])
        done.append(op.kind)
    structure = service.structure(ctx.shell_id, ctx.store)
    report = _rules(ctx)
    result: dict[str, Any] = {"applied": done, **_counts(structure, report)}
    result["structure_issues"] = [i.message for i in structure.issues][:10]
    if error:
        result["error"] = error
    return result


HANDLERS: dict[str, Callable[[ToolContext, dict[str, Any]], dict[str, Any]]] = {
    "get_vessel_state": get_vessel_state,
    "list_members": list_members,
    "get_rule_report": get_rule_report,
    "apply_operations": apply_operations,
}


def run_tool(ctx: ToolContext, name: str, raw: Any) -> tuple[str, bool]:
    """Run one tool call. Returns (JSON result text, is_error)."""
    handler = HANDLERS.get(name)
    if handler is None:
        ctx.steps.append(AgentStep(tool=name, summary="onbekende tool", error=True))
        return f"Unknown tool {name!r}.", True
    if not isinstance(raw, dict):
        ctx.steps.append(AgentStep(tool=name, summary="ongeldige invoer", error=True))
        return "Tool input must be a JSON object.", True
    try:
        result = handler(ctx, raw)
    except (ValidationError, ToolInputError) as exc:
        ctx.steps.append(AgentStep(tool=name, summary="ongeldige invoer", error=True))
        return f"Invalid input: {exc}", True
    error = "error" in result
    ctx.steps.append(AgentStep(tool=name, summary=_summary(name, raw, result), error=error))
    return json.dumps(result, default=str), error


def _summary(name: str, raw: dict[str, Any], result: dict[str, Any]) -> str:
    if name == "apply_operations":
        text = f"{len(result['applied'])} bewerking(en): {', '.join(result['applied']) or '-'}"
        return f"{text}; {result['error']}" if "error" in result else text
    if name == "list_members":
        return f"{result['count']} leden"
    if name == "get_rule_report":
        return ", ".join(f"{k} {v}" for k, v in result["status_counts"].items())
    return "toestand gelezen"
