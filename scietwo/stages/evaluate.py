"""Section 3.2: turn an idea into code and measure it.

    reproduce the baseline on the subset                 (once per run)
    Subset Coder implements the idea in a copy of the baseline
    Subset Critic -> Bad | Good | Engineer               (engineering loop, max N_eng rounds)
    Good ideas only: run the full benchmark
    Full Critic   -> Bad | Good | Engineer               (same loop)

Each idea leaves a trace (h, E, C, d, r): the idea, its experiments, where its code is, the
final decision and the reasoning. Section 3.3 evolves new ideas from these, failures included.

Three things here are ours, not the paper's:

- The pipeline runs the benchmark command itself after every coding-agent call and judges
  only that measurement. The agent's own results file is deleted first.
- A problem's `protected_files` (its benchmark harness) are put back from the baseline
  before each measurement.
- "Good" needs a strictly better primary metric than the measured baseline. A critic that
  says Good without one is overruled.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from ..coder import CoderResult, fresh_workspace
from ..config import Budgets
from ..llm import LLM
from ..problem import Problem
from ..stage import Judgement, Verdict, stage
from ..state import Run, _slug
from .seeds import Idea, SeedIdea

Phase = Literal["subset", "full"]


class EvaluationError(RuntimeError):
    """The stage cannot go on: no seed ideas, or a baseline that does not run."""


class Coder(Protocol):
    def run(self, workdir: Path, task: str, budget_usd: float, results_file: str = ...,
            timeout_s: int = ..., role: str = ..., run: Run | None = ...) -> CoderResult: ...


# ---------- schemas ----------
class Decision(StrEnum):
    BAD = "bad"
    GOOD = "good"
    ENGINEER = "engineer"


class Critique(BaseModel):
    decision: Decision = Field(description="good, bad, or engineer (the idea has not had a fair test yet)")
    reasoning: str = Field(description="Why, citing the measured numbers")
    engineering_feedback: str = Field(
        description="If engineer: exactly what to fix so the idea gets a fair test. Otherwise empty."
    )


class Measurement(BaseModel):
    """One run of a benchmark command by the pipeline itself."""

    ok: bool  # exit 0 and a results file holding a numeric primary metric
    results: dict[str, Any] | None
    returncode: int | None  # None = timed out
    seconds: float
    log_tail: str
    restored: list[str] = Field(default_factory=list)  # protected files that had been changed


class Experiment(BaseModel):
    phase: Phase
    round: int  # 0 = first attempt, 1.. = engineering rounds
    coder_summary: str  # the agent's own account; never used as evidence
    cost_usd: float
    measurement: Measurement
    decision: Decision
    reasoning: str


class Baseline(BaseModel):
    workspace: str
    subset: Measurement
    full: Measurement | None = None  # measured the first time an idea reaches the full set


class Trace(BaseModel):
    idea: Idea  # h
    origin: Literal["seed", "evolved"] = "seed"
    parents: list[str] = Field(default_factory=list)  # for an evolved idea: the tried ideas it builds on
    experiments: list[Experiment]  # E
    workspace: str  # C: the directory holding the idea's code
    decision: Literal["good", "bad"]  # d: good only if it won on the full benchmark
    reasoning: str  # r
    reached: Phase
    subset_results: dict[str, Any] | None = None
    full_results: dict[str, Any] | None = None
    baseline_subset: dict[str, Any] | None = None
    baseline_full: dict[str, Any] | None = None


# ---------- prompts ----------
CRITIC = (
    "You are the {name} Critic in an autonomous research loop. A research idea was implemented "
    "in a copy of the baseline code and then measured on {scope}. The pipeline ran the benchmark "
    "command itself, so the numbers you are given are real. The coding agent's summary is its own "
    "unverified account: use it to understand what was built, never as evidence of a result.\n\n"
    "Answer with one decision:\n"
    "- good: the measured primary metric beats the baseline measured the same way, no rule is "
    "broken, and what was built is the idea, not a different method in its place.{good_means}\n"
    "- engineer: the idea has not had a fair test yet. It crashed, has a bug, overran a limit, was "
    "only partly implemented, or a setting the idea itself needs is plainly wrong. Say exactly what "
    "to fix. Do not use this to ask for a different idea.\n"
    "- bad: the idea had a fair test and its measured result does not beat the baseline, or it "
    "only wins by breaking a rule, by exploiting the benchmark, or because something other than "
    "the idea was built.\n\n"
    "Your question is whether the method as built beats the baseline. Which of its parts earn "
    "the gain is the ablation stage's question, which comes later and runs its own experiments. "
    "Do not reject a measured win because a simpler variant might do as well: say so in your "
    "reasoning, where the later stages will read it."
)
SUBSET_CRITIC = CRITIC.format(
    name="Subset", scope="a fast subset of the benchmark",
    good_means=" It then goes on to the full benchmark, which costs far more.",
)
FULL_CRITIC = CRITIC.format(
    name="Full-set", scope="the whole benchmark",
    good_means=" It then counts as a successful idea.",
)


def _idea_text(idea: Idea) -> str:
    return (
        f"## The idea\n**{idea.title}**\n\nHypothesis: {idea.hypothesis}\n\nMethod: {idea.method}\n\n"
        f"Risks: {idea.risks}\n"
    )


def _numbers(problem: Problem, new: dict | None, ref: dict | None) -> str:
    new, ref = new or {}, ref or {}
    declared = {m.name: f"{'higher' if m.goal == 'max' else 'lower'} is better" for m in problem.metrics}
    rows = []
    for name in [*declared, *sorted((set(new) | set(ref)) - set(declared))]:
        note = declared.get(name, "not a declared metric")
        rows.append(f"- {name} ({note}): this idea {new.get(name, 'missing')} | baseline {ref.get(name, 'missing')}")
    return "\n".join(rows)


def _coder_rules(problem: Problem, phase: Phase) -> str:
    cmd = problem.subset_cmd if phase == "subset" else problem.full_cmd
    protected = (
        f"- Do not edit {', '.join(problem.protected_files)}. They are restored from the baseline "
        "before measurement, so a change there only hides a failure from you.\n"
        if problem.protected_files else ""
    )
    return (
        f"- The benchmark command is `{cmd}`. It writes its numbers to `{problem.results_file}`.\n"
        "- When you finish, the pipeline deletes that file and runs the command again itself. Only "
        "that run counts, so leave the code in a state where the command works from a clean start.\n"
        f"{protected}"
        "- Follow every rule in the problem statement. A result that breaks one is discarded.\n"
        "- Work only inside the current directory.\n"
        "- End with a short summary: which files you changed, what you ran, the numbers you saw, "
        "and anywhere you departed from the idea as written."
    )


def _implement_task(problem: Problem, idea: Idea, baseline: Baseline) -> str:
    return (
        f"{problem.brief()}\n{_idea_text(idea)}\n## Your task\n"
        "You are in a copy of the baseline code. Implement the idea above as a change to this code, "
        "then check it on the subset benchmark.\n\n"
        f"The baseline, measured here on the subset: {json.dumps(baseline.subset.results)}\n\n"
        "- Implement the idea as described. Do not swap in a different method, and do not tune "
        "parts of the baseline the idea does not touch: the point is to test this idea.\n"
        "- If the idea turns out not to help, say so plainly. An honest negative result is useful.\n"
        f"{_coder_rules(problem, 'subset')}"
    )


def _engineer_task(problem: Problem, idea: Idea, phase: Phase, m: Measurement, feedback: str) -> str:
    scope = "the subset benchmark" if phase == "subset" else "the full benchmark"
    measured = json.dumps(m.results) if m.ok else f"no usable results (exit {m.returncode})"
    return (
        f"{problem.brief()}\n{_idea_text(idea)}\n## Your task\n"
        f"This directory already holds an implementation of the idea. It was measured on {scope} and "
        "the critic says it has not had a fair test yet. Fix that. Keep the idea what it is: repair "
        "bugs, crashes, limit overruns and settings the idea itself depends on, and nothing else.\n\n"
        f"## What the critic wants fixed\n{feedback}\n\n"
        f"## The last measurement\n{measured}\n\nEnd of the command's output:\n```\n{m.log_tail}\n```\n\n"
        f"{_coder_rules(problem, phase)}"
    )


def _baseline_task(problem: Problem, m: Measurement) -> str:
    return (
        f"{problem.brief()}\n## Your task\n"
        f"This is the baseline code. Its subset benchmark, `{problem.subset_cmd}`, does not run here "
        f"(exit {m.returncode}). Get it running without changing the method or the benchmark: fix "
        "the environment, paths or dependencies only.\n\n"
        f"End of the command's output:\n```\n{m.log_tail}\n```\n\n{_coder_rules(problem, 'subset')}"
    )


# ---------- coding calls ----------
def _code(coder: Coder, run: Run, problem: Problem, budgets: Budgets, ws: Path, task: str, role: str) -> CoderResult:
    """One coding-agent call. A call that stopped at its dollar cap may still have left
    working code, so it goes on to be measured. Any other failure (a usage limit, a
    login problem, a timeout) stops the stage: the idea did not get its attempt, and
    measuring the untouched workspace would record that as the idea failing."""
    res = coder.run(ws, task, budgets.coder_call_budget_usd, problem.results_file, role=role, run=run)
    if not res.ok and "budget" not in res.subtype:
        why = (res.summary or res.stderr or "no output").strip().splitlines()[-1][:300]
        raise EvaluationError(f"the coding agent failed during {role} ({res.subtype or 'error'}): {why}")
    return res


# ---------- measurement ----------
def measure(problem: Problem, workdir: Path, phase: Phase, budgets: Budgets, run: Run | None = None) -> Measurement:
    """Run the benchmark command ourselves and read what it wrote."""
    workdir = Path(workdir)
    cmd, timeout_s = (
        (problem.subset_cmd, budgets.subset_timeout_s) if phase == "subset"
        else (problem.full_cmd, budgets.full_timeout_s)
    )
    restored = []
    for rel in problem.protected_files:
        src, dst = Path(problem.baseline_dir) / rel, workdir / rel
        if not src.is_file():
            raise EvaluationError(f"protected file {rel} is not in the baseline ({problem.baseline_dir})")
        if not dst.is_file() or dst.read_bytes() != src.read_bytes():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(rel)
    results_path = workdir / problem.results_file
    results_path.unlink(missing_ok=True)  # whatever is there is the agent's claim, not a measurement

    t0 = time.monotonic()
    try:
        proc = subprocess.run(cmd, shell=True, cwd=workdir, capture_output=True, text=True, timeout=timeout_s)
        returncode, output = proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        returncode, output = None, f"timed out after {timeout_s}s"
    seconds = round(time.monotonic() - t0, 2)

    results = None
    if results_path.is_file():
        try:
            loaded = json.loads(results_path.read_text())
            results = loaded if isinstance(loaded, dict) else None
        except json.JSONDecodeError:
            output += f"\n{problem.results_file} is not valid JSON"
    elif returncode == 0:
        output += f"\nthe command exited 0 but wrote no {problem.results_file}"
    if results is not None and problem.value(results) is None:
        output += f"\n{problem.results_file} has no numeric {problem.primary_metric.name}"

    m = Measurement(
        ok=returncode == 0 and problem.value(results) is not None,
        results=results, returncode=returncode, seconds=seconds, log_tail=output[-1500:], restored=restored,
    )
    if run:
        run.log("evaluate.measure", phase=phase, workdir=str(workdir), ok=m.ok, results=results,
                returncode=returncode, seconds=seconds, restored=restored)
    return m


# ---------- baseline ----------
def reproduce_baseline(coder: Coder, run: Run) -> Baseline:
    """Measure the baseline on the subset, in its own workspace. Every idea starts as a copy
    of that workspace and is compared with that number. The coding agent is called only if
    the command does not run as given (ours: the paper always uses a Baseline Coder)."""
    if run.has("baseline"):
        return Baseline.model_validate(run.load("baseline"))
    problem, budgets = run.problem(), run.config().budgets
    ws = run.work / "baseline"
    if not ws.exists():
        fresh_workspace(run, problem.baseline_dir, "baseline")
    m = measure(problem, ws, "subset", budgets, run)
    for _ in range(budgets.engineer_rounds):  # ours: the same cap as the engineering loop
        if m.ok:
            break
        _code(coder, run, problem, budgets, ws, _baseline_task(problem, m), "baseline_coder")
        m = measure(problem, ws, "subset", budgets, run)
    if not m.ok:
        last = (m.log_tail.strip().splitlines() or ["no output"])[-1]
        raise EvaluationError(f"the baseline does not run on the subset (`{problem.subset_cmd}` in {ws}): {last}")
    base = Baseline(workspace=str(ws), subset=m)
    run.save("baseline", base)
    return base


def baseline_full(run: Run, base: Baseline) -> Baseline:
    """Measure the baseline on the full benchmark, once, the first time it is needed.

    Ours: the paper's full critic compares with the published SOTA number. We compare
    with the baseline measured on this machine, so both sides come from the same harness."""
    if base.full is None:
        problem = run.problem()
        m = measure(problem, Path(base.workspace), "full", run.config().budgets, run)
        if not m.ok:
            last = (m.log_tail.strip().splitlines() or ["no output"])[-1]
            raise EvaluationError(f"the baseline does not run on the full benchmark (`{problem.full_cmd}`): {last}")
        base.full = m
        run.save("baseline", base)
    return base


# ---------- one idea ----------
@dataclass
class _Attempt:
    round: int
    coder: CoderResult | None  # None = measured without a coding call (the first full-set run)
    m: Measurement


def _workspace(run: Run, src: Path, title: str, prefix: str = "idea") -> Path:
    """A new workspace copied from `src`. An interrupted attempt's directory is left alone."""
    name, n = f"{prefix}-{_slug(title)}", 1
    while (run.work / name).exists():
        n += 1
        name = f"{prefix}-{_slug(title)}-{n}"
    return fresh_workspace(run, src, name)


def _judge(llm: LLM, coder: Coder, run: Run, problem: Problem, budgets: Budgets, idea: Idea, ws: Path,
           phase: Phase, first: _Attempt, reference: Measurement, experiments: list[Experiment]) -> bool:
    """The critic and engineering loop for one phase. True if the idea came out Good."""
    system = SUBSET_CRITIC if phase == "subset" else FULL_CRITIC
    metric = problem.primary_metric.name

    def critic(a: _Attempt) -> Judgement:
        left = budgets.engineer_rounds - a.round
        if not a.m.ok:
            # Nothing was measured, so there is nothing for a critic to weigh.
            c = Critique(
                decision=Decision.ENGINEER,
                reasoning="The benchmark command gave no usable results.",
                engineering_feedback=f"The command failed (exit {a.m.returncode}). Make it run and write "
                                     f"{problem.results_file} with a numeric {metric}.",
            )
        else:
            restored = (
                f"\n\nThe agent had changed {', '.join(a.m.restored)}, which it must not. Those files were "
                "restored before this measurement." if a.m.restored else ""
            )
            c = llm.structured(
                f"{phase}_critic", system,
                f"{problem.brief()}\n{_idea_text(idea)}\n"
                f"## Measured results ({phase})\n{_numbers(problem, a.m.results, reference.results)}{restored}\n\n"
                f"## End of the benchmark command's output\n```\n{a.m.log_tail}\n```\n\n"
                f"## The coding agent's own summary (unverified)\n{a.coder.summary if a.coder else '(no coding call)'}\n\n"
                f"Engineering rounds left: {left}."
                + (" With none left, `engineer` discards the idea." if left == 0 else ""),
                Critique,
            )
            if c.decision == Decision.GOOD and not problem.better(a.m.results, reference.results):
                run.log("evaluate.overruled", phase=phase, idea=idea.title, critic_reasoning=c.reasoning,
                        measured=problem.value(a.m.results), baseline=problem.value(reference.results))
                c = Critique(
                    decision=Decision.ENGINEER,
                    reasoning=f"Overruled: the critic said good, but measured {metric} "
                              f"{problem.value(a.m.results)} does not beat the baseline's "
                              f"{problem.value(reference.results)}. The critic wrote: {c.reasoning}",
                    engineering_feedback=c.engineering_feedback
                    or f"The measured {metric} must be strictly better than the baseline's.",
                )
        experiments.append(Experiment(
            phase=phase, round=a.round, coder_summary=(a.coder.summary if a.coder else "")[:4000],
            cost_usd=a.coder.cost_usd if a.coder else 0.0, measurement=a.m,
            decision=c.decision, reasoning=c.reasoning,
        ))
        verdict = {Decision.GOOD: Verdict.ACCEPT, Decision.BAD: Verdict.REJECT, Decision.ENGINEER: Verdict.REFINE}
        return Judgement(verdict[c.decision], c.engineering_feedback or c.reasoning)

    def refine(a: _Attempt, feedback: str) -> _Attempt:
        res = _code(coder, run, problem, budgets, ws, _engineer_task(problem, idea, phase, a.m, feedback),
                    f"{phase}_engineer")
        return _Attempt(a.round + 1, res, measure(problem, ws, phase, budgets, run))

    # One verdict on the first attempt, then one after each engineering round.
    return stage(f"evaluate.{phase}", first, critic, refine, budgets.engineer_rounds + 1, run).accepted


def evaluate_idea(llm: LLM, coder: Coder, run: Run, idea: Idea, base: Baseline,
                  origin: Literal["seed", "evolved"] = "seed", parents: list[str] | None = None) -> Trace:
    problem, budgets = run.problem(), run.config().budgets
    ws = _workspace(run, Path(base.workspace), idea.title)
    run.log("evaluate.idea.start", title=idea.title, origin=origin, workspace=str(ws))
    experiments: list[Experiment] = []

    res = _code(coder, run, problem, budgets, ws, _implement_task(problem, idea, base), "subset_coder")
    first = _Attempt(0, res, measure(problem, ws, "subset", budgets, run))
    good = _judge(llm, coder, run, problem, budgets, idea, ws, "subset", first, base.subset, experiments)
    reached: Phase = "subset"
    if good:
        base = baseline_full(run, base)
        assert base.full is not None
        reached = "full"
        first = _Attempt(0, None, measure(problem, ws, "full", budgets, run))
        good = _judge(llm, coder, run, problem, budgets, idea, ws, "full", first, base.full, experiments)

    def last(phase: Phase) -> dict[str, Any] | None:
        runs = [e.measurement.results for e in experiments if e.phase == phase]
        return runs[-1] if runs else None

    final = experiments[-1]
    reasoning = final.reasoning
    if final.decision == Decision.ENGINEER:
        reasoning += f" Discarded: no engineering rounds left (limit {budgets.engineer_rounds})."
    trace = Trace(
        idea=idea, origin=origin, parents=parents or [], experiments=experiments, workspace=str(ws),
        decision="good" if good else "bad", reasoning=reasoning, reached=reached,
        subset_results=last("subset"), full_results=last("full"),
        baseline_subset=base.subset.results, baseline_full=base.full.results if base.full else None,
    )
    run.log("evaluate.idea.done", title=idea.title, decision=trace.decision, reached=reached,
            subset=problem.value(trace.subset_results), full=problem.value(trace.full_results))
    return trace


# ---------- stage ----------
def load_traces(run: Run) -> list[Trace]:
    return [Trace.model_validate(t) for t in run.load("traces")] if run.has("traces") else []


def evaluate_and_save(llm: LLM, coder: Coder, run: Run, idea: Idea,
                      origin: Literal["seed", "evolved"] = "seed", parents: list[str] | None = None) -> Trace:
    """Section 3.2 for one idea, with its trace appended to the run's `traces` artifact."""
    trace = evaluate_idea(llm, coder, run, idea, reproduce_baseline(coder, run), origin, parents)
    run.save("traces", [*load_traces(run), trace])
    return trace


def run_evaluation(llm: LLM, coder: Coder, run: Run, count: int = 1, pick: int | None = None) -> list[Trace]:
    """Evaluate the next `count` seed ideas that have no trace yet, most novel first, or
    the one at 1-based position `pick`. Traces are saved after every idea, so a stop
    part-way costs at most the idea in flight. Returns the new traces."""
    if not run.has("seed_ideas"):
        raise EvaluationError("this run has no seed ideas yet; run `scietwo seeds` on it first")
    seeds = [SeedIdea.model_validate(s) for s in run.load("seed_ideas")]
    traces = load_traces(run)
    done = {t.idea.title: t for t in traces}
    if pick is not None:
        if not 1 <= pick <= len(seeds):
            raise EvaluationError(f"there is no idea {pick}; this run has ideas 1 to {len(seeds)}")
        title = seeds[pick - 1].idea.title
        if title in done:
            raise EvaluationError(f"idea {pick} ({title}) was already evaluated: {done[title].decision}")
        todo = [seeds[pick - 1]]
    else:
        todo = [s for s in seeds if s.idea.title not in done][:count]
    return [evaluate_and_save(llm, coder, run, s.idea) for s in todo]
