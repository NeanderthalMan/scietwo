"""Section 3.1: find the limitations of the current best method, then seed ideas.

    Limitation Extractor <-> Limitation Verifier   (until sufficient, max 16 rounds)
    Idea Generator -> Novelty Checker              (until N_seed ideas)
    sort ideas by novelty, highest first
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..config import Budgets
from ..llm import LLM
from ..problem import Problem
from ..stage import Judgement, Verdict, stage
from ..state import Run


# ---------- schemas ----------
class Limitation(BaseModel):
    title: str
    description: str
    evidence: str = Field(description="Why we believe this is a real weakness: a result, an assumption, a failure case")


class LimitationSet(BaseModel):
    limitations: list[Limitation]


class Sufficiency(BaseModel):
    sufficient: bool = Field(description="True if these limitations are enough to guide a novel improvement")
    missing: str = Field(description="If not sufficient: which kinds of weakness are still missing, concretely")


class Idea(BaseModel):
    title: str
    hypothesis: str = Field(description="One falsifiable sentence: doing X will improve metric Y because Z")
    method: str = Field(description="What to change in the baseline, concretely enough to implement")
    addresses: list[str] = Field(description="Titles of the limitations this idea targets")
    risks: str


class Novelty(BaseModel):
    score: float = Field(description="1 = a known technique applied as-is, 10 = no close prior work")
    closest_prior_work: str
    rationale: str


class SeedIdea(BaseModel):
    idea: Idea
    novelty: Novelty


# ---------- prompts ----------
EXTRACTOR = (
    "You are the Limitation Extractor in an autonomous research loop. Given a research problem "
    "and its current state-of-the-art method, list the concrete, actionable limitations of that "
    "method: assumptions that break, failure cases, costs, gaps between what it claims and what "
    "its evaluation shows. Only list weaknesses a new method could plausibly fix and a benchmark "
    "could measure."
)
VERIFIER = (
    "You are the Limitation Verifier. Decide whether a set of limitations is sufficient to guide "
    "a novel improvement to the state of the art: specific, grounded, non-overlapping, and covering "
    "the method's main weak points. If not, say exactly what kind of limitation is missing."
)
GENERATOR = (
    "You are the Idea Generator. Propose one research idea that fixes one or more of the listed "
    "limitations of the current state-of-the-art method. It must be implementable as a change to "
    "the baseline codebase and testable on its benchmark. It must be clearly distinct from every "
    "idea already proposed, and prefer more original mechanisms over tuning or known tricks."
)
NOVELTY = (
    "You are the Novelty Checker. Score how novel an idea is relative to the state of the art "
    "and to published work you know of. Tuning, scaling, or adding a standard trick (EMA, label "
    "smoothing, a bigger model) scores low. Name the closest prior work."
)


def _limits_text(ls: LimitationSet) -> str:
    return "\n".join(f"- {l.title}: {l.description} (evidence: {l.evidence})" for l in ls.limitations)


# ---------- stage ----------
def find_limitations(llm: LLM, problem: Problem, budgets: Budgets, run: Run | None = None) -> LimitationSet:
    brief = problem.brief()
    first = llm.structured("limitation_extractor", EXTRACTOR, brief, LimitationSet)

    def critic(ls: LimitationSet) -> Judgement:
        v = llm.structured(
            "limitation_verifier", VERIFIER,
            f"{brief}\n## Limitations found so far\n{_limits_text(ls)}", Sufficiency,
        )
        return Judgement(Verdict.ACCEPT if v.sufficient else Verdict.REFINE, v.missing)

    def refine(ls: LimitationSet, missing: str) -> LimitationSet:
        more = llm.structured(
            "limitation_extractor", EXTRACTOR,
            f"{brief}\n## Limitations found so far\n{_limits_text(ls)}\n\n"
            f"## The verifier says this is missing\n{missing}\n\nList only the NEW limitations.",
            LimitationSet,
        )
        seen = {l.title.lower() for l in ls.limitations}
        return LimitationSet(limitations=ls.limitations + [l for l in more.limitations if l.title.lower() not in seen])

    result = stage("limitations", first, critic, refine, budgets.limitation_rounds, run, keep_last_on_exhaust=True)
    assert result.value is not None
    return result.value


def _by_novelty(seeds: list[SeedIdea]) -> list[SeedIdea]:
    return sorted(seeds, key=lambda s: s.novelty.score, reverse=True)


def seed_ideas(llm: LLM, problem: Problem, limits: LimitationSet, budgets: Budgets, run: Run | None = None,
               done: list[SeedIdea] | None = None) -> list[SeedIdea]:
    """Generate ideas until there are N_seed, starting from any `done` in an earlier attempt.

    The artifact is rewritten after every idea, so a failure part-way (a usage limit, a
    timeout) costs at most the idea in flight.
    """
    brief = problem.brief()
    seeds: list[SeedIdea] = list(done or [])
    while len(seeds) < budgets.n_seed:
        taken = "\n".join(f"- {s.idea.title}: {s.idea.hypothesis}" for s in seeds) or "- (none yet)"
        idea = llm.structured(
            "idea_generator", GENERATOR,
            f"{brief}\n## Limitations\n{_limits_text(limits)}\n\n## Ideas already proposed\n{taken}",
            Idea,
        )
        nov = llm.structured(
            "novelty_checker", NOVELTY,
            f"{brief}\n## Idea\n{idea.model_dump_json(indent=2)}", Novelty,
        )
        seeds.append(SeedIdea(idea=idea, novelty=nov))
        if run:
            run.log("seeds.idea", title=idea.title, novelty=nov.score)
            run.save("seed_ideas", _by_novelty(seeds))
    return _by_novelty(seeds)


def run_seed_stage(llm: LLM, run: Run, fresh: bool = False) -> list[SeedIdea]:
    """Limitations, then seed ideas. Picks up where an interrupted attempt stopped:
    saved limitations are reused and only the missing ideas are generated. `fresh`
    discards both and starts again."""
    problem, budgets = run.problem(), run.config().budgets
    if run.has("limitations") and not fresh:
        limits = LimitationSet.model_validate(run.load("limitations"))
        done = [SeedIdea.model_validate(s) for s in run.load("seed_ideas")] if run.has("seed_ideas") else []
        run.log("seeds.resumed", limitations=len(limits.limitations), ideas=len(done))
    else:
        # Drop old ideas first: they answer limitations that are about to be replaced.
        (run.artifacts / "seed_ideas.json").unlink(missing_ok=True)
        limits = find_limitations(llm, problem, budgets, run)
        run.save("limitations", limits)
        done = []
    seeds = seed_ideas(llm, problem, limits, budgets, run, done=done)
    run.save("seed_ideas", seeds)
    return seeds
