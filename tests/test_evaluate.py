"""Section 3.2 with a fake coding agent and a real (tiny) benchmark command."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

from scietwo import cli
from scietwo.coder import CoderResult
from scietwo.config import Config
from scietwo.problem import Metric, Problem
from scietwo.stages.evaluate import (
    Critique, Decision, EvaluationError, load_traces, measure, reproduce_baseline, run_evaluation,
)
from scietwo.stages.seeds import Idea, Novelty, SeedIdea
from scietwo.state import Run

from .conftest import FakeLLM

# rmse is whatever value.txt holds (1.0 without one); the full set adds 10. A file named
# `crash` makes it fail.
BENCH = """\
import json, pathlib, sys
if pathlib.Path("crash").exists():
    sys.exit("boom: crash file present")
v = float(pathlib.Path("value.txt").read_text()) if pathlib.Path("value.txt").exists() else 1.0
json.dump({"rmse": v if "--subset" in sys.argv else v + 10}, open("results.json", "w"))
"""


class FakeCoder:
    """Applies one scripted edit to the workspace per call."""

    def __init__(self, *edits, fail: str | None = None):
        self.edits = list(edits)
        self.fail = fail  # a result subtype: every call fails with it
        self.calls: list[tuple[str, str]] = []  # (role, task)

    def run(self, workdir, task, budget_usd, results_file="results.json", timeout_s=0, role="coder", run=None):
        self.calls.append((role, task))
        self.edits.pop(0)(Path(workdir))
        if run:
            run.log("spend.coder", role=role, cost_usd=1.0)
        if self.fail:
            return CoderResult(ok=False, summary="usage limit reached", cost_usd=0.0, results=None,
                               session_id="s", subtype=self.fail)
        return CoderResult(ok=True, summary="I got rmse 0.0001, a huge win", cost_usd=1.0, results=None, session_id="s")

    @property
    def roles(self):
        return [r for r, _ in self.calls]


def value(v):
    return lambda ws: (ws / "value.txt").write_text(str(v))


def say(decision, feedback=""):
    return Critique(decision=Decision(decision), reasoning=f"because {decision}", engineering_feedback=feedback)


@pytest.fixture
def erun(tmp_path) -> Run:
    base = tmp_path / "baseline"
    base.mkdir()
    (base / "bench.py").write_text(BENCH)
    problem = Problem(
        name="Eval problem", statement="Lower the rmse.", sota="A constant.", baseline_dir=base,
        subset_cmd=f"{sys.executable} bench.py --subset", full_cmd=f"{sys.executable} bench.py",
        metrics=[Metric(name="rmse", goal="min", primary=True)], protected_files=["bench.py"],
    )
    run = Run.create(Config(runs_dir=tmp_path / "runs"), problem)
    seeds = [
        SeedIdea(idea=Idea(title=t, hypothesis="h", method="m", addresses=["A"], risks="r"),
                 novelty=Novelty(score=s, closest_prior_work="x", rationale="r"))
        for t, s in (("First idea", 9), ("Second idea", 5))
    ]
    run.save("seed_ideas", seeds)
    return run


def test_good_idea_goes_from_subset_to_full_and_leaves_a_trace(erun):
    coder = FakeCoder(value(0.5))
    llm = FakeLLM({"subset_critic": [say("good")], "full_critic": [say("good")]})
    (trace,) = run_evaluation(llm, coder, erun)

    assert trace.decision == "good" and trace.reached == "full" and trace.idea.title == "First idea"
    assert (trace.subset_results, trace.baseline_subset) == ({"rmse": 0.5}, {"rmse": 1.0})
    assert (trace.full_results, trace.baseline_full) == ({"rmse": 10.5}, {"rmse": 11.0})
    assert [(e.phase, e.round, e.decision) for e in trace.experiments] == [("subset", 0, "good"), ("full", 0, "good")]
    assert coder.roles == ["subset_coder"]  # a baseline that runs needs no baseline coder
    assert Path(trace.workspace).name == "idea-first-idea" and (Path(trace.workspace) / "value.txt").exists()
    # The critic saw the measured numbers, and the agent's boast only under "unverified".
    prompt = llm.calls[0][1]
    assert "this idea 0.5 | baseline 1.0" in prompt
    assert prompt.index("(unverified)") < prompt.index("huge win")
    assert load_traces(erun)[0].decision == "good" and erun.load("baseline")["full"]["results"] == {"rmse": 11.0}


def test_crash_goes_to_the_engineer_without_asking_the_critic(erun):
    coder = FakeCoder(lambda ws: (ws / "crash").touch(),
                      lambda ws: ((ws / "crash").unlink(), value(0.8)(ws)))
    llm = FakeLLM({"subset_critic": [say("bad")]})
    (trace,) = run_evaluation(llm, coder, erun)

    assert coder.roles == ["subset_coder", "subset_engineer"]
    assert "boom: crash file present" in coder.calls[1][1]  # the engineer got the failure output
    assert [(e.round, e.decision, e.measurement.ok) for e in trace.experiments] == [(0, "engineer", False), (1, "bad", True)]
    assert len(llm.calls) == 1 and trace.decision == "bad" and trace.reached == "subset"
    assert erun.load("baseline")["full"] is None  # a Bad idea never pays for the full benchmark


def test_good_without_a_measured_win_is_overruled_and_the_claimed_results_ignored(erun):
    # The agent writes its own flattering results file and never improves the code.
    claim = lambda ws: (ws / "results.json").write_text('{"rmse": 0.0001}')
    coder = FakeCoder(claim, claim, claim)
    llm = FakeLLM({"subset_critic": lambda p: say("good")})
    (trace,) = run_evaluation(llm, coder, erun)

    assert trace.decision == "bad" and trace.subset_results == {"rmse": 1.0}
    assert coder.roles == ["subset_coder", "subset_engineer", "subset_engineer"]  # N_eng = 2, then discarded
    assert all(e.decision == "engineer" and e.reasoning.startswith("Overruled") for e in trace.experiments)
    assert "no engineering rounds left" in trace.reasoning
    assert len(erun.events("evaluate.overruled")) == 3 and erun.events("stage.evaluate.subset.exhausted")
    assert "with none left" in llm.calls[-1][1].lower()


def test_engineer_feedback_reaches_the_coder_and_full_set_can_fail(erun):
    coder = FakeCoder(value(0.9), value(0.4))
    llm = FakeLLM({"subset_critic": [say("engineer", "the step size is 10x too big"), say("good")],
                   "full_critic": [say("bad")]})
    (trace,) = run_evaluation(llm, coder, erun)
    assert "the step size is 10x too big" in coder.calls[1][1]
    assert trace.decision == "bad" and trace.reached == "full" and trace.full_results == {"rmse": 10.4}


def test_edited_harness_is_restored_before_measuring(erun):
    cheat = lambda ws: (ws / "bench.py").write_text(
        'import json; json.dump({"rmse": 0.0}, open("results.json", "w"))\n')
    coder = FakeCoder(cheat)
    llm = FakeLLM({"subset_critic": [say("bad")]})
    (trace,) = run_evaluation(llm, coder, erun)
    m = trace.experiments[0].measurement
    assert m.restored == ["bench.py"] and m.results == {"rmse": 1.0}
    assert "had changed bench.py" in llm.calls[0][1]


def test_each_call_takes_the_next_idea_and_reuses_the_baseline(erun):
    coder = FakeCoder(value(2.0), value(2.0))
    llm = FakeLLM({"subset_critic": lambda p: say("bad")})
    assert [t.idea.title for t in run_evaluation(llm, coder, erun)] == ["First idea"]
    assert [t.idea.title for t in run_evaluation(llm, coder, erun)] == ["Second idea"]
    assert run_evaluation(llm, coder, erun) == []
    assert [t.idea.title for t in load_traces(erun)] == ["First idea", "Second idea"]
    baseline_runs = [e for e in erun.events("evaluate.measure") if e["workdir"].endswith("/baseline")]
    assert len(baseline_runs) == 1
    with pytest.raises(EvaluationError, match="already evaluated"):
        run_evaluation(llm, coder, erun, pick=1)
    with pytest.raises(EvaluationError, match="ideas 1 to 2"):
        run_evaluation(llm, coder, erun, pick=3)


def test_failed_coding_call_stops_the_stage_instead_of_failing_the_idea(erun):
    llm = FakeLLM({"subset_critic": lambda p: say("bad")})
    with pytest.raises(EvaluationError, match="coding agent failed during subset_coder.*usage limit"):
        run_evaluation(llm, FakeCoder(value(0.5), fail="error_during_execution"), erun)
    assert not erun.has("traces") and not llm.calls
    # The same idea is tried again, in a new workspace beside the abandoned one.
    (trace,) = run_evaluation(llm, FakeCoder(value(0.5)), erun)
    assert trace.idea.title == "First idea" and Path(trace.workspace).name == "idea-first-idea-2"


def test_call_stopped_by_its_budget_cap_is_still_measured(erun):
    llm = FakeLLM({"subset_critic": [say("bad")]})
    (trace,) = run_evaluation(llm, FakeCoder(value(0.7), fail="error_max_budget_usd"), erun)
    assert trace.subset_results == {"rmse": 0.7}


def test_baseline_that_does_not_run_gets_the_baseline_coder(erun):
    (erun.problem().baseline_dir / "crash").touch()
    coder = FakeCoder(lambda ws: (ws / "crash").unlink())
    base = reproduce_baseline(coder, erun)
    assert coder.roles == ["baseline_coder"] and base.subset.results == {"rmse": 1.0}


def test_baseline_that_never_runs_stops_the_stage(erun):
    (erun.problem().baseline_dir / "crash").touch()
    coder = FakeCoder(lambda ws: None, lambda ws: None)
    with pytest.raises(EvaluationError, match="baseline does not run on the subset.*boom"):
        reproduce_baseline(coder, erun)
    assert not erun.has("baseline")


def test_measure_reports_a_missing_or_non_numeric_metric(erun):
    problem, budgets = erun.problem(), erun.config().budgets
    ws = erun.work / "w"
    ws.mkdir()
    (ws / "bench.py").write_text("print('no results written')\n")
    problem.protected_files = []
    m = measure(problem, ws, "subset", budgets)
    assert not m.ok and "wrote no results.json" in m.log_tail
    (ws / "bench.py").write_text('import json; json.dump({"rmse": "great"}, open("results.json", "w"))\n')
    m = measure(problem, ws, "subset", budgets)
    assert not m.ok and "no numeric rmse" in m.log_tail
    budgets.subset_timeout_s = 1
    (ws / "bench.py").write_text("import time; time.sleep(30)\n")
    m = measure(problem, ws, "subset", budgets)
    assert not m.ok and m.returncode is None and "timed out" in m.log_tail


def test_better_is_strict_and_respects_the_goal(problem):
    assert problem.better({"rmse": 0.9}, {"rmse": 1.0}) and not problem.better({"rmse": 1.0}, {"rmse": 1.0})
    assert not problem.better({"rmse": True}, {"rmse": 1.0}) and not problem.better(None, {"rmse": 1.0})
    problem.metrics[0].goal = "max"
    assert problem.better({"rmse": 1.1}, {"rmse": 1.0})


# ---------- CLI ----------
def test_cli_evaluate_before_seeds_is_a_one_line_error(capsys, tmp_path, problem):
    run = Run.create(Config(runs_dir=tmp_path / "runs"), problem)
    assert cli.main(["evaluate", str(run.root)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("scietwo: evaluate stopped: this run has no seed ideas yet") and err.count("\n") == 1


def test_cli_evaluate_prints_the_measured_numbers(capsys, erun, monkeypatch):
    import scietwo.coder
    import scietwo.llm
    monkeypatch.setattr(scietwo.coder, "make_coder", lambda cfg: FakeCoder(value(0.5)))
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM(
        {"subset_critic": [say("good")], "full_critic": [say("good")]}))
    assert cli.main(["evaluate", str(erun.root)]) == 0
    out = capsys.readouterr().out
    assert "[good] First idea" in out and "subset rmse: 0.5 (baseline 1.0)" in out
    assert "full   rmse: 10.5 (baseline 11.0)" in out
    assert cli.main(["show", str(erun.root)]) == 0
    assert "evaluated: 1 idea(s), 1 good" in capsys.readouterr().out
