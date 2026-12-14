"""The agent's tools. Every edit goes through the same operation DSL and log as a human edit
(author ai, with the prompt), so the agent cannot do anything the UI cannot (ADR 013)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from keel_schema import (
    AgentCheck,
    AgentQuestion,
    AgentStep,
    Member,
    MemberKind,
    Operation,
    OperationAuthor,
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


class ApplyInput(_Input):
    operations: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_OPERATIONS_PER_CALL)
    reason: str = Field(description="One sentence: why, for the operation log.")


class ClarifyInput(_Input):
    questions: list[AgentQuestion] = Field(min_length=1, max_length=3)


CheckField = Literal[
    "count",
    "thickness_mm",
    "web_height_mm",
    "profile",
    "material",
    "corner_radius_mm",
    "hole_diameter_mm",
    "arm_mm",
]


class Expectation(_Input):
    claim: str = Field(
        description="The claim in the user's language, e.g. '18 webspanten 1400 mm'."
    )
    member_ids: list[str] = Field(default_factory=list)
    member_kind: MemberKind | None = Field(
        default=None, description="All members of this kind (on top of member_ids)."
    )
    field: CheckField
    value: float | str = Field(description="Expected value; for 'count' the number of members.")


class ExpectInput(_Input):
    expectations: list[Expectation] = Field(min_length=1, max_length=10)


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
            "spacings, generator parameters (as set and with defaults resolved), member counts "
            "per kind, the profile catalogue and the last operations in the log. Call this "
            "first."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "list_members",
        "description": (
            "List structural members (id, kind, frame, plane, scantlings), optionally "
            f"filtered. At most {MAX_MEMBER_ROWS} rows."
        ),
        "input_schema": _schema(ListMembersInput),
    },
    {
        "name": "clarify",
        "description": (
            "Ask the user 1-3 short questions instead of guessing, each with up to 4 answers "
            "to click. Use when the request is ambiguous; then end your turn with a short "
            "text. The user's answer comes back as a new message."
        ),
        "input_schema": _schema(ClarifyInput),
    },
    {
        "name": "expect",
        "description": (
            "State what the model should look like after your edits, e.g. 18 web frames with "
            "web_height_mm 1400. Keel re-measures every expectation after your last edit and "
            "shows the user a check or a cross next to each claim. Call it once, after "
            "apply_operations, for every concrete claim you make in your answer."
        ),
        "input_schema": _schema(ExpectInput),
    },
    {
        "name": "apply_operations",
        "description": (
            "Apply edits to the vessel, in order, through the same operation log as manual "
            "edits (the user can undo each one). set_generator_params "
            "REPLACES all parameters: copy the current values from get_vessel_state and change "
            "only what is asked. Units are mm. Stops at the first invalid operation; earlier "
            "ones stay applied. Returns the regenerated structure summary, so you can see "
            "the effect."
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
    questions: list[AgentQuestion] = field(default_factory=list)
    expectations: list[Expectation] = field(default_factory=list)


def _counts(structure: Structure) -> dict[str, Any]:
    return {
        "members_per_kind": dict(Counter(m.kind.value for m in structure.members)),
        "deleted_members": structure.deleted,
    }


def get_vessel_state(ctx: ToolContext, _: dict[str, Any]) -> dict[str, Any]:
    shell = ctx.store.get(ctx.shell_id)
    state = service.vessel_state(ctx.shell_id, ctx.store)
    structure = service.structure(ctx.shell_id, ctx.store)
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
        **_counts(structure),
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
    rows = []
    for m in structure.members:
        if args.kind and m.kind != args.kind:
            continue
        if args.frame_from is not None and (m.frame is None or m.frame < args.frame_from):
            continue
        if args.frame_to is not None and (m.frame is None or m.frame > args.frame_to):
            continue
        rows.append(member_row(m))
    return {
        "count": len(rows),
        "members": rows[:MAX_MEMBER_ROWS],
        "truncated": len(rows) > MAX_MEMBER_ROWS,
    }


def member_row(m: Member) -> dict[str, Any]:
    """One member as the agent sees it: id, kind, name and the editable key fields."""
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
    if m.overridden:
        row["overridden"] = m.overridden
    if m.source.value != "generated":
        row["source"] = m.source.value
    return row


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
    result: dict[str, Any] = {"applied": done, **_counts(structure)}
    result["structure_issues"] = [i.message for i in structure.issues][:10]
    if error:
        result["error"] = error
    return result


def clarify(ctx: ToolContext, raw: dict[str, Any]) -> dict[str, Any]:
    ctx.questions = ClarifyInput.model_validate(raw).questions
    return {"shown": len(ctx.questions), "note": "End your turn now with a short text."}


def expect(ctx: ToolContext, raw: dict[str, Any]) -> dict[str, Any]:
    ctx.expectations = ExpectInput.model_validate(raw).expectations
    return {"noted": len(ctx.expectations), "note": "Keel verifies these after your answer."}


def _value(m: Member, name: str) -> float | str | None:
    if name == "profile":
        return m.profile.designation if m.profile else None
    if name == "material":
        return m.material.value
    v = getattr(m, name)
    return float(v) if v is not None else None


def _fmt(v: float | str | None) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def _same(a: float | str | None, b: float | str) -> bool:
    if isinstance(b, str) or isinstance(a, str) or a is None:
        return str(a).replace(" ", "").lower() == str(b).replace(" ", "").lower()
    return abs(a - b) <= 0.01 * max(1.0, abs(b))


def verify(ctx: ToolContext) -> list[AgentCheck]:
    """Re-measure the agent's expectations on the current structure (ADR 036)."""
    if not ctx.expectations:
        return []
    members = service.structure(ctx.shell_id, ctx.store).members
    by_id = {m.id: m for m in members}
    checks = []
    for e in ctx.expectations:
        chosen = {i: by_id[i] for i in e.member_ids if i in by_id}
        missing = [i for i in e.member_ids if i not in by_id]
        if e.member_kind is not None:
            chosen.update({m.id: m for m in members if m.kind == e.member_kind})
        found = list(chosen.values())
        if e.field == "count":
            ok = _same(float(len(found)), e.value)
            detail = f"{len(found)} onderdelen gevonden"
        elif not found:
            ok, detail = False, "geen onderdelen gevonden"
        else:
            wrong = [m for m in found if not _same(_value(m, e.field), e.value)]
            ok = not wrong and not missing
            if wrong:
                seen = sorted({_fmt(_value(m, e.field)) for m in wrong})
                detail = f"{len(wrong)} van {len(found)} wijken af ({', '.join(seen[:3])})"
            else:
                detail = f"alle {len(found)} gemeten: {_fmt(_value(found[0], e.field))}"
        if missing:
            detail += f"; niet gevonden: {', '.join(missing[:3])}"
        checks.append(AgentCheck(claim=e.claim, ok=ok, detail=detail))
    return checks


HANDLERS: dict[str, Callable[[ToolContext, dict[str, Any]], dict[str, Any]]] = {
    "get_vessel_state": get_vessel_state,
    "list_members": list_members,
    "apply_operations": apply_operations,
    "clarify": clarify,
    "expect": expect,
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
    if name == "clarify":
        return f"{result['shown']} vraag/vragen gesteld"
    if name == "expect":
        return f"{result['noted']} controle(s) opgegeven"
    return "toestand gelezen"
