"""Reviewer experiment: equipment-matched baseline.

Runs the unmodified harness (bench.py, sim.py, full 48-scenario set) on several experimenters,
each in its own scratch directory (_runs/<variant>/) holding copies of bench.py and sim.py and the
variant as solver.py, so this directory's bench.py, sim.py, solver.py and results.json are never
touched. Variants run in parallel.

  baseline_triac          MFMP baseline as shipped (triac, one meter)      -- reproduces -2.21
  baseline_dc_rms         MFMP protocol, DC drive + true-RMS 2nd meter, analysis on that meter
                          (PRIMARY: the reviewer's equipment-matched baseline)
  baseline_dc_rms_p1      same equipment, analysis on the DC drive's own meter (sensitivity)
  method                  the screen-then-confirm method (solver.py here), same equipment

Writes equipment_matched_results.json.

    python run_equipment_matched.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "_runs")
OUT = os.path.join(HERE, "equipment_matched_results.json")


def baseline_src(drive: str, second_meter: bool, meter: str) -> str:
    with open(os.path.join(HERE, "baseline_dc_solver.py")) as f:
        src = f.read()
    src = re.sub(r'^METER = .*$', f'METER = "{meter}"', src, count=1, flags=re.M)
    src = re.sub(r'^SECOND_METER = .*$', f'SECOND_METER = {second_meter}', src, count=1, flags=re.M)
    src = re.sub(r'^DRIVE = .*$', f'DRIVE = "{drive}"', src, count=1, flags=re.M)
    return src


def method_src() -> str:
    with open(os.path.join(HERE, "solver.py")) as f:
        return f.read()


VARIANTS = {
    "baseline_triac": lambda: baseline_src("triac", False, "p1"),
    "baseline_dc_rms": lambda: baseline_src("dc", True, "p2"),
    "baseline_dc_rms_p1": lambda: baseline_src("dc", True, "p1"),
    "method": method_src,
}


def launch(name: str, src: str) -> tuple[subprocess.Popen, str, float]:
    d = os.path.join(RUNS, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for f in ("bench.py", "sim.py"):
        shutil.copy(os.path.join(HERE, f), d)
    with open(os.path.join(d, "solver.py"), "w") as f:
        f.write(src)
    args = [sys.executable, "bench.py"] + (["--subset"] if "--subset" in sys.argv else [])
    p = subprocess.Popen(args, cwd=d, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return p, d, time.time()


def main() -> None:
    procs = {n: launch(n, mk()) for n, mk in VARIANTS.items()}
    res: dict = {}
    for n, (p, d, t0) in procs.items():
        _, err = p.communicate()
        if p.returncode != 0:
            res[n] = {"error": err[-2000:]}
            continue
        with open(os.path.join(d, "results.json")) as f:
            res[n] = json.load(f)
        res[n]["wall_s"] = round(time.time() - t0, 1)

    out = {
        "experiment": "equipment-matched-baseline",
        "benchmark": "subset (12)" if "--subset" in sys.argv else "full (48 scenarios)",
        "primary_variant": "baseline_dc_rms",
        "variants": res,
    }
    # Headline numbers for the primary variant, flattened.
    prim = res.get("baseline_dc_rms", {})
    for k in ("decisive_score", "power", "false_positive_rate", "magnitude_error",
              "mean_cost_usd", "mean_days", "failures"):
        out[k] = prim.get(k)
    # Decomposition of the baseline -> method gain into equipment vs design.
    try:
        b, e, m = (res[v]["decisive_score"] for v in ("baseline_triac", "baseline_dc_rms", "method"))
        out["decomposition"] = {
            "baseline_triac_score": b,
            "equipment_matched_baseline_score": e,
            "method_score": m,
            "gain_from_equipment": e - b,
            "gain_from_design": m - e,
            "total_gain": m - b,
            "cost_delta_method_minus_equipment_matched_usd":
                res["method"]["mean_cost_usd"] - res["baseline_dc_rms"]["mean_cost_usd"],
        }
    except (KeyError, TypeError):
        pass
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
