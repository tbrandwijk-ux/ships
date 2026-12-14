"""Design agent (ADR 013) against a scripted fake model: no network, no credentials."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient
from keel_geometry.agent import LlmConfig, LlmUnavailableError, run_agent
from keel_geometry.agent.llm import Provider, config_from_env
from keel_geometry.agent.tools import TOOLS
from keel_geometry.app import create_app
from keel_geometry.service import import_shell, operations, structure
from keel_geometry.store import ShellStore
from keel_schema import AgentReply, AgentStatus

Turn = Callable[[list[dict[str, Any]]], SimpleNamespace]

CONFIG = LlmConfig(providers=[Provider("bedrock", "anthropic.claude-opus-5-5", "eu-central-1")])


def text(t: str, stop: str = "end_turn") -> SimpleNamespace:
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=t)], stop_reason=stop)


def tool(name: str, args: dict[str, Any], call_id: str = "t1") -> SimpleNamespace:
    block = SimpleNamespace(type="tool_use", id=call_id, name=name, input=args)
    return SimpleNamespace(content=[block], stop_reason="tool_use")


def last_result(messages: list[dict[str, Any]]) -> tuple[dict[str, Any], bool]:
    block = messages[-1]["content"][0]
    assert block["type"] == "tool_result"
    return json.loads(block["content"]) if not block["is_error"] else {}, block["is_error"]


class FakeClient:
    """Plays a script of turns; each turn sees the conversation so far."""

    def __init__(self, turns: list[Turn]) -> None:
        self.turns = list(turns)
        self.requests: list[dict[str, Any]] = []
        self.messages = self

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.turns.pop(0)(kwargs["messages"])


@pytest.fixture
def yacht(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "yacht20.step").read_bytes(), "yacht20.step", store).id


def test_tool_schemas_are_json() -> None:
    names = {t["name"] for t in TOOLS}
    assert names == {"get_vessel_state", "list_members", "apply_operations", "clarify", "expect"}
    apply = next(t for t in TOOLS if t["name"] == "apply_operations")
    schema = apply["input_schema"]
    json.dumps(schema)
    kinds = {
        d["properties"]["kind"]["const"]
        for d in schema["$defs"].values()
        if "kind" in d.get("properties", {})
    }
    assert {"set_frame_spacing", "override_member", "add_member"} <= kinds
    assert "set_rule_params" not in kinds
    assert "member_id" not in schema["$defs"]["AddMember"]["properties"]


def test_agent_edits_through_the_log(yacht: str, store: ShellStore) -> None:
    def change_spacing(messages: list[dict[str, Any]]) -> SimpleNamespace:
        state, error = last_result(messages)
        assert not error
        assert state["members_per_kind"]["frame"] > 0
        zone = state["grid"]["frames"]["zones"][1]["id"]
        op = {"kind": "set_frame_spacing", "zone_id": zone, "spacing_mm": 500}
        return tool("apply_operations", {"operations": [op], "reason": "asked"}, "t2")

    def answer(messages: list[dict[str, Any]]) -> SimpleNamespace:
        result, error = last_result(messages)
        assert not error and result["applied"] == ["set_frame_spacing"]
        assert "members_per_kind" in result
        return text("Spantafstand middenschip is nu 500 mm.")

    fake = FakeClient([lambda m: tool("get_vessel_state", {}), change_spacing, answer])
    prompt = "Zet de spantafstand midscheeps op 500 mm"
    reply = run_agent(yacht, prompt, store, CONFIG, lambda p: fake)

    assert reply.reply == "Spantafstand middenschip is nu 500 mm."
    assert [s.tool for s in reply.steps] == ["get_vessel_state", "apply_operations"]
    assert len(reply.operations) == 1
    logged = operations(yacht, store)[-1]
    assert logged.author == "ai" and logged.prompt == prompt and logged.kind == "set_frame_spacing"
    # Stable prefix for caching, explicit effort, the EU model id.
    first = fake.requests[0]
    assert first["model"] == "anthropic.claude-opus-5-5"
    assert first["output_config"] == {"effort": "medium"}
    assert first["cache_control"] == {"type": "ephemeral"}
    assert "tool_choice" not in first  # forcing a tool returns a 400 on Opus 5.5


def test_invalid_operation_is_reported_back(yacht: str, store: ShellStore) -> None:
    bad = {"kind": "set_frame_spacing", "zone_id": "nope", "spacing_mm": 10}

    def check(messages: list[dict[str, Any]]) -> SimpleNamespace:
        _, error = last_result(messages)
        assert error
        return tool(
            "apply_operations",
            {"operations": [{"kind": "delete_member", "member_id": "frame:99999"}], "reason": "x"},
            "t3",
        )

    def check2(messages: list[dict[str, Any]]) -> SimpleNamespace:
        block = messages[-1]["content"][0]
        assert block["is_error"] and "rejected" in block["content"]
        return text("Dat lukte niet.")

    fake = FakeClient(
        [lambda m: tool("apply_operations", {"operations": [bad], "reason": "x"}), check, check2]
    )
    reply = run_agent(yacht, "doe iets raars", store, CONFIG, lambda p: fake)
    assert reply.operations == []
    assert [s.error for s in reply.steps] == [True, True]
    assert operations(yacht, store) == []


def test_selection_reaches_the_model(yacht: str, store: ShellStore) -> None:
    """ADR 035: the selected members go along as a note before the prompt."""
    frames = [m.id for m in structure(yacht, store).members if m.kind == "frame"][:2]

    def edit(messages: list[dict[str, Any]]) -> SimpleNamespace:
        note, prompt = messages[0]["content"]
        assert "Selected in the model" in note["text"] and prompt["text"] == "maak deze 10 mm"
        selected = json.loads(note["text"].split("\n", 1)[1])
        assert [r["id"] for r in selected["selected"]] == frames
        op = {"kind": "override_members", "member_ids": frames, "changes": {"thickness_mm": 10}}
        return tool("apply_operations", {"operations": [op], "reason": "asked"})

    claims = {
        "expectations": [
            {
                "claim": "2 spanten 10 mm",
                "member_ids": frames,
                "field": "thickness_mm",
                "value": 10,
            },
            {"claim": "3 spanten", "member_ids": frames, "field": "count", "value": 3},
        ]
    }
    fake = FakeClient(
        [
            edit,
            lambda m: tool("expect", claims, "t2"),
            lambda m: text("Beide spanten zijn nu 10 mm."),
        ]
    )
    reply = run_agent(yacht, "maak deze 10 mm", store, CONFIG, lambda p: fake, selection=frames)
    assert [o.kind for o in reply.operations] == ["override_members"]
    # ADR 036: Keel re-measures the claims; the wrong count is caught.
    assert [(c.claim, c.ok) for c in reply.checks] == [
        ("2 spanten 10 mm", True),
        ("3 spanten", False),
    ]
    assert reply.checks[1].detail == "2 onderdelen gevonden"


def test_clarify_returns_questions(yacht: str, store: ShellStore) -> None:
    ask = {
        "questions": [{"question": "Welke kant op?", "options": ["Naar voren", "Naar achteren"]}]
    }
    fake = FakeClient([lambda m: tool("clarify", ask), lambda m: text("Welke kant op?")])
    reply = run_agent(yacht, "verschuif het schot", store, CONFIG, lambda p: fake)
    assert reply.questions[0].options == ["Naar voren", "Naar achteren"]
    assert reply.operations == []


def test_refusal_changes_nothing(yacht: str, store: ShellStore) -> None:
    fake = FakeClient([lambda m: SimpleNamespace(content=[], stop_reason="refusal")])
    reply = run_agent(yacht, "x", store, CONFIG, lambda p: fake)
    assert reply.stop_reason == "refusal" and "geweigerd" in reply.reply
    assert reply.operations == []


def test_failover_to_next_provider(yacht: str, store: ShellStore) -> None:
    class Down:
        @property
        def messages(self) -> Down:
            return self

        def create(self, **kwargs: Any) -> SimpleNamespace:
            request = httpx.Request("POST", "https://bedrock-mantle.eu-central-1.api.aws")
            raise anthropic.APIConnectionError(request=request)

    config = LlmConfig(providers=[CONFIG.providers[0], Provider("anthropic", "claude-opus-5-5")])
    fake = FakeClient([lambda m: text("ok")])
    reply = run_agent(
        yacht, "hoi", store, config, lambda p: Down() if p.name == "bedrock" else fake
    )
    assert reply.provider == "anthropic" and reply.reply == "ok"


def test_unconfigured(yacht: str, store: ShellStore) -> None:
    with pytest.raises(LlmUnavailableError):
        run_agent(yacht, "hoi", store, LlmConfig(), lambda p: FakeClient([]))


def test_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("KEEL_LLM_PROVIDER", "KEEL_LLM_MODEL", "KEEL_LLM_REGION", "KEEL_LLM_EFFORT"):
        monkeypatch.delenv(var, raising=False)
    for var in ("AWS_BEARER_TOKEN_BEDROCK", "AWS_ACCESS_KEY_ID", "AWS_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert not config_from_env().available
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "x")
    cfg = config_from_env()
    assert cfg.providers == [Provider("bedrock", "anthropic.claude-opus-5-5", "eu-central-1")]
    monkeypatch.setenv("KEEL_LLM_PROVIDER", "bedrock,anthropic")
    monkeypatch.setenv("KEEL_LLM_EFFORT", "high")
    cfg = config_from_env()
    assert [p.name for p in cfg.providers] == ["bedrock", "anthropic"] and cfg.effort == "high"
    monkeypatch.setenv("KEEL_LLM_PROVIDER", "openai")
    with pytest.raises(ValueError):
        config_from_env()


def test_agent_api(yacht: str, store: ShellStore) -> None:
    off = TestClient(create_app(store, llm=LlmConfig()))
    assert AgentStatus.model_validate(off.get("/api/agent").json()).available is False
    assert off.post(f"/api/shells/{yacht}/agent", json={"prompt": "hoi"}).status_code == 503

    fake = FakeClient([lambda m: text("Hallo.")])
    on = TestClient(create_app(store, llm=CONFIG, llm_client_factory=lambda p: fake))
    status = AgentStatus.model_validate(on.get("/api/agent").json())
    assert status.available and status.region == "eu-central-1"
    r = on.post(f"/api/shells/{yacht}/agent", json={"prompt": "hoi"})
    assert r.status_code == 200
    assert AgentReply.model_validate(r.json()).reply == "Hallo."
    assert on.post(f"/api/shells/{yacht}/agent", json={"prompt": ""}).status_code == 422
    assert on.post("/api/shells/nope/agent", json={"prompt": "hoi"}).status_code == 404
