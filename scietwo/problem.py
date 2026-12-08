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

    @property
    def primary_metric(self) -> Metric:
        for m in self.metrics:
            if m.primary:
                return m
        return self.metrics[0]

    def brief(self) -> str:
        """The problem as one block of text for agent prompts."""
        metrics = ", ".join(f"{m.name} ({'higher' if m.goal == 'max' else 'lower'} is better)" for m in self.metrics)
        rules = "\n".join(f"- {r}" for r in self.rules) or "- (none stated)"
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
