"""scietwo command line.

    scietwo new <problem.yaml> [--config cfg.yaml]   create a run directory
    scietwo seeds <run_dir> [--fresh]                limitations + seed ideas (Section 3.1)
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


def cmd_show(args: argparse.Namespace) -> int:
    run = _open_run(args.run_dir)
    print(f"run:       {run.root}")
    print(f"problem:   {run.problem().name}")
    arts = sorted(p.stem for p in run.artifacts.glob("*.json"))
    print(f"artifacts: {', '.join(arts) or '(none)'}")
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
