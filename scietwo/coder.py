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
        proc = (self.runner or subprocess.run)(
            self.command(task, budget_usd),
            cwd=workdir, capture_output=True, text=True, timeout=timeout_s,
        )
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            data = {"is_error": True, "result": proc.stdout[-2000:]}
        results_path = Path(workdir) / results_file
        results = json.loads(results_path.read_text()) if results_path.exists() else None
        res = CoderResult(
            ok=proc.returncode == 0 and not data.get("is_error", False),
            summary=data.get("result", ""),
            cost_usd=float(data.get("total_cost_usd", 0.0) or 0.0),
            results=results,
            session_id=data.get("session_id"),
            stderr=proc.stderr[-2000:],
        )
        if run:
            run.log("spend.coder", role=role, workdir=str(workdir), cost_usd=res.cost_usd,
                    ok=res.ok, session_id=res.session_id)
        return res


def fresh_workspace(run: Run, src: Path, name: str) -> Path:
    """Copy the baseline (or a previous idea's code) into a new workspace."""
    dest = run.work / name
    if dest.exists():
        raise FileExistsError(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".venv", "__pycache__", "node_modules"))
    return dest
