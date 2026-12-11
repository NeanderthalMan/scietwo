"""Section 3.3: rounds of one seed and one evolved idea, then the selector."""
from __future__ import annotations

import pytest

from scietwo import cli
from scietwo.stages.evaluate import EvaluationError, load_traces, run_evaluation
from scietwo.stages.evolve import EvolvedIdea, load_evolution, run_evolution, select
from scietwo.stages.seeds import Idea

from .conftest import FakeLLM
from .test_evaluate import FakeCoder, erun, say, value  # noqa: F401  (erun is a fixture)


def evolved(title, parents=("First idea",)):
    return EvolvedIdea(idea=Idea(title=title, hypothesis="h2", method="m2", addresses=["A"], risks="r"),
                       parents=list(parents), rationale="the traces say so")


def critics(subset, full=()):
    return {"subset_critic": [say(d) for d in subset], "full_critic": [say(d) for d in full]}


def set_budgets(run, **kw):
    cfg = run.config()
    for k, v in kw.items():
        setattr(cfg.budgets, k, v)
    import yaml
    (run.root / "config.yaml").write_text(yaml.safe_dump(cfg.model_dump(mode="json")))


def test_rounds_alternate_seed_and_evolved_and_the_selector_takes_the_best(erun):
    set_budgets(erun, evolve_rounds=2, success_target=4)
    # round 1: seed good (0.6), evolved bad; round 2: seed bad, evolved good (0.3)
    coder = FakeCoder(value(0.6), value(1.5), value(1.2), value(0.3))
    llm = FakeLLM({**critics(["good", "bad", "bad", "good"], ["good", "good"]),
                   "idea_evolver": [evolved("Evo one"), evolved("Evo two", ["First idea", "Evo one"])]})
    sel = run_evolution(llm, coder, erun)

    traces = load_traces(erun)
    assert [(t.idea.title, t.origin, t.decision) for t in traces] == [
        ("First idea", "seed", "good"), ("Evo one", "evolved", "bad"),
        ("Second idea", "seed", "bad"), ("Evo two", "evolved", "good"),
    ]
    assert traces[3].parents == ["First idea", "Evo one"]
    assert sel.best.title == "Evo two" and sel.best.value == 10.3 and sel.baseline == 11.0
    assert [r.title for r in sel.ranking] == ["Evo two", "First idea"]
    assert sel.stopped == "used all 2 rounds" and erun.load("selection")["best"]["title"] == "Evo two"
    assert [(r.seeds, r.evolved, r.done) for r in load_evolution(erun).rounds] == [
        (["First idea"], ["Evo one"], True), (["Second idea"], ["Evo two"], True)]

    first, second = [p for r, p in llm.calls if r == "idea_evolver"]
    # The evolver sees measured numbers, the idea still waiting, and later the failure too.
    assert "### First idea (seed) -> GOOD" in first and "Full rmse: 10.6 (baseline 11.0)" in first
    assert "- Second idea" in first.split("still waiting")[1]
    assert "### Evo one (evolved) -> BAD" in second and "Did not reach the full benchmark" in second
    assert "- (none)" in second.split("still waiting")[1]


def test_stops_as_soon_as_the_success_target_is_met(erun):
    set_budgets(erun, success_target=1)
    llm = FakeLLM({**critics(["good"], ["good"]), "idea_evolver": []})
    sel = run_evolution(llm, FakeCoder(value(0.5)), erun)
    assert sel.stopped == "reached 1 good ideas" and sel.best.title == "First idea"
    assert not [r for r, _ in llm.calls if r == "idea_evolver"]
    # Running again does nothing more.
    assert run_evolution(llm, FakeCoder(), erun).best.title == "First idea"


def test_a_stopped_run_continues_with_the_same_evolved_idea(erun):
    set_budgets(erun, evolve_rounds=1)
    llm = FakeLLM({**critics(["bad", "good"], ["good"]), "idea_evolver": [evolved("Evo one")]})
    with pytest.raises(EvaluationError, match="coding agent failed"):
        run_evolution(llm, _fail_second(value(2.0)), erun)
    assert load_evolution(erun).rounds[0].pending.idea.title == "Evo one"

    sel = run_evolution(llm, FakeCoder(value(0.4)), erun)  # the evolver script is empty: no second proposal
    assert sel.best.title == "Evo one" and load_evolution(erun).rounds[0].pending is None
    assert [t.idea.title for t in load_traces(erun)] == ["First idea", "Evo one"]


def _fail_second(first_edit):
    """A coder whose first call works and whose second fails outright."""
    coder = FakeCoder(first_edit, lambda ws: None)
    real = coder.run

    def run(*a, **kw):
        if len(coder.calls) == 1:
            coder.fail = "error_during_execution"
        return real(*a, **kw)

    coder.run = run
    return coder


def test_round_limit_pauses_and_earlier_evaluations_count(erun):
    llm = FakeLLM({**critics(["bad", "bad", "bad"]), "idea_evolver": [evolved("Evo one"), evolved("Evo two")]})
    run_evaluation(llm, FakeCoder(value(2.0)), erun)  # `scietwo evaluate` took the first seed already
    sel = run_evolution(llm, FakeCoder(value(2.0), value(2.0)), erun, max_rounds=1)
    assert sel.stopped.startswith("paused after 1 round") and sel.best is None and sel.evaluated == 3
    rounds = load_evolution(erun).rounds
    assert len(rounds) == 1 and rounds[0].seeds == ["Second idea"]
    # Round 2 has no seed left, so it tests an evolved idea only.
    sel = run_evolution(FakeLLM({**critics(["bad"]), "idea_evolver": [evolved("Evo two")]}),
                        FakeCoder(value(2.0)), erun, max_rounds=1)
    assert load_evolution(erun).rounds[1].seeds == [] and load_evolution(erun).rounds[1].evolved == ["Evo two"]


def test_evolved_title_that_collides_is_renamed(erun):
    set_budgets(erun, evolve_rounds=1)
    llm = FakeLLM({**critics(["bad", "bad"]), "idea_evolver": [evolved("Second idea")]})
    run_evolution(llm, FakeCoder(value(2.0), value(2.0)), erun)
    assert [t.idea.title for t in load_traces(erun)] == ["First idea", "Second idea (evolved 2)"]


def test_select_with_no_good_idea_has_no_best(erun):
    assert select(erun).best is None and select(erun).ranking == []


def test_cli_evolve_prints_the_ranking(capsys, erun, monkeypatch):
    import scietwo.coder
    import scietwo.llm
    set_budgets(erun, evolve_rounds=1)
    monkeypatch.setattr(scietwo.coder, "make_coder", lambda cfg: FakeCoder(value(0.6), value(0.3)))
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM(
        {**critics(["good", "good"], ["good", "good"]), "idea_evolver": [evolved("Evo one")]}))
    assert cli.main(["evolve", str(erun.root)]) == 0
    out = capsys.readouterr().out
    assert "2 idea(s) evaluated, 2 good. Stopped: used all 1 rounds." in out
    assert " 1. rmse 10.3 [evolved] Evo one" in out and "best: Evo one" in out and "(baseline 11.0)" in out
    assert cli.main(["show", str(erun.root)]) == 0
    assert "best:      Evo one (10.3)" in capsys.readouterr().out


def test_cli_evolve_before_seeds_is_a_one_line_error(capsys, tmp_path, problem):
    from scietwo.config import Config
    from scietwo.state import Run
    run = Run.create(Config(runs_dir=tmp_path / "runs"), problem)
    assert cli.main(["evolve", str(run.root)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("scietwo: evolve stopped: this run has no seed ideas yet") and err.count("\n") == 1
