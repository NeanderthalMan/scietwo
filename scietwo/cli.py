"""scietwo command line.

    scietwo new <problem.yaml> [--config cfg.yaml]   create a run directory
    scietwo seeds <run_dir>                          limitations + seed ideas (Section 3.1)
    scietwo show <run_dir>                           stages done, artifacts, spend
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Config
from .problem import Problem
from .state import Run


def cmd_new(args: argparse.Namespace) -> int:
    cfg = Config.load(args.config)
    problem = Problem.load(args.problem)
    if not problem.baseline_dir.is_dir():
        print(f"baseline_dir not found: {problem.baseline_dir}", file=sys.stderr)
        return 2
    run = Run.create(cfg, problem)
    print(run.root)
    return 0


def cmd_seeds(args: argparse.Namespace) -> int:
    from .llm import make_llm
    from .stages.seeds import run_seed_stage

    run = Run(args.run_dir)
    cfg = run.config()
    if args.backend:
        cfg.llm_backend = args.backend
    llm = make_llm(cfg, run=run)
    seeds = run_seed_stage(llm, run)
    for i, s in enumerate(seeds, 1):
        print(f"{i:2}. [{s.novelty.score:4.1f}] {s.idea.title}")
    print(f"\nspend so far: ${run.spend_usd():.2f}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    run = Run(args.run_dir)
    print(f"run:       {run.root}")
    print(f"problem:   {run.problem().name}")
    arts = sorted(p.stem for p in run.artifacts.glob("*.json"))
    print(f"artifacts: {', '.join(arts) or '(none)'}")
    print(f"spend:     ${run.spend_usd():.2f} of ${run.config().budgets.run_budget_usd:.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="scietwo")
    sub = p.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="create a run from a problem file")
    n.add_argument("problem", type=Path)
    n.add_argument("--config", type=Path, default=None)
    n.set_defaults(func=cmd_new)
    s = sub.add_parser("seeds", help="find limitations and seed ideas")
    s.add_argument("run_dir", type=Path)
    s.add_argument("--backend", choices=["claude-code", "api"], default=None,
                   help="override the run config's llm_backend")
    s.set_defaults(func=cmd_seeds)
    sh = sub.add_parser("show", help="summarise a run")
    sh.add_argument("run_dir", type=Path)
    sh.set_defaults(func=cmd_show)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
