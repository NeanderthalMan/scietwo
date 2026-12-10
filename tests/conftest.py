from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Callable

import pytest

from scietwo.config import Config
from scietwo.problem import Metric, Problem
from scietwo.state import Run


class FakeLLM:
    """Answers each role from a script: a list of objects, or a function of the prompt."""

    def __init__(self, script: dict[str, list | Callable]):
        self.script = script
        self.calls: list[tuple[str, str]] = []

    def structured(self, role, system, prompt, schema):
        self.calls.append((role, prompt))
        s = self.script[role]
        obj = s(prompt) if callable(s) else s.pop(0)
        assert isinstance(obj, schema), f"{role}: scripted {type(obj).__name__}, wanted {schema.__name__}"
        return obj


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch):
    """No test may start `claude`. A backend built without a fake runner fails here
    instead of quietly making real, billed model calls."""
    real = subprocess.run

    def guarded(cmd, *a, **kw):
        if isinstance(cmd, (list, tuple)) and cmd and Path(str(cmd[0])).name == "claude":
            raise AssertionError(f"test tried to run the real claude: {list(cmd)[:3]}")
        return real(cmd, *a, **kw)

    monkeypatch.setattr(subprocess, "run", guarded)


@pytest.fixture
def problem(tmp_path: Path) -> Problem:
    base = tmp_path / "baseline"
    base.mkdir()
    (base / "train.py").write_text("print('hi')\n")
    return Problem(
        name="Test problem", statement="Make it better.", sota="A linear model.",
        baseline_dir=base, subset_cmd="python train.py --subset", full_cmd="python train.py",
        metrics=[Metric(name="rmse", goal="min", primary=True), Metric(name="r2", goal="max")],
    )


@pytest.fixture
def run(tmp_path: Path, problem: Problem) -> Run:
    cfg = Config(runs_dir=tmp_path / "runs")
    cfg.budgets.n_seed = 3
    cfg.budgets.limitation_rounds = 3
    return Run.create(cfg, problem)
