from __future__ import annotations

from scietwo.stages.seeds import (
    Idea, Limitation, LimitationSet, Novelty, Sufficiency, run_seed_stage,
)

from .conftest import FakeLLM


def lim(t):
    return Limitation(title=t, description=f"{t} desc", evidence="e")


def idea(t):
    return Idea(title=t, hypothesis="h", method="m", addresses=["A"], risks="r")


def test_seed_stage_extends_limitations_and_sorts_by_novelty(run):
    llm = FakeLLM({
        "limitation_extractor": [
            LimitationSet(limitations=[lim("A")]),
            LimitationSet(limitations=[lim("a"), lim("B")]),  # "a" duplicates "A" and is dropped
        ],
        "limitation_verifier": [
            Sufficiency(sufficient=False, missing="nothing about cost"),
            Sufficiency(sufficient=True, missing=""),
        ],
        "idea_generator": [idea("one"), idea("two"), idea("three")],
        "novelty_checker": [
            Novelty(score=3, closest_prior_work="x", rationale="r"),
            Novelty(score=9, closest_prior_work="y", rationale="r"),
            Novelty(score=6, closest_prior_work="z", rationale="r"),
        ],
    })
    seeds = run_seed_stage(llm, run)

    assert [l["title"] for l in run.load("limitations")["limitations"]] == ["A", "B"]
    assert [s.idea.title for s in seeds] == ["two", "three", "one"]
    assert [s["idea"]["title"] for s in run.load("seed_ideas")] == ["two", "three", "one"]
    # The verifier's feedback reached the extractor, and later ideas saw earlier ones.
    refine_prompt = [p for r, p in llm.calls if r == "limitation_extractor"][1]
    assert "nothing about cost" in refine_prompt
    third_gen = [p for r, p in llm.calls if r == "idea_generator"][2]
    assert "- one:" in third_gen and "- two:" in third_gen


def test_limitations_kept_when_verifier_never_satisfied(run):
    llm = FakeLLM({
        "limitation_extractor": lambda p: LimitationSet(limitations=[lim(f"L{p.count('- ')}")]),
        "limitation_verifier": lambda p: Sufficiency(sufficient=False, missing="more"),
        "idea_generator": lambda p: idea("i"),
        "novelty_checker": lambda p: Novelty(score=5, closest_prior_work="x", rationale="r"),
    })
    run_seed_stage(llm, run)
    assert len(run.load("limitations")["limitations"]) >= 2
    assert run.events("stage.limitations.exhausted")
