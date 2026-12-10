"""Structured calls for the non-coding agents (extractors, critics, reviewers).

Every agent answers with JSON validated against a pydantic model, so the
pipeline branches on fields, never on prose.
"""

from __future__ import annotations

import copy
import json
import subprocess
from typing import Any, Protocol, TypeVar

import anthropic
from pydantic import BaseModel

from .config import Config, Models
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


class BackendError(RuntimeError):
    """The backend could not be reached or used at all: no `claude` on PATH, a Claude
    Code too old for the flags below, a timeout. The message is written for the user."""


# Claude Code versions for the `claude -p` flags ClaudeCodeLLM passes. MIN is the earliest
# release whose changelog shows every one of them present (--no-session-persistence is
# the last to appear there), so it is a safe floor, not a proven first version.
CLAUDE_CODE_MIN = "2.1.323"
CLAUDE_CODE_TESTED = "2.1.341"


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


class ClaudeCodeLLM:
    """The same structured calls, made through headless Claude Code (`claude -p`).

    It bills whatever Claude Code is logged in with, so a claude.ai subscription works
    and no Console credits are needed. Each call is stripped down to the role itself:
    no tools, no MCP servers, no settings or hooks (so no global CLAUDE.md), our system
    prompt in place of Claude Code's, and no saved session. That keeps a call at about
    a thousand tokens of overhead instead of tens of thousands.

    `cost_usd` in the ledger is Claude Code's API-equivalent estimate. On a subscription
    nothing is charged per call; the estimate is what `scietwo show` totals against
    run_budget_usd. Nothing stops a run at that figure yet. Adaptive thinking and the
    server-side refusal fallback are not exposed by `claude -p`; `--effort` is.
    """

    def __init__(self, models: Models, run: Run | None = None, runner=None,
                 claude_bin: str = "claude", timeout_s: int = 900):
        self.models = models
        self.run = run
        self.runner = runner  # None = subprocess.run, looked up at call time
        self.claude_bin = claude_bin
        self.timeout_s = timeout_s

    def command(self, role: str, system: str, schema: type[BaseModel]) -> list[str]:
        return [
            self.claude_bin, "-p",
            "--output-format", "json",
            "--json-schema", json.dumps(strict_schema(schema)),
            "--model", self.models.for_role(role),
            "--effort", self.models.effort,
            "--system-prompt", system,
            "--tools", "",
            "--strict-mcp-config",
            "--setting-sources", "",
            "--no-session-persistence",
        ]

    def structured(self, role: str, system: str, prompt: str, schema: type[T]) -> T:
        cmd = self.command(role, system, schema)
        cwd = str(self.run.root) if self.run else None
        try:
            proc = (self.runner or subprocess.run)(cmd, cwd=cwd, input=prompt, capture_output=True, text=True,
                                                   timeout=self.timeout_s)
        except FileNotFoundError:
            raise BackendError(
                f"`{self.claude_bin}` was not found on PATH. Install Claude Code "
                "(https://claude.com/claude-code) and log in, or use --backend api."
            ) from None
        except subprocess.TimeoutExpired:
            raise BackendError(f"{role}: claude -p gave no answer within {self.timeout_s}s") from None
        try:
            out = json.loads(proc.stdout)
        except (json.JSONDecodeError, TypeError):
            if "unknown option" in (proc.stderr or ""):
                raise BackendError(
                    f"this Claude Code does not support a flag scietwo needs "
                    f"({proc.stderr.strip().splitlines()[-1]}). scietwo needs Claude Code "
                    f"{CLAUDE_CODE_MIN} or later (tested with {CLAUDE_CODE_TESTED}); "
                    "update with `claude update`."
                ) from None
            raise RuntimeError(
                f"{role}: claude -p gave no JSON (exit {proc.returncode}): "
                f"{(proc.stderr or proc.stdout or '')[-500:]}"
            ) from None
        self._record(role, out)
        if out.get("stop_reason") == "refusal":
            raise AgentRefused(f"{role}: model declined")
        if out.get("is_error") or out.get("structured_output") is None:
            raise RuntimeError(f"{role}: claude -p failed: {str(out.get('result'))[:500]}")
        return schema.model_validate(out["structured_output"])

    def _record(self, role: str, out: dict[str, Any]) -> None:
        if not self.run:
            return
        u = out.get("usage") or {}
        self.run.log(
            "spend.llm",
            role=role,
            model=self.models.for_role(role),
            backend="claude-code",
            input_tokens=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
            + u.get("cache_read_input_tokens", 0),
            output_tokens=u.get("output_tokens", 0),
            cost_usd=round(float(out.get("total_cost_usd") or 0.0), 6),
            session_id=out.get("session_id"),
        )


def make_llm(cfg: Config, run: Run | None = None) -> LLM:
    """The LLM for the config's backend: `claude-code` (subscription) or `api` (Console)."""
    if cfg.llm_backend == "api":
        return ClaudeLLM(cfg.models, run=run)
    return ClaudeCodeLLM(cfg.models, run=run)
