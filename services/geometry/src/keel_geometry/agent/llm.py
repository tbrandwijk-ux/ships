"""Which language model the agent talks to, and where it runs (ADR 013).

Configuration is by environment variable, so no credentials live in the repository:

- ``KEEL_LLM_PROVIDER``: ``bedrock`` (Claude in Amazon Bedrock, EU region; the default when
  AWS credentials are present) or ``anthropic`` (the Claude API, processed outside the EU;
  development only). A comma-separated list (``bedrock,anthropic``) adds fallbacks that are
  tried in order when a provider is unreachable or overloaded.
- ``KEEL_LLM_REGION``: AWS region for Bedrock, default ``eu-central-1`` (Frankfurt).
- ``KEEL_LLM_MODEL``: model id override; default Claude Opus 5.5 for each provider.
- ``KEEL_LLM_EFFORT``: ``low`` / ``medium`` (default) / ``high``.

Credentials are read by the SDK clients themselves: ``AWS_BEARER_TOKEN_BEDROCK`` or the AWS
credential chain for Bedrock, ``ANTHROPIC_API_KEY`` for the Claude API.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Protocol

DEFAULT_REGION = "eu-central-1"
DEFAULT_MODELS = {
    "bedrock": "anthropic.claude-opus-5-5",
    "anthropic": "claude-opus-5-5",
}
EFFORTS = ("low", "medium", "high")


class LlmUnavailableError(RuntimeError):
    """No language model is configured (or none could be reached)."""


class LlmClient(Protocol):
    """The part of the Anthropic SDK client the agent uses: ``messages.create`` (tests pass a
    fake)."""

    @property
    def messages(self) -> Any: ...


@dataclass(frozen=True)
class Provider:
    name: str
    model: str
    region: str | None = None


@dataclass(frozen=True)
class LlmConfig:
    providers: list[Provider] = field(default_factory=list)
    effort: str = "medium"

    @property
    def available(self) -> bool:
        return bool(self.providers)


def _has_aws_credentials() -> bool:
    return bool(
        os.environ.get("AWS_BEARER_TOKEN_BEDROCK")
        or (os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY"))
        or os.environ.get("AWS_PROFILE")
    )


def config_from_env() -> LlmConfig:
    names = [n.strip() for n in os.environ.get("KEEL_LLM_PROVIDER", "").split(",") if n.strip()]
    if not names:
        if _has_aws_credentials():
            names = ["bedrock"]
        elif os.environ.get("ANTHROPIC_API_KEY"):
            names = ["anthropic"]
    region = os.environ.get("KEEL_LLM_REGION") or DEFAULT_REGION
    override = os.environ.get("KEEL_LLM_MODEL")
    providers: list[Provider] = []
    for i, name in enumerate(names):
        if name not in DEFAULT_MODELS:
            raise ValueError(f"Unknown KEEL_LLM_PROVIDER {name!r}; use bedrock or anthropic.")
        # The model override applies to the first provider only: ids differ per provider.
        model = override if (override and i == 0) else DEFAULT_MODELS[name]
        providers.append(Provider(name, model, region if name == "bedrock" else None))
    effort = os.environ.get("KEEL_LLM_EFFORT", "medium")
    if effort not in EFFORTS:
        raise ValueError(f"KEEL_LLM_EFFORT must be one of {EFFORTS}.")
    return LlmConfig(providers=providers, effort=effort)


def make_client(provider: Provider) -> LlmClient:
    """Build the SDK client for one provider (imported lazily: tests never need it)."""
    import anthropic

    client: LlmClient
    if provider.name == "bedrock":
        client = anthropic.AnthropicBedrockMantle(aws_region=provider.region)
    else:
        client = anthropic.Anthropic()
    return client
