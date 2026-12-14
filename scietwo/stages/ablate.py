"""Section 3.4: check that the winner's gain comes from its idea.

    Ablation Planner -> N_p ablations of the best method (each removes or replaces one part)
    Ablation Coder   -> one copy of the method per ablation; the pipeline measures each
    Ablation Critic  -> is the gain attributable to the proposed mechanism?
        no: refine the idea once (Idea Refiner + coder); keep the refinement only if it is
            strictly better, and if it is kept, ablate it in turn

The paper's example (App. B) is the reason this stage exists: a method that won on five of
six metrics was rejected because its gain came from EMA and label smoothing, not from what
it proposed. Ours, not the paper's:

- Ablations run on the full benchmark, the one the method won on.
- Each round first re-measures the method itself, so the critic can see how much a number
  moves between two runs of the same code before reading anything into a difference.
- A refinement is kept only if it beats both the method's selection number and that
  re-measurement.
- The report is saved after every step and replayed on a re-run, so a stop part-way costs
  at most the call in flight.
"""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ..config import Budgets
from ..llm import LLM
from ..problem import Problem
from ..stage import Judgement, Verdict, stage
from ..state import Run
from .evaluate import (
    Coder, EvaluationError, Measurement, _code, _coder_rules, _idea_text, _workspace, load_traces, measure,
)
from .seeds import Idea

SKIP_PARTS = {"__pycache__", ".venv", "node_modules", ".git"}


# ---------- schemas ----------
class Method(BaseModel):
    title: str
    idea: Idea
    workspace: str
    full_results: dict[str, Any]  # what it was selected or kept on


class AblationPlan(BaseModel):
    name: str = Field(description="Short unique name, e.g. 'no-annealing'")
    component: str = Field(description="Which part of the method this removes or replaces")
    change: str = Field(description="Exactly what to change in the code: what to remove, and what simpler thing replaces it")
    question: str = Field(description="What the result will show about where the gain comes from")


class AblationPlans(BaseModel):
    core_mechanism: str = Field(description="The idea's own mechanism, in one sentence, as distinct from generic parts")
    plans: list[AblationPlan]


class Ablation(BaseModel):
    plan: AblationPlan
    workspace: str
    coder_summary: str = ""
    measurement: Measurement | None = None  # None = not measured yet


class AblationCritique(BaseModel):
    attributable: bool = Field(description="True if the gain over the baseline comes from the proposed mechanism")
    reasoning: str = Field(description="Why, citing the measured numbers of the method, the re-run and each ablation")
    refinement: str = Field(
        description="If not attributable: how to change the idea so its own mechanism carries the gain. Otherwise empty."
    )


class AblationRound(BaseModel):
    n: int
    method: Method
    reference: Measurement | None = None  # the method re-measured at the start of the round
    core_mechanism: str = ""
    ablations: list[Ablation] = Field(default_factory=list)  # empty = not planned yet
    critique: AblationCritique | None = None


class Refinement(BaseModel):
    source: str  # title of the method it refines
    idea: Idea
    workspace: str | None = None
    coder_summary: str = ""
    measurement: Measurement | None = None
    kept: bool | None = None  # None = not finished


class AblationReport(BaseModel):
    rounds: list[AblationRound] = Field(default_factory=list)
    refinements: list[Refinement] = Field(default_factory=list)
    final: Method | None = None
    attributed: bool | None = None
    verdict: str = ""
    done: bool = False


# ---------- prompts ----------
PLANNER = (
    "You are the Ablation Planner in an autonomous research loop. A method beat the baseline on "
    "the full benchmark. Plan ablations that show where its gain comes from. Each ablation removes "
    "or replaces exactly one part of the method with the simplest reasonable stand-in, and keeps "
    "everything else the same.\n\n"
    "First name the idea's own mechanism: what it proposes that is new, as distinct from generic "
    "parts any competent implementation would add (standard local search, using the whole time "
    "budget, tuning, EMA, label smoothing, a bigger model). Then plan the ablations. At least one "
    "must remove the core mechanism while keeping the generic parts, so its result shows whether "
    "the gain belongs to the idea. At least one must keep the core mechanism and remove a generic "
    "part. Use the code diff to see what was actually built, not only what the idea says."
)
CRITIC = (
    "You are the Ablation Critic. Decide whether a method's gain over the baseline is attributable "
    "to the mechanism it proposes. Every number you are given was measured by the pipeline on the "
    "full benchmark. The method was also re-run once at the start of this round: the gap between "
    "its two runs shows how much a number moves by chance, so do not read a smaller difference "
    "between an ablation and the method as an effect.\n\n"
    "The gain is attributable if removing the core mechanism loses most of it, while the generic "
    "parts on their own do not account for it. If the generic parts carry the gain (the method "
    "does as well, or nearly, without its mechanism), it is not attributable, however large the "
    "gain is. In that case say how the idea could be changed so that its own mechanism carries "
    "the gain."
)
REFINER = (
    "You are the Idea Refiner. Ablations showed that a method's gain does not come from the "
    "mechanism it proposes. Using the critic's analysis and the measured ablations, write a "
    "refined version of the idea whose own mechanism should carry the gain. Keep what the "
    "ablations show works, change or strengthen the mechanism, and stay a concrete change to "
    "the existing code that follows the problem's rules."
)


# ---------- helpers ----------
def code_diff(base: Path, new: Path, limit: int = 60_000) -> str:
    """Unified diff of the text files that differ between two workspaces, capped at `limit` characters."""
    def files(root: Path) -> dict[str, Path]:
        return {
            str(p.relative_to(root)): p for p in root.rglob("*")
            if p.is_file() and not SKIP_PARTS & set(p.relative_to(root).parts)
        }

    a, b = files(Path(base)), files(Path(new))
    out: list[str] = []
    for rel in sorted(set(a) | set(b)):
        try:
            old_text = a[rel].read_text().splitlines(keepends=True) if rel in a else []
            new_text = b[rel].read_text().splitlines(keepends=True) if rel in b else []
        except UnicodeDecodeError:
            continue
        out.extend(difflib.unified_diff(old_text, new_text, f"baseline/{rel}", f"method/{rel}"))
    text = "".join(out)
    return text if len(text) <= limit else text[:limit] + f"\n... (diff cut at {limit} characters)\n"


def _num(problem: Problem, results: dict | None) -> str:
    v = problem.value(results)
    return "no result" if v is None else f"{v:.6g}"


def _table(problem: Problem, r: AblationRound, baseline: dict | None) -> str:
    metric = problem.primary_metric
    lines = [
        f"Primary metric: {metric.name} ({'higher' if metric.goal == 'max' else 'lower'} is better).",
        f"- baseline: {_num(problem, baseline)}  {baseline}",
        f"- the method, as selected: {_num(problem, r.method.full_results)}  {r.method.full_results}",
        f"- the method, re-run now: {_num(problem, r.reference.results if r.reference else None)}  "
        f"{r.reference.results if r.reference else None}",
    ]
    for a in r.ablations:
        m = a.measurement
        got = m.results if m and m.ok else None
        note = "" if m and m.ok else f" (failed, exit {m.returncode if m else '?'})"
        lines.append(f"- ablation {a.plan.name} [removes: {a.plan.component}]: {_num(problem, got)}{note}  {got}")
    return "\n".join(lines)


def _ablation_task(problem: Problem, method: Method, plan: AblationPlan) -> str:
    return (
        f"{problem.brief()}\n{_idea_text(method.idea)}\n## Your task\n"
        "This directory holds an implementation of the idea above, which beat the baseline. Make "
        "one change, for an ablation study, and nothing else:\n\n"
        f"- Part to remove or replace: {plan.component}\n- Change: {plan.change}\n\n"
        "Leave every other part exactly as it is. Do not tune the ablated version to do well or "
        "badly: the point is to see what this one part contributes. Make sure the code still "
        f"runs; `{problem.subset_cmd}` is a quick check.\n{_coder_rules(problem, 'full')}"
    )


def _refine_task(problem: Problem, method: Method, idea: Idea, critique: AblationCritique) -> str:
    return (
        f"{problem.brief()}\n## The current method\n{_idea_text(method.idea)}\n"
        f"## The refined idea to implement\n{_idea_text(idea)}\n"
        f"## Why it is being refined\n{critique.reasoning}\n\n{critique.refinement}\n\n## Your task\n"
        "This directory holds the current method. Change it into the refined idea. Keep the parts "
        f"the refined idea keeps. Check it on `{problem.subset_cmd}` as you go.\n"
        f"{_coder_rules(problem, 'full')}"
    )


# ---------- the stage ----------
def _best_method(run: Run) -> Method:
    if not run.has("selection"):
        raise EvaluationError("this run has no selected method yet; run `scietwo evolve` on it first")
    best = run.load("selection")["best"]
    if best is None:
        raise EvaluationError("no idea in this run beat the baseline on the full benchmark, so there is nothing to ablate")
    trace = next((t for t in load_traces(run) if t.idea.title == best["title"]), None)
    if trace is None:
        raise EvaluationError(f"the selected idea ({best['title']}) has no trace in this run")
    return Method(title=trace.idea.title, idea=trace.idea, workspace=best["workspace"],
                  full_results=best["full_results"])


def load_report(run: Run, name: str = "ablation") -> AblationReport:
    return AblationReport.model_validate(run.load(name)) if run.has(name) else AblationReport()


def run_ablation(llm: LLM, coder: Coder, run: Run, start: Method | None = None, name: str = "ablation") -> AblationReport:
    """Ablate `start` (default: the selected method) and save the report as artifact `name`.
    Section 3.6 calls this again under another name for a method the meta-review revised."""
    problem, budgets = run.problem(), run.config().budgets
    report = load_report(run, name)
    if report.done:
        return report
    baseline_full = (run.load("baseline").get("full") or {}).get("results") if run.has("baseline") else None
    save = lambda: run.save(name, report)  # noqa: E731
    calls = {"critic": 0, "refine": 0}
    current = {"method": report.rounds[0].method if report.rounds else (start or _best_method(run))}

    def critic(method: Method) -> Judgement:
        n = calls["critic"] = calls["critic"] + 1
        if n > 1 and report.refinements[n - 2].kept is False:
            # The one refinement did not beat the method, so there is nothing new to ablate.
            return Judgement(Verdict.REJECT, "the refinement was not strictly better; the method stays as it was")
        if n > len(report.rounds):
            report.rounds.append(AblationRound(n=n, method=method))
            save()
        r = report.rounds[n - 1]
        if r.reference is None:
            r.reference = measure(problem, Path(method.workspace), "full", budgets, run)
            if not r.reference.ok:
                raise EvaluationError(f"the method no longer runs on the full benchmark ({method.workspace})")
            save()
        if not r.ablations:
            plans = llm.structured(
                "ablation_planner", PLANNER,
                f"{problem.brief()}\n{_idea_text(method.idea)}\n## Its measured results\n{_table(problem, r, baseline_full)}\n\n"
                f"## Code diff: baseline -> method\n```diff\n{code_diff(problem.baseline_dir, Path(method.workspace))}```\n\n"
                f"Plan {budgets.ablation_plans} ablations.",
                AblationPlans,
            )
            r.core_mechanism = plans.core_mechanism
            r.ablations = [Ablation(plan=p, workspace="") for p in plans.plans[: budgets.ablation_plans]]
            run.log("ablate.planned", round=n, method=method.title, plans=[p.name for p in plans.plans])
            save()
        for a in r.ablations:
            if a.measurement is not None:
                continue
            ws = _workspace(run, Path(method.workspace), f"r{n}-{a.plan.name}", prefix=name)
            a.workspace = str(ws)
            save()
            res = _code(coder, run, problem, budgets, ws, _ablation_task(problem, method, a.plan), "ablation_coder")
            a.coder_summary = res.summary[:3000]
            a.measurement = measure(problem, ws, "full", budgets, run)
            run.log("ablate.measured", round=n, ablation=a.plan.name, ok=a.measurement.ok,
                    value=problem.value(a.measurement.results))
            save()
        if r.critique is None:
            r.critique = llm.structured(
                "ablation_critic", CRITIC,
                f"{problem.brief()}\n{_idea_text(method.idea)}\n## The core mechanism, per the planner\n{r.core_mechanism}\n\n"
                f"## Measured on the full benchmark\n{_table(problem, r, baseline_full)}\n\n## The ablations\n"
                + "\n".join(f"- {a.plan.name}: {a.plan.change} ({a.plan.question})" for a in r.ablations),
                AblationCritique,
            )
            run.log("ablate.judged", round=n, method=method.title, attributable=r.critique.attributable)
            save()
        c = r.critique
        return Judgement(Verdict.ACCEPT, c.reasoning) if c.attributable else Judgement(Verdict.REFINE, c.refinement or c.reasoning)

    def refine(method: Method, feedback: str) -> Method:
        k = calls["refine"] = calls["refine"] + 1
        r = report.rounds[k - 1]
        if k > len(report.refinements):
            idea = llm.structured(
                "idea_refiner", REFINER,
                f"{problem.brief()}\n{_idea_text(method.idea)}\n## Measured\n{_table(problem, r, baseline_full)}\n\n"
                f"## The critic\n{r.critique.reasoning}\n\nSuggested direction: {feedback}",
                Idea,
            )
            if idea.title == method.title:
                idea.title = f"{idea.title} (refined)"
            report.refinements.append(Refinement(source=method.title, idea=idea))
            save()
        ref = report.refinements[k - 1]
        if ref.kept is None:
            ws = _workspace(run, Path(method.workspace), ref.idea.title, prefix=name.replace("ablation", "refined"))
            ref.workspace = str(ws)
            save()
            res = _code(coder, run, problem, budgets, ws, _refine_task(problem, method, ref.idea, r.critique),
                        "refine_coder")
            ref.coder_summary = res.summary[:3000]
            ref.measurement = measure(problem, ws, "full", budgets, run)
            ref.kept = (ref.measurement.ok and problem.better(ref.measurement.results, method.full_results)
                        and problem.better(ref.measurement.results, r.reference.results if r.reference else None))
            run.log("ablate.refined", source=method.title, title=ref.idea.title, kept=ref.kept,
                    value=problem.value(ref.measurement.results))
            save()
        if not ref.kept:
            return method
        current["method"] = Method(title=ref.idea.title, idea=ref.idea, workspace=ref.workspace,
                                   full_results=ref.measurement.results)
        return current["method"]

    result = stage("ablation", current["method"], critic, refine, budgets.ablation_refine + 1, run)
    final = current["method"]
    last = next(r for r in reversed(report.rounds) if r.method.title == final.title)
    report.final = final
    report.attributed = bool(last.critique and last.critique.attributable)
    report.verdict = (
        "attributable: the gain comes from the proposed mechanism" if report.attributed
        else "not attributable: the gain does not come from the proposed mechanism"
    )
    if any(f.kept for f in report.refinements):
        report.verdict += "; the refined method replaced the original"
    report.done = True
    run.log("ablate.done", final=final.title, attributed=report.attributed, rounds=result.rounds)
    save()
    return report
