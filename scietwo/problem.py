"""The human's input: one research problem G with a runnable baseline."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class Metric(BaseModel):
    name: str
    goal: Literal["max", "min"]
    primary: bool = False


class Problem(BaseModel):
    """What the loop needs to know about the problem.

    The baseline is a directory (usually a git repo) whose commands write their
    numbers as JSON ({metric_name: value, ...}) to `results_file`, relative to the
    working directory. That contract is how every critic compares runs.
    """

    name: str
    statement: str  # the problem G, in the human's words
    sota: str  # what the current best method is and how it works
    baseline_dir: Path
    subset_cmd: str  # fast, representative slice of the benchmark
    full_cmd: str  # the whole benchmark
    results_file: str = "results.json"
    metrics: list[Metric]
    rules: list[str] = Field(default_factory=list)  # what a solution may not do
    context_files: list[str] = Field(default_factory=list)  # papers/notes, relative to baseline_dir
    # Ours: benchmark harness files, relative to baseline_dir. Before every measurement they
    # are put back byte-for-byte from the baseline, so a score never comes from an edited harness.
    protected_files: list[str] = Field(default_factory=list)

    @property
    def primary_metric(self) -> Metric:
        for m in self.metrics:
            if m.primary:
                return m
        return self.metrics[0]

    def value(self, results: dict | None) -> float | None:
        """The primary metric in a results file, or None if it is absent or not a number."""
        v = (results or {}).get(self.primary_metric.name)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    def better(self, new: dict | None, ref: dict | None) -> bool:
        """True only if `new` strictly beats `ref` on the primary metric."""
        a, b = self.value(new), self.value(ref)
        if a is None or b is None:
            return False
        return a > b if self.primary_metric.goal == "max" else a < b

    def brief(self) -> str:
        """The problem as one block of text for agent prompts."""
        metrics = ", ".join(f"{m.name} ({'higher' if m.goal == 'max' else 'lower'} is better)" for m in self.metrics)
        rules = "\n".join(f"- {r}" for r in self.rules) or "- (none stated)"
        if self.protected_files:
            rules += f"\n- Never edit the benchmark harness: {', '.join(self.protected_files)}."
        return (
            f"# Problem: {self.name}\n\n{self.statement}\n\n"
            f"## Current state of the art\n{self.sota}\n\n"
            f"## Metrics\n{metrics}. Primary: {self.primary_metric.name}.\n\n"
            f"## Rules a solution must follow\n{rules}\n"
        )

    @classmethod
    def load(cls, path: Path) -> "Problem":
        path = Path(path)
        data = yaml.safe_load(path.read_text())
        p = cls.model_validate(data)
        if not p.baseline_dir.is_absolute():
            p.baseline_dir = (path.parent / p.baseline_dir).resolve()
        return p
