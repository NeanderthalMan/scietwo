"""The example problems load, and the TSP harness scores honestly."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

from scietwo.problem import Problem

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture
def bench(monkeypatch):
    monkeypatch.syspath_prepend(str(EXAMPLES / "tsp-heuristic"))
    for mod in ("bench", "solver"):
        sys.modules.pop(mod, None)
    yield importlib.import_module("bench")
    for mod in ("bench", "solver"):
        sys.modules.pop(mod, None)


def test_tsp_problem_loads():
    p = Problem.load(EXAMPLES / "tsp-heuristic.yaml")
    assert (p.baseline_dir / "bench.py").exists() and (p.baseline_dir / "solver.py").exists()
    assert p.primary_metric.name == "mean_ratio" and p.primary_metric.goal == "min"


def test_baseline_tour_is_valid_and_scored(bench):
    pts = bench.uniform(60, seed=1)
    ratio, _, ok = bench.score(pts)
    assert ok and 0.5 < ratio < 1.5


def test_harness_penalises_invalid_tours_and_exceptions(bench, monkeypatch):
    pts = bench.clustered(30, seed=2)
    monkeypatch.setattr(bench.solver, "solve", lambda p, t: list(range(len(p) - 1)) + [0])
    assert bench.score(pts)[::2] == (bench.PENALTY_RATIO, False)

    def boom(p, t):
        raise RuntimeError

    monkeypatch.setattr(bench.solver, "solve", boom)
    assert bench.score(pts)[::2] == (bench.PENALTY_RATIO, False)


def test_instances_are_deterministic(bench):
    a, b = bench.instances(subset=True), bench.instances(subset=True)
    assert a == b and len(a) == 20
    assert len(bench.instances(subset=False)) == 100
