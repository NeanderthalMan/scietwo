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


ARCH_SIMS = {  # problem file -> (dir, primary metric, the class solver.py exports)
    "submerged-features-sim.yaml": ("submerged-features-sim", "verdict_score", "Investigator"),
    "trawl-survey-sim.yaml": ("trawl-survey-sim", "survey_score", "Surveyor"),
}


@pytest.mark.parametrize("yaml_name", sorted(ARCH_SIMS))
def test_archaeology_sims_load(yaml_name):
    d, metric, _ = ARCH_SIMS[yaml_name]
    p = Problem.load(EXAMPLES / yaml_name)
    assert (p.baseline_dir / "bench.py").exists() and (p.baseline_dir / "sim.py").exists()
    assert p.primary_metric.name == metric and p.primary_metric.goal == "max"
    assert set(p.protected_files) == {"bench.py", "sim.py"}


def _bench(tmp_path, d, solver_src=None):
    import json
    import shutil
    import subprocess

    for f in ("bench.py", "sim.py", "solver.py"):
        shutil.copy(EXAMPLES / d / f, tmp_path / f)
    if solver_src is not None:
        (tmp_path / "solver.py").write_text(solver_src)
    subprocess.run([sys.executable, "bench.py", "--subset"], cwd=tmp_path, check=True,
                   capture_output=True, timeout=120)
    return json.loads((tmp_path / "results.json").read_text())


def test_submerged_features_sim_baseline_refutes_every_ancient_site(tmp_path):
    r = _bench(tmp_path, "submerged-features-sim")
    assert r["failures"] == 0
    assert r["false_refute_rate"] == 1.0  # the crust date measures the wrong event
    assert r["verdict_score"] < 0


def test_trawl_survey_sim_baseline_is_wrong_often(tmp_path):
    r = _bench(tmp_path, "trawl-survey-sim")
    assert r["failures"] == 0 and r["mean_cost_usd"] == 0
    assert r["wrong_rate"] >= 0.3 and r["survey_score"] < 0


@pytest.mark.parametrize("yaml_name", sorted(ARCH_SIMS))
def test_archaeology_sims_score_a_crashing_solver_as_failures(tmp_path, yaml_name):
    d, metric, cls = ARCH_SIMS[yaml_name]
    src = (f"class {cls}:\n"
           "    def __init__(self, info): pass\n"
           "    def next_test(self, d): raise RuntimeError\n"
           "    def next_action(self, d): raise RuntimeError\n"
           "    def conclude(self): return {}\n")
    r = _bench(tmp_path, d, src)
    n = 16 if d == "submerged-features-sim" else 12
    assert r["failures"] == n and r["wrong_rate"] == 1.0 and r[metric] <= -4.0


def test_submerged_features_sim_undetermined_everywhere_scores_zero(tmp_path):
    src = ("class Investigator:\n"
           "    def __init__(self, info): pass\n"
           "    def next_test(self, d): return None\n"
           "    def conclude(self): return {'verdict': 'undetermined', 'reason': ''}\n")
    assert _bench(tmp_path, "submerged-features-sim", src)["verdict_score"] == 0.0


@pytest.mark.parametrize("d", ["submerged-features-sim", "trawl-survey-sim"])
def test_archaeology_sim_truth_is_deterministic_and_hidden(d):
    sys.path.insert(0, str(EXAMPLES / d))
    try:
        sim = importlib.import_module("sim")
        if d == "submerged-features-sim":
            a, b = sim.Scenario(1, "ancient"), sim.Scenario(1, "ancient")
            info = sim.Site(a).info()
            hidden = {"origin", "age", "bias", "buried_transgression", "wear", "blocks", "mobile",
                      "u_storm", "u_1755", "u_breaker", "noise_seed", "seed"}
        else:
            a, b = sim.Scenario(1, "even"), sim.Scenario(1, "even")
            info = sim.Shelf(a).info()
            hidden = {"kind", "band_ratio", "density", "thickness", "bones", "p_report", "fp_rate",
                      "retention", "effort", "noise_seed", "seed"}
        assert vars(a) == vars(b)
        assert hidden <= set(vars(a)) and not hidden & set(info)
    finally:
        sys.path.remove(str(EXAMPLES / d))
        sys.modules.pop("sim", None)


def test_trawl_sim_truth_classes_are_separated():
    sys.path.insert(0, str(EXAMPLES / "trawl-survey-sim"))
    try:
        sim = importlib.import_module("sim")
        for i in range(20):
            assert sim.Scenario(i, "even").true_ratio() > 0.7 * 0.999
            assert sim.Scenario(i, "sparse").true_ratio() < 0.35 * 1.001
    finally:
        sys.path.remove(str(EXAMPLES / "trawl-survey-sim"))
        sys.modules.pop("sim", None)
