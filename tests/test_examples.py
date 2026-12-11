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


LENR_SIM = EXAMPLES / "lenr-sim"


def test_lenr_problems_load():
    p = Problem.load(EXAMPLES / "lenr-mfmp.yaml")
    assert (p.baseline_dir / "NOTES.md").exists()
    s = Problem.load(EXAMPLES / "lenr-sim.yaml")
    assert (s.baseline_dir / "bench.py").exists() and (s.baseline_dir / "sim.py").exists()
    assert s.primary_metric.name == "decisive_score" and s.primary_metric.goal == "max"


def test_lenr_sim_baseline_scores(tmp_path):
    import json
    import shutil
    import subprocess

    for f in ("bench.py", "sim.py", "solver.py"):
        shutil.copy(LENR_SIM / f, tmp_path / f)
    subprocess.run([sys.executable, "bench.py", "--subset"], cwd=tmp_path, check=True,
                   capture_output=True, timeout=120)
    r = json.loads((tmp_path / "results.json").read_text())
    assert r["failures"] == 0
    assert r["false_positive_rate"] >= 0.3  # the status quo claims on null data
    assert r["decisive_score"] < 0


def test_lenr_sim_scores_a_crashing_experimenter_as_failures(tmp_path):
    import json
    import shutil
    import subprocess

    for f in ("bench.py", "sim.py"):
        shutil.copy(LENR_SIM / f, tmp_path / f)
    (tmp_path / "solver.py").write_text(
        "class Experimenter:\n"
        "    def __init__(self, info): pass\n"
        "    def setup(self): return {}\n"
        "    def next_epoch(self, d): raise RuntimeError\n"
        "    def conclude(self): return {}\n")
    subprocess.run([sys.executable, "bench.py", "--subset"], cwd=tmp_path, check=True,
                   capture_output=True, timeout=120)
    r = json.loads((tmp_path / "results.json").read_text())
    assert r["failures"] == 12 and r["false_positive_rate"] == 1.0 and r["power"] == 0.0


def test_lenr_sim_truth_is_deterministic_and_hidden():
    sys.path.insert(0, str(LENR_SIM))
    try:
        sim = importlib.import_module("sim")
        a, b = sim.Scenario(1, True), sim.Scenario(1, True)
        assert vars(a) == vars(b) and a.effect_w > 0 and sim.Scenario(2, False).effect_w == 0
        assert not set(sim.info()) & set(vars(a))
    finally:
        sys.path.remove(str(LENR_SIM))
        sys.modules.pop("sim", None)
