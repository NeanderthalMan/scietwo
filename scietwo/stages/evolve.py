"""Section 3.3: evolve new ideas from what has been tried, then pick the best.

    each round:  one untested seed idea        -> Section 3.2
                 one evolved idea              -> Section 3.2
    up to K rounds, stopping as soon as there are S Good ideas
    Selector: the Good idea with the best full-benchmark result

The Idea Evolver reads every trace so far, failures included: a failed trace says what
not to repeat and often why. Ours, not the paper's:

- Within a round the seed goes first, so the evolver always has that round's result.
- The selector is a ranking on the measured primary metric, not an agent's judgement.
- The loop's position is saved after every step, including an evolved idea that has
  been proposed but not yet tested, so a stopped run continues with the same idea.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ..llm import LLM
from ..problem import Problem
from ..state import Run
from .evaluate import Coder, Trace, evaluate_and_save, load_traces, run_evaluation
from .seeds import Idea, LimitationSet, SeedIdea, _limits_text


# ---------- schemas ----------
class EvolvedIdea(BaseModel):
    idea: Idea
    parents: list[str] = Field(description="Titles of the tried ideas this one builds on or reacts to")
    rationale: str = Field(description="What the traces showed and why this idea should do better")


class Round(BaseModel):
    n: int
    seeds: list[str] = Field(default_factory=list)  # titles evaluated as this round's seed ideas
    seeds_done: bool = False
    evolved: list[str] = Field(default_factory=list)  # titles of this round's evolved ideas
    pending: EvolvedIdea | None = None  # proposed, not yet through Section 3.2
    done: bool = False


class Evolution(BaseModel):
    rounds: list[Round] = Field(default_factory=list)


class Ranked(BaseModel):
    title: str
    origin: str
    workspace: str
    value: float  # primary metric on the full benchmark
    full_results: dict[str, Any]


class Selection(BaseModel):
    metric: str
    goal: str
    baseline: float | None  # the baseline's primary metric on the full benchmark
    best: Ranked | None  # None = no idea beat the baseline on the full benchmark
    ranking: list[Ranked]  # every Good idea, best first
    evaluated: int
    stopped: str  # why the loop is not running: target reached, rounds used up, or paused


# ---------- prompts ----------
EVOLVER = (
    "You are the Idea Evolver in an autonomous research loop. Several ideas for improving a "
    "state-of-the-art method have been implemented and measured. You are given every one of "
    "those attempts, the failures as well as the successes, with the numbers the pipeline "
    "measured and each critic's reasoning.\n\n"
    "Propose one new idea that should beat the best result so far. Learn from the attempts: "
    "build on a mechanism that worked, combine mechanisms that helped for different reasons, "
    "or fix the cause of a failure when the trace shows what it was. Do not repeat an idea "
    "that had a fair test and failed, and do not propose one of the ideas still waiting to be "
    "tested. The idea must be a concrete change to the baseline code, testable on its "
    "benchmark, and within the problem's rules. Prefer a real mechanism over tuning."
)


def trace_text(problem: Problem, t: Trace) -> str:
    """One trace as the evolver reads it: what was tried, what was measured, the verdict."""
    metric = problem.primary_metric.name
    lines = [
        f"### {t.idea.title} ({t.origin}) -> {t.decision.upper()}",
        f"Hypothesis: {t.idea.hypothesis}",
        f"Method: {t.idea.method}",
        f"Subset {metric}: {problem.value(t.subset_results)} (baseline {problem.value(t.baseline_subset)})",
    ]
    if t.reached == "full":
        lines.append(f"Full {metric}: {problem.value(t.full_results)} (baseline {problem.value(t.baseline_full)})")
        lines.append(f"Full results: {t.full_results}")
    else:
        lines.append("Did not reach the full benchmark.")
    steps = ", ".join(f"{e.phase} round {e.round}: {e.decision.value}" for e in t.experiments)
    lines.append(f"Verdicts: {steps}")
    lines.append(f"Critic's reasoning: {t.reasoning[:3000]}")
    return "\n".join(lines)


# ---------- evolver ----------
def evolve_idea(llm: LLM, run: Run, traces: list[Trace]) -> EvolvedIdea:
    problem = run.problem()
    limits = (
        f"## Limitations of the baseline\n{_limits_text(LimitationSet.model_validate(run.load('limitations')))}\n\n"
        if run.has("limitations") else ""
    )
    tried = {t.idea.title for t in traces}
    seeds = [SeedIdea.model_validate(s) for s in run.load("seed_ideas")] if run.has("seed_ideas") else []
    waiting = "\n".join(f"- {s.idea.title}" for s in seeds if s.idea.title not in tried) or "- (none)"
    attempts = "\n\n".join(trace_text(problem, t) for t in traces) or "(nothing has been tried yet)"
    ev = llm.structured(
        "idea_evolver", EVOLVER,
        f"{problem.brief()}\n{limits}## Attempts so far\n{attempts}\n\n"
        f"## Ideas still waiting to be tested (do not propose these)\n{waiting}",
        EvolvedIdea,
    )
    taken = tried | {s.idea.title for s in seeds}
    if ev.idea.title in taken:  # titles identify ideas in the run's artifacts
        n = 2
        while f"{ev.idea.title} (evolved {n})" in taken:
            n += 1
        ev.idea.title = f"{ev.idea.title} (evolved {n})"
    run.log("evolve.idea", title=ev.idea.title, parents=ev.parents)
    return ev


# ---------- selector ----------
def select(run: Run, stopped: str = "") -> Selection:
    """Rank the Good ideas by the primary metric measured on the full benchmark."""
    problem = run.problem()
    traces = load_traces(run)
    m = problem.primary_metric
    ranked = [
        Ranked(title=t.idea.title, origin=t.origin, workspace=t.workspace,
               value=problem.value(t.full_results), full_results=t.full_results)
        for t in traces if t.decision == "good" and problem.value(t.full_results) is not None
    ]
    ranked.sort(key=lambda r: r.value, reverse=m.goal == "max")  # stable: ties keep the earlier idea first
    baseline = run.load("baseline").get("full") if run.has("baseline") else None
    sel = Selection(
        metric=m.name, goal=m.goal, baseline=problem.value(baseline["results"]) if baseline else None,
        best=ranked[0] if ranked else None, ranking=ranked, evaluated=len(traces), stopped=stopped,
    )
    run.save("selection", sel)
    return sel


# ---------- stage ----------
def load_evolution(run: Run) -> Evolution:
    return Evolution.model_validate(run.load("evolution")) if run.has("evolution") else Evolution()


def _goods(run: Run) -> int:
    return sum(t.decision == "good" for t in load_traces(run))


def run_evolution(llm: LLM, coder: Coder, run: Run, max_rounds: int | None = None) -> Selection:
    """Run rounds until there are S Good ideas or K rounds are used, then select.

    `max_rounds` limits how many rounds this call works on (a round left unfinished by an
    earlier call counts as one). Ideas tested earlier with `scietwo evaluate` count towards S
    and are read by the evolver, but not towards K."""
    b = run.config().budgets
    evo = load_evolution(run)
    worked = 0
    current: Round | None = None
    while True:
        if _goods(run) >= b.success_target:
            stopped = f"reached {b.success_target} good ideas"
            break
        if current is None or current.done:
            unfinished = evo.rounds and not evo.rounds[-1].done
            if not unfinished and len(evo.rounds) >= b.evolve_rounds:
                stopped = f"used all {b.evolve_rounds} rounds"
                break
            if max_rounds is not None and worked >= max_rounds:
                stopped = f"paused after {worked} round(s) in this call; run again to continue"
                break
            if not unfinished:
                evo.rounds.append(Round(n=len(evo.rounds) + 1))
            current = evo.rounds[-1]
            worked += 1
            run.log("evolve.round.start", round=current.n)

        if not current.seeds_done:
            new = run_evaluation(llm, coder, run, count=b.seeds_per_round)
            current.seeds += [t.idea.title for t in new]
            current.seeds_done = True  # also when no seed was left to test
        elif len(current.evolved) < b.evolved_per_round:
            if current.pending is None:
                current.pending = evolve_idea(llm, run, load_traces(run))
                run.save("evolution", evo)  # so a stop during the test keeps the proposal
            ev = current.pending
            evaluate_and_save(llm, coder, run, ev.idea, origin="evolved", parents=ev.parents)
            current.evolved.append(ev.idea.title)
            current.pending = None
        else:
            current.done = True
            run.log("evolve.round.done", round=current.n, seeds=current.seeds, evolved=current.evolved)
        run.save("evolution", evo)

    run.log("evolve.stopped", reason=stopped, rounds=len(evo.rounds), good=_goods(run))
    return select(run, stopped)
