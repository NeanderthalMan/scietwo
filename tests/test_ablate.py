"""Section 3.4: ablations of the selected method, the attribution critic, one refinement."""
from __future__ import annotations

from pathlib import Path

import pytest

from scietwo import cli
from scietwo.stages.ablate import (
    AblationCritique, AblationPlan, AblationPlans, code_diff, load_report, run_ablation,
)
from scietwo.stages.evaluate import EvaluationError, run_evaluation
from scietwo.stages.evolve import select
from scietwo.stages.seeds import Idea

from .conftest import FakeLLM
from .test_evaluate import FakeCoder, erun, say, value  # noqa: F401  (erun is a fixture)


def plans(*names):
    return AblationPlans(core_mechanism="the core", plans=[
        AblationPlan(name=n, component=f"{n} part", change=f"remove {n}", question="q") for n in names])


def judge(attributable, refinement=""):
    return AblationCritique(attributable=attributable, reasoning=f"attributable={attributable}", refinement=refinement)


@pytest.fixture
def won(erun):
    """A run whose first idea won: subset 0.5, full 10.5 against a baseline of 11.0."""
    run_evaluation(FakeLLM({"subset_critic": [say("good")], "full_critic": [say("good")]}), FakeCoder(value(0.5)), erun)
    select(erun)
    return erun


def test_attributable_gain_is_accepted_after_one_round(won):
    coder = FakeCoder(value(1.0), value(0.5))  # removing the core loses the gain; the other part does nothing
    llm = FakeLLM({"ablation_planner": [plans("no-core", "no-generic")], "ablation_critic": [judge(True)]})
    report = run_ablation(llm, coder, won)

    assert report.done and report.attributed and report.verdict.startswith("attributable")
    (r,) = report.rounds
    assert r.reference.results == {"rmse": 10.5}  # the method re-run before its ablations
    assert [(a.plan.name, a.measurement.results) for a in r.ablations] == [
        ("no-core", {"rmse": 11.0}), ("no-generic", {"rmse": 10.5})]
    assert all(Path(a.workspace).name.startswith("ablation-r1-") for a in r.ablations)
    assert coder.roles == ["ablation_coder", "ablation_coder"] and "remove no-core" in coder.calls[0][1]
    # The planner saw what was built; the critic saw every number.
    planner_prompt = llm.calls[0][1]
    assert "method/value.txt" in planner_prompt and "+0.5" in planner_prompt
    critic_prompt = llm.calls[1][1]
    assert "re-run now: 10.5" in critic_prompt and "ablation no-core [removes: no-core part]: 11" in critic_prompt
    assert "baseline: 11" in critic_prompt
    assert won.load("ablation")["done"] and run_ablation(llm, coder, won).attributed  # a re-run changes nothing


def test_unattributed_gain_is_refined_and_a_better_refinement_is_ablated_in_turn(won):
    coder = FakeCoder(value(0.5), value(0.3), value(1.0))  # ablation; refinement to 0.3; its ablation
    llm = FakeLLM({
        "ablation_planner": [plans("no-core"), plans("no-new-core")],
        "ablation_critic": [judge(False, "make the core do the work"), judge(True)],
        "idea_refiner": [Idea(title="Refined", hypothesis="h", method="m", addresses=[], risks="r")],
    })
    report = run_ablation(llm, coder, won)
    assert coder.roles == ["ablation_coder", "refine_coder", "ablation_coder"]
    assert "make the core do the work" in coder.calls[1][1]
    (ref,) = report.refinements
    assert ref.kept and ref.measurement.results == {"rmse": 10.3}
    assert [r.method.title for r in report.rounds] == ["First idea", "Refined"]
    assert report.final.title == "Refined" and report.attributed and "replaced the original" in report.verdict


def test_a_refinement_that_is_not_better_is_dropped(won):
    coder = FakeCoder(value(0.5), value(0.9))
    llm = FakeLLM({
        "ablation_planner": [plans("no-core")],
        "ablation_critic": [judge(False, "try harder")],
        "idea_refiner": [Idea(title="Refined", hypothesis="h", method="m", addresses=[], risks="r")],
    })
    report = run_ablation(llm, coder, won)
    assert report.refinements[0].kept is False and len(report.rounds) == 1
    assert report.final.title == "First idea" and report.attributed is False
    assert report.verdict.startswith("not attributable")


def test_a_stopped_ablation_resumes_without_redoing_finished_work(won):
    def boom(ws):
        raise RuntimeError("usage limit")

    llm = FakeLLM({"ablation_planner": [plans("a", "b")], "ablation_critic": [judge(True)]})
    with pytest.raises(RuntimeError, match="usage limit"):
        run_ablation(llm, FakeCoder(value(1.0), boom), won)
    rep = load_report(won)
    assert rep.rounds[0].ablations[0].measurement is not None and rep.rounds[0].ablations[1].measurement is None

    coder = FakeCoder(value(0.5))
    report = run_ablation(llm, coder, won)  # the planner script is empty: no second plan
    assert coder.roles == ["ablation_coder"] and report.done
    assert Path(report.rounds[0].ablations[1].workspace).name == "ablation-r1-b-2"


def test_needs_a_selected_winner(erun):
    with pytest.raises(EvaluationError, match="run `scietwo evolve`"):
        run_ablation(FakeLLM({}), FakeCoder(), erun)
    run_evaluation(FakeLLM({"subset_critic": [say("bad")]}), FakeCoder(value(2.0)), erun)
    select(erun)
    with pytest.raises(EvaluationError, match="nothing to ablate"):
        run_ablation(FakeLLM({}), FakeCoder(), erun)


def test_code_diff_lists_changed_files_and_skips_caches(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        (d / "__pycache__").mkdir(parents=True)
    (a / "s.py").write_text("x = 1\n")
    (b / "s.py").write_text("x = 2\n")
    (b / "new.py").write_text("y = 3\n")
    (b / "__pycache__" / "junk.py").write_text("z\n")
    d = code_diff(a, b)
    assert "-x = 1" in d and "+x = 2" in d and "+y = 3" in d and "junk" not in d
    assert code_diff(a, b, limit=10).endswith("(diff cut at 10 characters)\n")


def test_cli_ablate_prints_the_verdict(capsys, won, monkeypatch):
    import scietwo.coder
    import scietwo.llm
    monkeypatch.setattr(scietwo.coder, "make_coder", lambda cfg: FakeCoder(value(1.0)))
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM(
        {"ablation_planner": [plans("no-core")], "ablation_critic": [judge(True)]}))
    assert cli.main(["ablate", str(won.root)]) == 0
    out = capsys.readouterr().out
    assert "rmse: 10.5 as selected, 10.5 re-run" in out and "- no-core" in out and "11.0" in out
    assert "result: attributable" in out
    assert cli.main(["show", str(won.root)]) == 0
    assert "ablation:  attributable" in capsys.readouterr().out
