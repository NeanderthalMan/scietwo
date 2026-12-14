"""Section 3.6: meta-review the finished paper, and refine the idea from it at most once.

    Meta-Reviewer -> Accept | Refine (a critical algorithmic or empirical weakness)
    Refine: revise the method from the meta-critique, implement it, measure it on the full set
        strictly better than the method it revises?  yes: re-run 3.4 ablation and 3.5 write-up
                                                     no:  stop, keeping the previous paper
    at most `meta_refine` refinements; the meta-reviewer reads every new paper

Ours, not the paper's:

- The paper's Full-Set Engineering Agent both revises the hypothesis and changes the code.
  We split that, as the ablation stage does: an Idea Refiner writes the revised idea, which
  later stages need as text, and the coding agent implements it.
- The paper's Result Comparison Agent is a comparison of measured numbers here. The
  revision must beat both the method's own number and a re-run of the method made in the
  same round, so a lucky run does not pass for progress.
- The first paper stays where Section 3.5 wrote it. A revision gets its own artifacts and
  directories (ablation-meta1, paper-meta1, ...), and the chosen paper is copied to
  <run>/final/ with the meta-reviews.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from ..llm import LLM
from ..problem import Problem
from ..stage import Judgement, Verdict, stage
from ..state import Run
from .ablate import Method, load_report, run_ablation
from .evaluate import Coder, EvaluationError, Measurement, _code, _coder_rules, _idea_text, _workspace, measure
from .seeds import Idea
from .write import PaperReport, _review_md, load_paper, paper_tables, render, run_write


# ---------- schemas ----------
class MetaReview(BaseModel):
    decision: Literal["accept", "refine"] = Field(
        description="accept: meets the bar of a top-tier venue as it stands. refine: a critical algorithmic "
                    "or empirical weakness that a change to the method could fix."
    )
    critique: str = Field(description="The meta-review: the paper's standing and its decisive weaknesses, "
                                      "drawing on the reviews and citing the measured numbers")
    direction: str = Field(description="If refine: concretely what to change in the method, and why that "
                                       "should fix the weakness. Otherwise empty.")


class MetaRevision(BaseModel):
    source: str  # title of the method it revises
    idea: Idea
    workspace: str | None = None
    coder_summary: str = ""
    reference: Measurement | None = None  # the method it revises, re-run in this round
    measurement: Measurement | None = None
    kept: bool | None = None  # None = not finished


class Version(BaseModel):
    n: int  # 0 = the paper from Sections 3.4-3.5; k = after the k-th meta refinement
    method: Method
    ablation: str  # artifact names
    paper: str


class MetaRound(BaseModel):
    n: int
    version: Version
    review: MetaReview | None = None
    revision: MetaRevision | None = None


class MetaReport(BaseModel):
    rounds: list[MetaRound] = Field(default_factory=list)
    final: Version | None = None
    accepted: bool | None = None  # the meta-reviewer accepted the final paper
    done: bool = False


# ---------- prompts ----------
META_REVIEWER = (
    "You are the Meta-Reviewer, the area chair for a top-tier venue. You are given a finished "
    "manuscript, the in-loop peer reviews with the authors' responses, and an independent final "
    "review. Make the final publication assessment.\n\n"
    "Accept if the paper meets the bar of a top-tier venue as it stands. Refine if it has a "
    "critical algorithmic or empirical weakness: the method is not strong or novel enough, its "
    "gain does not come from what it proposes, or the evidence does not support its main claim. "
    "A refinement changes the method itself and re-runs every experiment, ablation and the "
    "write-up, so do not refine for problems of writing alone; the review loop has dealt with "
    "those. If you refine, say concretely what to change in the method so the result would meet "
    "the bar, staying within the problem's rules."
)
REFINER = (
    "You are the Idea Refiner. A meta-reviewer found a critical weakness in a finished paper and "
    "asked for the method to be revised. Write the revised idea. Use the meta-review's direction, "
    "keep what the ablations show works, and make it a concrete change to the existing code that "
    "follows the problem's rules. The revision is kept only if it measures strictly better than "
    "the current method on the full benchmark."
)


def _paper_text(run: Run, v: Version, paper: PaperReport) -> str:
    rounds = []
    for r in paper.rounds:
        if r.review:
            rounds.append(f"### Review {r.n}\n{_review_md(r.review)}")
        if r.revision:
            rounds.append(f"### Authors' response {r.n}\n{r.revision.response}")
    final = _review_md(paper.final_review) if paper.final_review else "(none)"
    return (
        f"# The manuscript\n\n{render(paper.final, *paper_tables(run, paper, v.ablation))}\n"
        f"# In-loop reviews\n\n" + ("\n\n".join(rounds) or "(none)") + f"\n\n# Independent final review\n\n{final}"
    )


def _measured(problem: Problem, run: Run, method: Method, abl_name: str) -> str:
    base = (run.load("baseline").get("full") or {}).get("results") if run.has("baseline") else None
    abl = load_report(run, abl_name)
    last = abl.rounds[-1] if abl.rounds else None
    metric = problem.primary_metric
    return (
        f"Primary metric: {metric.name} ({'higher' if metric.goal == 'max' else 'lower'} is better), full benchmark.\n"
        f"- baseline: {problem.value(base)}\n- the method: {problem.value(method.full_results)}  {method.full_results}\n"
        f"- ablation verdict: {abl.verdict or '(none)'}\n"
        + (f"- core mechanism, per the ablation planner: {last.core_mechanism}\n"
           f"- ablation critic: {last.critique.reasoning if last.critique else '(none)'}\n" if last else "")
    )


def _revise_task(problem: Problem, method: Method, idea: Idea, mr: MetaReview) -> str:
    return (
        f"{problem.brief()}\n## The current method\n{_idea_text(method.idea)}\n"
        f"## The revised idea to implement\n{_idea_text(idea)}\n"
        f"## Why it is being revised (the meta-review)\n{mr.critique}\n\n{mr.direction}\n\n## Your task\n"
        "This directory holds the current method. Change it into the revised idea. Keep the parts "
        f"the revised idea keeps. Check it on `{problem.subset_cmd}` as you go.\n{_coder_rules(problem, 'full')}"
    )


# ---------- the stage ----------
def load_meta(run: Run) -> MetaReport:
    return MetaReport.model_validate(run.load("meta")) if run.has("meta") else MetaReport()


def run_meta(llm: LLM, coder: Coder, run: Run) -> MetaReport:
    problem, budgets = run.problem(), run.config().budgets
    first = load_paper(run)
    if first is None or not first.done:
        raise EvaluationError("this run has no finished paper yet; run `scietwo write` on it first")
    report = load_meta(run)
    if report.done:
        return report
    save = lambda: run.save("meta", report)  # noqa: E731
    calls = {"critic": 0, "refine": 0}
    v0 = Version(n=0, method=first.method, ablation="ablation", paper="paper")
    current = {"v": v0}

    def critic(v: Version) -> Judgement:
        n = calls["critic"] = calls["critic"] + 1
        if n > 1 and report.rounds[n - 2].revision.kept is False:
            return Judgement(Verdict.REJECT, "the revision was not strictly better; the previous paper stands")
        if n > len(report.rounds):
            report.rounds.append(MetaRound(n=n, version=v))
            save()
        r = report.rounds[n - 1]
        if r.review is None:
            paper = load_paper(run, v.paper)
            r.review = llm.structured(
                "meta_reviewer", META_REVIEWER,
                f"{problem.brief()}\n## Measured by the pipeline\n{_measured(problem, run, v.method, v.ablation)}\n"
                f"{_paper_text(run, v, paper)}",
                MetaReview,
            )
            run.log("meta.reviewed", round=n, paper=v.paper, decision=r.review.decision)
            save()
        mr = r.review
        return Judgement(Verdict.ACCEPT, mr.critique) if mr.decision == "accept" \
            else Judgement(Verdict.REFINE, mr.direction or mr.critique)

    def refine(v: Version, feedback: str) -> Version:
        k = calls["refine"] = calls["refine"] + 1
        r = report.rounds[k - 1]
        if r.revision is None:
            idea = llm.structured(
                "meta_refiner", REFINER,
                f"{problem.brief()}\n{_idea_text(v.method.idea)}\n## Measured\n"
                f"{_measured(problem, run, v.method, v.ablation)}\n## The meta-review\n{r.review.critique}\n\n"
                f"Direction: {feedback}",
                Idea,
            )
            taken = {x.version.method.title for x in report.rounds} | set(_titles(run))
            if idea.title in taken:
                idea.title = f"{idea.title} (meta-revised {k})"
            r.revision = MetaRevision(source=v.method.title, idea=idea)
            save()
        rev = r.revision
        if rev.kept is None:
            if rev.reference is None:
                rev.reference = measure(problem, Path(v.method.workspace), "full", budgets, run)
                if not rev.reference.ok:
                    raise EvaluationError(f"the method no longer runs on the full benchmark ({v.method.workspace})")
                save()
            ws = _workspace(run, Path(v.method.workspace), rev.idea.title, prefix=f"meta{k}")
            rev.workspace = str(ws)
            save()
            res = _code(coder, run, problem, budgets, ws, _revise_task(problem, v.method, rev.idea, r.review),
                        "meta_engineer")
            rev.coder_summary = res.summary[:3000]
            rev.measurement = measure(problem, ws, "full", budgets, run)
            rev.kept = (rev.measurement.ok and problem.better(rev.measurement.results, v.method.full_results)
                        and problem.better(rev.measurement.results, rev.reference.results))
            run.log("meta.revised", round=k, source=v.method.title, title=rev.idea.title, kept=rev.kept,
                    value=problem.value(rev.measurement.results),
                    reference=problem.value(rev.reference.results))
            save()
        if not rev.kept:
            return v
        method = Method(title=rev.idea.title, idea=rev.idea, workspace=rev.workspace,
                        full_results=rev.measurement.results)
        new = Version(n=k, method=method, ablation=f"ablation-meta{k}", paper=f"paper-meta{k}")
        abl = run_ablation(llm, coder, run, start=method, name=new.ablation)
        prev = load_paper(run, v.paper)
        note = (
            "## How this method came about\nA meta-review of an earlier paper on "
            f"{v.method.title} (measured {problem.value(v.method.full_results)}) asked for the method to be "
            f"revised: {r.review.critique}\nThe revision measured {problem.value(rev.measurement.results)}, "
            f"strictly better, so it replaced that method. Say so in the paper."
        )
        run_write(llm, coder, run, ablation=new.ablation, name=new.paper, note=note,
                  earlier=[*prev.earlier, prev.method])
        new.method = abl.final or method
        current["v"] = new
        return new

    res = stage("meta", v0, critic, refine, budgets.meta_refine + 1, run)
    report.final = current["v"]
    report.accepted = res.accepted
    report.done = True
    run.log("meta.done", final=report.final.paper, method=report.final.method.title, accepted=report.accepted)
    save()
    _write_final(run, report)
    return report


def _titles(run: Run) -> list[str]:
    return [t["idea"]["title"] for t in run.load("traces")] if run.has("traces") else []


def _write_final(run: Run, report: MetaReport) -> Path:
    out = run.root / "final"
    shutil.copytree(run.root / report.final.paper, out, dirs_exist_ok=True)
    parts = ["# Meta-review\n"]
    for r in report.rounds:
        if r.review is None:
            continue
        parts.append(f"## Round {r.n}: {r.version.paper} ({r.version.method.title})\n\n"
                     f"**Decision: {r.review.decision}**\n\n{r.review.critique}\n")
        if r.review.direction:
            parts.append(f"Direction: {r.review.direction}\n")
        if r.revision:
            rev = r.revision
            got = rev.measurement.results if rev.measurement else None
            parts.append(f"Revision **{rev.idea.title}**: measured {got} against a re-run of {rev.source} at "
                         f"{rev.reference.results if rev.reference else None}; "
                         f"{'kept' if rev.kept else 'not kept'}.\n")
    parts.append(f"Final paper: {report.final.paper} ({'accepted' if report.accepted else 'not accepted'} by the "
                 "meta-reviewer).\n")
    (out / "meta-review.md").write_text("\n".join(parts))
    return out
