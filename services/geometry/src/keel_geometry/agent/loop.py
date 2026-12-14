"""The agent loop: the model calls tools until it answers (ADR 013).

A manual loop over the Messages API rather than a hosted agent: the tools run inside the
geometry service against its own store, and the same code works on Bedrock (EU) and on the
Claude API.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Sequence
from typing import Any

from keel_schema import AgentReply

from keel_geometry import service
from keel_geometry.agent.llm import LlmClient, LlmConfig, LlmUnavailableError, Provider, make_client
from keel_geometry.agent.prompt import SYSTEM_PROMPT
from keel_geometry.agent.tools import TOOLS, ToolContext, member_row, run_tool, verify
from keel_geometry.store import ShellStore

log = logging.getLogger(__name__)

MAX_TURNS = 12
MAX_TOKENS = 8000

ClientFactory = Callable[[Provider], LlmClient]

# At most this many selected members are described in full; the rest by id only.
MAX_SELECTION_ROWS = 60


def selection_note(shell_id: str, store: ShellStore, selection: Sequence[str]) -> str | None:
    """What the user has selected in the model (ADR 035), as a note before the prompt."""
    if not selection:
        return None
    by_id = {m.id: m for m in service.structure(shell_id, store).members}
    found = [by_id[i] for i in selection if i in by_id]
    if not found:
        return None
    rows = [member_row(m) for m in found[:MAX_SELECTION_ROWS]]
    rest = [m.id for m in found[MAX_SELECTION_ROWS:]]
    note = {"selected_count": len(found), "selected": rows}
    if rest:
        note["also_selected_ids"] = rest
    return "Selected in the model (the user's 'this' / 'these' / 'deze'):\n" + json.dumps(
        note, ensure_ascii=False
    )


def _retryable(exc: Exception) -> bool:
    """Errors worth trying the next provider for: unreachable, overloaded, rate limited."""
    import anthropic

    if isinstance(exc, anthropic.APIConnectionError | anthropic.RateLimitError):
        return True
    return isinstance(exc, anthropic.APIStatusError) and exc.status_code >= 500


def _text(content: list[Any]) -> str:
    return "\n\n".join(b.text for b in content if getattr(b, "type", None) == "text").strip()


def run_agent(
    shell_id: str,
    prompt: str,
    store: ShellStore,
    config: LlmConfig,
    client_factory: ClientFactory = make_client,
    selection: Sequence[str] = (),
) -> AgentReply:
    if not config.available:
        raise LlmUnavailableError("No language model configured (set KEEL_LLM_PROVIDER).")
    store.get(shell_id)  # KeyError for an unknown shell, before any model call
    t0 = time.perf_counter()
    ctx = ToolContext(shell_id=shell_id, store=store, prompt=prompt)
    note = selection_note(shell_id, store, selection)
    content: Any = (
        prompt
        if note is None
        else [{"type": "text", "text": note}, {"type": "text", "text": prompt}]
    )
    messages: list[dict[str, Any]] = [{"role": "user", "content": content}]
    providers = list(config.providers)
    provider = providers[0]
    client = client_factory(provider)
    stop_reason = "max_turns"
    reply = ""

    for turn in range(MAX_TURNS):
        request: dict[str, Any] = {
            "max_tokens": MAX_TOKENS,
            "system": SYSTEM_PROMPT,
            "tools": TOOLS,
            "messages": messages,
            "output_config": {"effort": config.effort},
            # Caches tools + system + the conversation so far between loop turns.
            "cache_control": {"type": "ephemeral"},
        }
        while True:
            try:
                response = client.messages.create(model=provider.model, **request)
                break
            except Exception as exc:
                # Fail over only before the first answer: thinking blocks from one provider
                # are not replayed to another.
                if turn == 0 and len(providers) > 1 and _retryable(exc):
                    log.warning("agent: %s unavailable (%s), trying next", provider.name, exc)
                    providers.pop(0)
                    provider = providers[0]
                    client = client_factory(provider)
                    continue
                raise
        stop_reason = response.stop_reason or "unknown"
        if stop_reason == "refusal":
            reply = (
                "Het taalmodel heeft dit verzoek geweigerd. Er is niets aan het model "
                "veranderd; probeer het anders te formuleren."
            )
            break
        messages.append({"role": "assistant", "content": response.content})
        calls = [b for b in response.content if getattr(b, "type", None) == "tool_use"]
        if stop_reason == "max_tokens":
            reply = _text(response.content) or "Het antwoord werd te lang en is afgebroken."
            break
        if stop_reason == "pause_turn":
            continue
        if not calls:
            reply = _text(response.content)
            break
        results = []
        for call in calls:
            text, is_error = run_tool(ctx, call.name, call.input)
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": text,
                    "is_error": is_error,
                }
            )
        messages.append({"role": "user", "content": results})
    else:
        reply = (
            "Ik ben gestopt na te veel stappen. De bewerkingen tot nu toe staan in het "
            "logboek en kunnen ongedaan gemaakt worden."
        )

    result = AgentReply(
        shell_id=shell_id,
        prompt=prompt,
        reply=reply or "(geen antwoord)",
        operations=ctx.applied,
        steps=ctx.steps,
        questions=ctx.questions,
        checks=verify(ctx),
        stop_reason=stop_reason,
        provider=provider.name,
        model=provider.model,
        compute_ms=(time.perf_counter() - t0) * 1000,
    )
    log.info(
        "agent %s: %d ops, %d steps, stop %s, %.0f ms (%s)",
        shell_id,
        len(result.operations),
        len(result.steps),
        stop_reason,
        result.compute_ms,
        provider.name,
    )
    return result
