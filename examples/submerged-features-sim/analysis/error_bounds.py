"""How sure are we that the gated protocol makes no wrong verdicts? Run it on fresh sites.

    python examples/submerged-features-sim/analysis/error_bounds.py [--cycles 100]

The protocol's verdict rule was chosen and its gate added while looking at the 64 benchmark sites
(seeds 7000 + 11i). "No wrong verdict on 64 sites" is a weak claim on its own: with 0 errors in
n trials the 95% upper bound on the error rate is about 3/n (the rule of three), and only 16 of
the 64 are truly ancient. So the bound on wrongly refuting a real ancient site is about 17%.

This script reruns the gated solver, unchanged, on `--cycles` blocks of 16 fresh scenarios
(seeds 900000 + i, never used in the loop or in writing the gate). It reports each rate with an
exact (Clopper-Pearson) 95% interval, overall and by hidden origin, and writes
error-bounds.json next to this file. The benchmark in the repo is not changed.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SIM_DIR = HERE.parent
WINNER = SIM_DIR / "runs/20261215-145916-loop/work/idea-leave-one-family-out-verdicts-commit-onl/solver.py"

RUNNER = r"""
import json, sys
import bench, sim
cycles = int(sys.argv[1])
rows = []
for i in range(16 * cycles):
    sc = sim.Scenario(900000 + i, bench.CYCLE[i % 16])
    r = bench.run_one(sc)
    rows.append({k: r[k] for k in ("origin", "truth", "verdict", "ok", "cost", "correct", "wrong")})
json.dump(rows, open("rows.json", "w"))
"""


def beta_ppf(q: float, a: float, b: float) -> float:
    """Inverse regularized incomplete beta by bisection (no scipy needed)."""
    def cdf(x: float) -> float:
        # continued fraction (Numerical Recipes betacf)
        if x <= 0:
            return 0.0
        if x >= 1:
            return 1.0
        lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        front = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
        if x < (a + 1) / (a + b + 2):
            return front * _cf(x, a, b) / a
        return 1 - front * _cf(1 - x, b, a) / b
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if cdf(mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _cf(x: float, a: float, b: float) -> float:
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        for num in (m * (b - m) * x / ((a + m2 - 1) * (a + m2)),
                    -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))):
            d = 1 + num * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + num / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return h


def clopper_pearson(k: int, n: int) -> tuple[float, float]:
    lo = 0.0 if k == 0 else beta_ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta_ppf(0.975, k + 1, n - k)
    return lo, hi


def rate(k: int, n: int) -> dict:
    lo, hi = clopper_pearson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4), "ci95": [round(lo, 4), round(hi, 4)]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=100)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        for f in ("sim.py", "bench.py"):
            shutil.copy(SIM_DIR / f, d / f)
        shutil.copy(HERE / "gated_solver.py", d / "solver.py")
        shutil.copy(WINNER, d / "winner_solver.py")
        subprocess.run([sys.executable, "-c", RUNNER, str(args.cycles)], cwd=d, check=True)
        rows = json.loads((d / "rows.json").read_text())

    anc = [r for r in rows if r["truth"] == "ancient_built"]
    rest = [r for r in rows if r["truth"] != "ancient_built"]
    out = {
        "seeds": f"900000..{900000 + len(rows) - 1}",
        "n": len(rows),
        "wrong": rate(sum(r["wrong"] for r in rows), len(rows)),
        "correct": rate(sum(r["correct"] for r in rows), len(rows)),
        "undetermined": rate(sum(r["ok"] and r["verdict"] == "undetermined" for r in rows), len(rows)),
        "false_refute_of_ancient": rate(
            sum((not r["ok"]) or r["verdict"] in ("recent_built", "natural") for r in anc), len(anc)),
        "false_uphold_of_non_ancient": rate(
            sum((not r["ok"]) or r["verdict"] == "ancient_built" for r in rest), len(rest)),
        "ancient_upheld": rate(sum(r["correct"] for r in anc), len(anc)),
        "mean_cost_usd": round(sum(r["cost"] for r in rows) / len(rows)),
        "by_origin": {},
    }
    for o in sorted({r["origin"] for r in rows}):
        rs = [r for r in rows if r["origin"] == o]
        verdicts: dict[str, int] = {}
        for r in rs:
            verdicts[str(r["verdict"])] = verdicts.get(str(r["verdict"]), 0) + 1
        out["by_origin"][o] = {"n": len(rs), "wrong": rate(sum(r["wrong"] for r in rs), len(rs)),
                               "verdicts": verdicts}
    (HERE / "error-bounds.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
