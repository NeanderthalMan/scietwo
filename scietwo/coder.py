"""The coding agent: headless Claude Code (`claude -p`) in an isolated workspace.

The paper used Claude Code for exactly these roles (idea experiments, ablations,
rebuttal experiments, draft enhancement). Each call gets a dollar cap via
--max-budget-usd and works in a copy of the baseline under the run directory,
which lives outside this repo on purpose: the agent then edits a plain directory,
not files inside a git checkout whose hooks or edit guards could block it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .config import Config
from .state import Run

Runner = Callable[..., subprocess.CompletedProcess]


@dataclass
class CoderResult:
    ok: bool
    summary: str  # the agent's final message
    cost_usd: float
    results: dict[str, Any] | None  # parsed results file, if the run produced one
    session_id: str | None
    stderr: str = ""
    subtype: str = ""  # Claude Code's result subtype, e.g. success or error_max_budget_usd


class ClaudeCodeAgent:
    def __init__(
        self,
        allowed_tools: list[str],
        model: str | None = None,
        bare: bool = False,
        permission_mode: str = "acceptEdits",
        runner: Runner | None = None,  # None = subprocess.run, looked up at call time
        claude_bin: str = "claude",
    ):
        self.allowed_tools = allowed_tools
        self.model = model
        self.bare = bare
        self.permission_mode = permission_mode
        self.runner = runner
        self.claude_bin = claude_bin

    def command(self, task: str, budget_usd: float) -> list[str]:
        cmd = [
            self.claude_bin, "-p", task,
            "--output-format", "json",
            "--permission-mode", self.permission_mode,
            "--max-budget-usd", f"{budget_usd:.2f}",
            "--allowedTools", *self.allowed_tools,
        ]
        if self.model:
            cmd += ["--model", self.model]
        if self.bare:
            cmd.append("--bare")
        return cmd

    def run(
        self,
        workdir: Path,
        task: str,
        budget_usd: float,
        results_file: str = "results.json",
        timeout_s: int = 6 * 3600,
        role: str = "coder",
        run: Run | None = None,
    ) -> CoderResult:
        from .llm import BackendError  # here, not at the top: llm does not need the coder

        try:
            proc = (self.runner or subprocess.run)(
                self.command(task, budget_usd),
                cwd=workdir, capture_output=True, text=True, timeout=timeout_s,
            )
        except FileNotFoundError:
            raise BackendError(
                f"`{self.claude_bin}` was not found on PATH. The coding agent needs Claude Code "
                "(https://claude.com/claude-code), installed and logged in."
            ) from None
        except subprocess.TimeoutExpired:
            # The workspace may still hold usable code, so this is a failed call, not a crash.
            proc = subprocess.CompletedProcess(
                [], 1, json.dumps({"is_error": True, "result": f"coding agent timed out after {timeout_s}s"}), "")
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = {"is_error": True, "result": proc.stdout[-2000:]}
        results_path = Path(workdir) / results_file
        try:
            results = json.loads(results_path.read_text()) if results_path.exists() else None
        except (json.JSONDecodeError, OSError):
            results = None  # a half-written file is the agent's claim at best; see evaluate.measure
        res = CoderResult(
            ok=proc.returncode == 0 and not data.get("is_error", False),
            # A failed call has no `result`; Claude Code lists what went wrong under `errors`.
            summary=data.get("result") or "; ".join(str(e) for e in data.get("errors") or []),
            cost_usd=float(data.get("total_cost_usd", 0.0) or 0.0),
            results=results,
            session_id=data.get("session_id"),
            stderr=(proc.stderr or "")[-2000:],
            subtype=str(data.get("subtype") or ""),
        )
        if run:
            run.log("spend.coder", role=role, workdir=str(workdir), cost_usd=res.cost_usd,
                    ok=res.ok, subtype=res.subtype, session_id=res.session_id)
        return res


def make_coder(cfg: Config) -> ClaudeCodeAgent:
    return ClaudeCodeAgent(cfg.coder_allowed_tools, model=cfg.models.coder, bare=cfg.coder_bare)


def fresh_workspace(run: Run, src: Path, name: str) -> Path:
    """Copy the baseline (or a previous idea's code) into a new workspace."""
    dest = run.work / name
    if dest.exists():
        raise FileExistsError(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".venv", "__pycache__", "node_modules"))
    return dest
