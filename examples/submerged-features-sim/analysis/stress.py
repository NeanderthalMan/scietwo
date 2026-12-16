"""Misspecification stress test for the claims protocol: perturb the model in copies of sim.py.

    python examples/submerged-features-sim/analysis/stress.py

Runs the baseline, the loop's selected solver and the gated solver (analysis/gated_solver.py) on
the full benchmark under each variant, in temporary directories. The benchmark in the repo is not
changed. Every solver was written against the unperturbed numbers in NOTES.md, so a variant shows
how each degrades when the field differs from what it assumed. Takes several minutes.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SIM_DIR = HERE.parent
WINNER = SIM_DIR / "runs/20261215-145916-loop/work/idea-leave-one-family-out-verdicts-commit-onl/solver.py"
SOLVERS = {
    "baseline": {"solver.py": SIM_DIR / "solver.py"},
    "selected": {"solver.py": WINNER},
    "gated": {"solver.py": HERE / "gated_solver.py", "winner_solver.py": WINNER},
}
VARIANTS = {
    "as built": [],
    "age windows wider": [("r.uniform(1700, 2200)", "r.uniform(1500, 2600)"),
                          ("r.uniform(60, 450)", "r.uniform(40, 600)"),
                          ('"storm": r.uniform(15, 120)', '"storm": r.uniform(10, 200)')],
    "sand cover 15%": [("buried = self.r.random() < 0.08", "buried = self.r.random() < 0.15")],
    "lab finds concretions 75%": [('"authigenic_concretion" if r.random() < 0.9',
                                   '"authigenic_concretion" if r.random() < 0.75')],
    "fewer finds, more strays": [('(0.45, "prehistoric")', '(0.3, "prehistoric")'),
                                 ("elif sc.origin not in BUILT and r.random() < 0.25:",
                                  "elif sc.origin not in BUILT and r.random() < 0.4:")],
    "more cementing of placed blocks": [('{"ancient": r.uniform(0.05, 0.4)', '{"ancient": r.uniform(0.05, 0.6)')],
    "pedestal distortion sd 0.6": [("self.ped_distort = math.exp(r.gauss(0, 0.35))",
                                    "self.ped_distort = math.exp(r.gauss(0, 0.6))")],
}
VARIANTS["all of the above"] = [p for v in list(VARIANTS.values()) for p in v]
KEYS = ("verdict_score", "correct_rate", "wrong_rate", "false_uphold_rate", "false_refute_rate",
        "undetermined_rate", "mean_cost_usd")


def main() -> None:
    base = (SIM_DIR / "sim.py").read_text()
    out = {}
    for name, subs in VARIANTS.items():
        src = base
        for a, b in subs:
            assert a in src, f"{name}: pattern not found: {a}"
            src = src.replace(a, b)
        out[name] = {}
        for sname, files in SOLVERS.items():
            with tempfile.TemporaryDirectory() as d:
                d = pathlib.Path(d)
                (d / "sim.py").write_text(src)
                shutil.copy(SIM_DIR / "bench.py", d / "bench.py")
                for dst, srcf in files.items():
                    shutil.copy(srcf, d / dst)
                subprocess.run([sys.executable, "bench.py"], cwd=d, check=True, capture_output=True)
                r = json.loads((d / "results.json").read_text())
            out[name][sname] = {k: round(r[k], 3) for k in KEYS}
            print(f"{name:32} {sname:9} " + "  ".join(f"{k} {out[name][sname][k]}" for k in KEYS),
                  flush=True)
    (HERE / "stress-results.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
