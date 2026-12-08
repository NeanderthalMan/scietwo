"""Structured calls for the non-coding agents (extractors, critics, reviewers).

Every agent answers with JSON validated against a pydantic model, so the
pipeline branches on fields, never on prose.
"""

from __future__ import annotations

import copy
from typing import Any, Protocol, TypeVar

import anthropic
from pydantic import BaseModel

from .config import Models
from .state import Run

T = TypeVar("T", bound=BaseModel)

# Per-MTok (input, output) USD for the spend ledger; cache reads are ignored here.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-fable-5-2": (8.0, 40.0),
}
# Models that take the server-side refusal fallback parameter.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}


class AgentRefused(RuntimeError):
    pass


class LLM(Protocol):
    def structured(self, role: str, system: str, prompt: str, schema: type[T]) -> T: ...


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Pydantic JSON schema with additionalProperties=false on every object."""
    schema = copy.deepcopy(model.model_json_schema())

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                node["additionalProperties"] = False
                node.setdefault("required", list(node.get("properties", {}).keys()))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return schema


class ClaudeLLM:
    def __init__(self, models: Models, run: Run | None = None, client: anthropic.Anthropic | None = None):
        self.models = models
        self.run = run
        self.client = client or anthropic.Anthropic()

    def structured(self, role: str, system: str, prompt: str, schema: type[T]) -> T:
        model = self.models.for_role(role)
        kwargs: dict[str, Any] = dict(
            model=model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            thinking={"type": "adaptive"},
            output_config={
                "effort": self.models.effort,
                "format": {"type": "json_schema", "schema": strict_schema(schema)},
            },
        )
        if model in FALLBACK_MODELS:
            # On a safety decline the API re-runs the request on a fallback model.
            kwargs["betas"] = ["server-side-fallback-2026-07-01"]
            kwargs["fallbacks"] = "default"
            resp = self.client.beta.messages.create(**kwargs)
        else:
            resp = self.client.messages.create(**kwargs)

        self._record(role, resp)
        if resp.stop_reason == "refusal":
            detail = resp.stop_details.explanation if resp.stop_details else ""
            raise AgentRefused(f"{role}: model declined ({detail})")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError(f"{role}: output hit max_tokens; answer truncated")
        text = next(b.text for b in resp.content if b.type == "text")
        return schema.model_validate_json(text)

    def _record(self, role: str, resp: Any) -> None:
        if not self.run:
            return
        u = resp.usage
        pin, pout = PRICES.get(resp.model, (0.0, 0.0))
        cost = (u.input_tokens * pin + u.output_tokens * pout) / 1e6
        self.run.log(
            "spend.llm",
            role=role,
            model=resp.model,
            input_tokens=u.input_tokens,
            output_tokens=u.output_tokens,
            cost_usd=round(cost, 6),
            request_id=getattr(resp, "_request_id", None),
        )
