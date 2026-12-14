"""scietwo command line.

    scietwo new <problem.yaml> [--config cfg.yaml]   create a run directory
    scietwo seeds <run_dir> [--fresh]                limitations + seed ideas (Section 3.1)
    scietwo evaluate <run_dir> [--count N | --idea I]   code and measure ideas (Section 3.2)
    scietwo evolve <run_dir> [--rounds N]            seed + evolved idea per round, then select (3.3)
    scietwo ablate <run_dir>                         ablations of the best method (3.4)
    scietwo write <run_dir>                          draft, review, rebuttal, final review (3.5)
    scietwo show <run_dir>                           stages done, artifacts, spend

Mistakes a user can make (a wrong path, a problem file with a field missing, no `claude`
on PATH) end in one line on stderr and exit status 2. `--debug` shows the traceback.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from .config import Config
from .problem import Problem
from .state import Run


class UserError(Exception):
    """Something the user can fix. The message is the whole report."""


def _invalid(what: str, path: Path, err: ValidationError) -> UserError:
    fields = "; ".join(
        f"{'.'.join(str(p) for p in e['loc']) or '(top level)'}: {e['msg'].lower()}" for e in err.errors()
    )
    return UserError(f"{what} {path} is not valid: {fields}")


def _load(what: str, path: Path, loader):
    """Load a problem or config file, turning the usual failures into a UserError."""
    if not Path(path).is_file():
        raise UserError(f"{what} not found: {path}")
    try:
        return loader(path)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark else ""
        raise UserError(f"{what} {path} is not valid YAML{where}: {getattr(e, 'problem', None) or 'parse error'}") from e
    except ValidationError as e:
        raise _invalid(what, path, e) from e
    except (TypeError, AttributeError) as e:  # YAML that parsed, but not to a mapping
        raise UserError(f"{what} {path} must be a YAML mapping of fields") from e


def _open_run(path: Path) -> Run:
    """A Run for `path`, checked to be a directory that `scietwo new` made."""
    run = Run(path)
    missing = [f for f in ("problem.yaml", "config.yaml") if not (run.root / f).is_file()]
    if missing:
        raise UserError(
            f"not a scietwo run directory: {path} (no {' or '.join(missing)}). "
            "Create one with `scietwo new <problem.yaml>`; it prints the directory to pass here."
        )
    _load("run problem file", run.root / "problem.yaml", lambda _: run.problem())
    _load("run config file", run.root / "config.yaml", lambda _: run.config())
    return run


def cmd_new(args: argparse.Namespace) -> int:
    cfg = _load("config file", args.config, Config.load) if args.config else Config()
    problem = _load("problem file", args.problem, Problem.load)
    if not problem.baseline_dir.is_dir():
        raise UserError(
            f"baseline_dir not found: {problem.baseline_dir} "
            f"(it is resolved relative to {Path(args.problem).parent})"
        )
    run = Run.create(cfg, problem)
    print(run.root)
    return 0


def cmd_seeds(args: argparse.Namespace) -> int:
    import anthropic

    from .llm import AgentRefused, BackendError, make_llm
    from .stages.seeds import run_seed_stage

    run = _open_run(args.run_dir)
    cfg = run.config()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        llm = make_llm(cfg, run=run)
        seeds = run_seed_stage(llm, run, fresh=args.fresh)
    except (BackendError, AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        kept = len(run.load("seed_ideas")) if run.has("seed_ideas") else 0
        resume = (
            f" {kept} idea(s) are saved; run the same command again to continue."
            if kept or run.has("limitations") else ""
        )
        raise UserError(f"seeds stopped: {str(e).rstrip('.')}.{resume}") from e
    for i, s in enumerate(seeds, 1):
        print(f"{i:2}. [{s.novelty.score:4.1f}] {s.idea.title}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    import anthropic

    from . import coder, llm
    from .stages.evaluate import load_traces, run_evaluation

    run = _open_run(args.run_dir)
    cfg, problem = run.config(), run.problem()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        traces = run_evaluation(llm.make_llm(cfg, run=run), coder.make_coder(cfg), run,
                                count=args.count, pick=args.idea)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        kept = len(load_traces(run))
        resume = f" {kept} evaluated idea(s) are saved; run the same command again to continue." if kept else ""
        raise UserError(f"evaluate stopped: {str(e).rstrip('.')}.{resume}") from e
    if not traces:
        print("every seed idea has been evaluated")
    metric = problem.primary_metric.name
    for t in traces:
        print(f"[{t.decision:4}] {t.idea.title}")
        print(f"    subset {metric}: {problem.value(t.subset_results)} (baseline {problem.value(t.baseline_subset)})")
        if t.reached == "full":
            print(f"    full   {metric}: {problem.value(t.full_results)} (baseline {problem.value(t.baseline_full)})")
        why = " ".join(t.reasoning.split())
        print(f"    why:  {why[:400]}{'… (in full in artifacts/traces.json)' if len(why) > 400 else ''}")
        print(f"    code: {t.workspace}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def _print_selection(sel) -> None:
    print(f"{sel.evaluated} idea(s) evaluated, {len(sel.ranking)} good. Stopped: {sel.stopped}.")
    for i, r in enumerate(sel.ranking, 1):
        print(f"{i:2}. {sel.metric} {r.value} [{r.origin}] {r.title}")
    if sel.best:
        print(f"\nbest: {sel.best.title}")
        print(f"      full {sel.metric}: {sel.best.value} (baseline {sel.baseline})")
        print(f"      code: {sel.best.workspace}")
    else:
        print("\nbest: none. No idea has beaten the baseline on the full benchmark.")


def cmd_evolve(args: argparse.Namespace) -> int:
    import anthropic

    from . import coder, llm
    from .stages.evolve import run_evolution

    run = _open_run(args.run_dir)
    cfg = run.config()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        sel = run_evolution(llm.make_llm(cfg, run=run), coder.make_coder(cfg), run, max_rounds=args.rounds)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        raise UserError(
            f"evolve stopped: {str(e).rstrip('.')}. Finished ideas are saved; "
            "run the same command again to continue."
        ) from e
    _print_selection(sel)
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_ablate(args: argparse.Namespace) -> int:
    import anthropic

    from . import coder, llm
    from .stages.ablate import run_ablation

    run = _open_run(args.run_dir)
    cfg, problem = run.config(), run.problem()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        report = run_ablation(llm.make_llm(cfg, run=run), coder.make_coder(cfg), run)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        raise UserError(
            f"ablate stopped: {str(e).rstrip('.')}. Finished ablations are saved; "
            "run the same command again to continue."
        ) from e
    metric = problem.primary_metric.name
    for r in report.rounds:
        ref = problem.value(r.reference.results) if r.reference else None
        print(f"round {r.n}: {r.method.title}")
        print(f"    {metric}: {problem.value(r.method.full_results)} as selected, {ref} re-run")
        for a in r.ablations:
            m = a.measurement
            shown = problem.value(m.results) if m and m.ok else "failed"
            print(f"    - {a.plan.name:28} {shown}")
        if r.critique:
            verdict = "attributable" if r.critique.attributable else "NOT attributable"
            why = " ".join(r.critique.reasoning.split())
            print(f"    critic: {verdict}. {why[:400]}{'…' if len(why) > 400 else ''}")
    for f in report.refinements:
        got = problem.value(f.measurement.results) if f.measurement else None
        print(f"refined: {f.idea.title}: {metric} {got}, {'kept' if f.kept else 'not kept'}")
    print(f"\nresult: {report.verdict}")
    if report.final:
        print(f"method: {report.final.title}\ncode:   {report.final.workspace}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_write(args: argparse.Namespace) -> int:
    import anthropic

    from . import coder, llm
    from .stages.write import run_write

    run = _open_run(args.run_dir)
    cfg = run.config()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        report = run_write(llm.make_llm(cfg, run=run), coder.make_coder(cfg), run)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        raise UserError(
            f"write stopped: {str(e).rstrip('.')}. Finished steps are saved; "
            "run the same command again to continue."
        ) from e
    print(f"title: {report.final.title}")
    for r in report.rounds:
        exps = ", ".join(e.request.name for e in r.experiments) or "none"
        print(f"review {r.n}: {r.review.score}/10 (in-loop reviewer); rebuttal experiments: {exps}")
    print(f"final review: {report.final_review.score}/10 (independent reviewer)")
    if report.attributed is False:
        print("note: ablation found the gain is not attributable to the proposed mechanism")
    print(f"\npaper:   {run.root / 'paper' / 'paper.md'}")
    print(f"reviews: {run.root / 'paper' / 'reviews.md'}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_meta(args: argparse.Namespace) -> int:
    import anthropic

    from . import coder, llm
    from .stages.meta import run_meta
    from .stages.write import load_paper

    run = _open_run(args.run_dir)
    cfg, problem = run.config(), run.problem()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        report = run_meta(llm.make_llm(cfg, run=run), coder.make_coder(cfg), run)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        raise UserError(
            f"meta stopped: {str(e).rstrip('.')}. Finished steps are saved; "
            "run the same command again to continue."
        ) from e
    metric = problem.primary_metric.name
    for r in report.rounds:
        paper = load_paper(run, r.version.paper)
        score = paper.final_review.score if paper and paper.final_review else None
        print(f"round {r.n}: {r.version.paper} ({r.version.method.title}), final review {score}/10")
        if r.review:
            why = " ".join(r.review.critique.split())
            print(f"    meta-review: {r.review.decision.upper()}. {why[:400]}{'…' if len(why) > 400 else ''}")
        if r.revision:
            rev = r.revision
            got = problem.value(rev.measurement.results) if rev.measurement else None
            ref = problem.value(rev.reference.results) if rev.reference else None
            print(f"    revised: {rev.idea.title}: {metric} {got} vs {ref} re-run, "
                  f"{'kept' if rev.kept else 'not kept'}")
    print(f"\nresult: {report.final.paper} {'accepted' if report.accepted else 'not accepted'} by the meta-reviewer")
    print(f"method: {report.final.method.title}\ncode:   {report.final.method.workspace}")
    print(f"paper:  {run.root / 'final' / 'paper.md'}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    import anthropic

    from . import llm
    from .stages.audit import run_audit

    run = _open_run(args.run_dir)
    cfg = run.config()
    if args.backend:
        cfg.llm_backend = args.backend
    try:
        report = run_audit(llm.make_llm(cfg, run=run), run)
    except (llm.BackendError, llm.AgentRefused, anthropic.AnthropicError, RuntimeError) as e:
        raise UserError(
            f"audit stopped: {str(e).rstrip('.')}. Finished checks are saved; "
            "run the same command again to continue."
        ) from e
    print(f"paper audited: {report.paper}")
    print(f"1. score:      {'pass' if report.score.ok else 'FAIL'} ({report.score.detail})")
    print(f"2. spec:       {'pass' if not report.spec.violations else 'FAIL'} "
          f"({len(report.spec.violations)} violation(s))")
    for r in report.rounds:
        unverified = sum(not x.found for x in r.refs)
        print(f"audit {r.n}: {len(r.claims.issues)} unbacked claim(s), "
              f"{unverified} of {len(r.refs)} reference(s) unverified, {len(r.method.mismatches)} method-code mismatch(es)")
    out = run.root / "verified"
    if report.passed:
        print(f"\nPASSED. paper: {out / 'paper.md'}")
    else:
        print(f"\nFAILED; no paper released. {report.reason[:600]}")
    print(f"report: {out / 'audit.md'}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    run = _open_run(args.run_dir)
    print(f"run:       {run.root}")
    print(f"problem:   {run.problem().name}")
    arts = sorted(p.stem for p in run.artifacts.glob("*.json"))
    print(f"artifacts: {', '.join(arts) or '(none)'}")
    if run.has("traces"):
        decisions = [t["decision"] for t in run.load("traces")]
        print(f"evaluated: {len(decisions)} idea(s), {decisions.count('good')} good")
    if run.has("selection"):
        best = run.load("selection")["best"]
        print(f"best:      {best['title'] + ' (' + str(best['value']) + ')' if best else '(none)'}")
    if run.has("ablation"):
        rep = run.load("ablation")
        print(f"ablation:  {rep['verdict'] if rep['done'] else 'in progress'}")
    if run.has("paper"):
        rep = run.load("paper")
        final = rep.get("final_review")
        print(f"paper:     {'final review ' + str(final['score']) + '/10' if rep['done'] and final else 'in progress'}")
    if run.has("meta"):
        rep = run.load("meta")
        state = (f"{rep['final']['paper']}, {'accepted' if rep['accepted'] else 'not accepted'}"
                 if rep["done"] else "in progress")
        print(f"meta:      {state}")
    if run.has("audit"):
        rep = run.load("audit")
        print(f"audit:     {('PASSED' if rep['passed'] else 'FAILED') if rep['done'] else 'in progress'}")
    print(f"spend:     ${run.spend_usd():.2f} of ${run.config().budgets.run_budget_usd:.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scietwo")
    p.add_argument("--debug", action="store_true", help="show the full traceback on an error")
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="create a run from a problem file")
    n.add_argument("problem", type=Path)
    n.add_argument("--config", type=Path, default=None)
    n.set_defaults(func=cmd_new)
    s = sub.add_parser("seeds", help="find limitations and seed ideas")
    s.add_argument("run_dir", type=Path)
    s.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend")
    s.add_argument("--fresh", action="store_true",
                   help="discard saved limitations and ideas instead of continuing from them")
    s.set_defaults(func=cmd_seeds)
    e = sub.add_parser("evaluate", help="implement and measure seed ideas with the coding agent")
    e.add_argument("run_dir", type=Path)
    which = e.add_mutually_exclusive_group()
    which.add_argument("--count", type=int, default=1,
                       help="how many not-yet-evaluated ideas to take, most novel first (default 1)")
    which.add_argument("--idea", type=int, default=None,
                       help="evaluate this one idea, by its position in the `seeds` list")
    e.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend (critics only; the coder is always Claude Code)")
    e.set_defaults(func=cmd_evaluate)
    v = sub.add_parser("evolve", help="rounds of one seed and one evolved idea, then pick the best")
    v.add_argument("run_dir", type=Path)
    v.add_argument("--rounds", type=int, default=None,
                   help="work on at most this many rounds now (default: until the run's limits are reached)")
    v.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend (the coder is always Claude Code)")
    v.set_defaults(func=cmd_evolve)
    a = sub.add_parser("ablate", help="check that the best method's gain comes from its idea")
    a.add_argument("run_dir", type=Path)
    a.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend (the coder is always Claude Code)")
    a.set_defaults(func=cmd_ablate)
    w = sub.add_parser("write", help="draft the paper, review it, run rebuttal experiments, revise")
    w.add_argument("run_dir", type=Path)
    w.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend (the coder is always Claude Code)")
    w.set_defaults(func=cmd_write)
    mt = sub.add_parser("meta", help="meta-review the paper; refine the method from it at most once")
    mt.add_argument("run_dir", type=Path)
    mt.add_argument("--backend", choices=["claude-code", "api"], default=None,
                    help="override the run config's llm_backend (the coder is always Claude Code)")
    mt.set_defaults(func=cmd_meta)
    au = sub.add_parser("audit", help="integrity audit of the final paper; release it only if it passes")
    au.add_argument("run_dir", type=Path)
    au.add_argument("--backend", choices=["claude-code", "api"], default=None,
                    help="override the run config's llm_backend")
    au.set_defaults(func=cmd_audit)
    sh = sub.add_parser("show", help="summarise a run")
    sh.add_argument("run_dir", type=Path)
    sh.set_defaults(func=cmd_show)
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except UserError as e:
        if args.debug:
            raise
        print(f"scietwo: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
