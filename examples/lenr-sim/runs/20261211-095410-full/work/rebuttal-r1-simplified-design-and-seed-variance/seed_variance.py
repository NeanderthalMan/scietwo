"""Seed-variance study of the selected design, its two single-component ablations and the
combined simplification, on the full 48-scenario benchmark (24 effect + 24 null).

    python seed_variance.py [--seeds 10] [--out seed_variance_results.json]

Variants (solver.py reads LENR_VARIANT; LENR_SEED sets its private design-label and
permutation RNGs, nothing in sim.py):
    selected    switching-LLR statistic + placebo veto (the paper's design)
    no_veto     switching-LLR, no placebo veto
    mean_stat   one-sided mean statistic + placebo veto
    simplified  one-sided mean statistic, no placebo veto (the recommended-but-unmeasured design)

Uses bench.scenarios() and bench.run_one() unchanged (each scenario still runs the
experimenter in its own process); metrics are aggregated with exactly bench.main()'s formulas.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from concurrent.futures import ProcessPoolExecutor

import bench

VARIANTS = ("selected", "no_veto", "mean_stat", "simplified")
METRICS = ("decisive_score", "power", "false_positive_rate", "magnitude_error",
           "mean_cost_usd", "mean_days", "failures")


def aggregate(rows: list[dict]) -> dict:
    eff = [r for r in rows if r["effect"]]
    null = [r for r in rows if not r["effect"]]
    power = sum(r["claim"] and r["visible"] for r in eff) / len(eff)
    fpr = sum(r["claim"] for r in null) / len(null)
    errs = [abs(r["excess_w"] - r["target_w"]) / r["target_w"]
            for r in eff if r["claim"] and r["visible"] and r["ok"]]
    return {
        "decisive_score": power - bench.FP_WEIGHT * fpr,
        "power": power,
        "false_positive_rate": fpr,
        "magnitude_error": statistics.median(errs) if errs else None,
        "mean_cost_usd": statistics.mean(r["cost"] for r in rows),
        "mean_days": statistics.mean(r["days"] for r in rows),
        "failures": sum(not r["ok"] for r in rows),
        "n_effect_claimed": sum(r["claim"] and r["visible"] for r in eff),
        "n_null_claimed": sum(r["claim"] for r in null),
        "claims": [bool(r["claim"]) for r in rows],
    }


def run_job(job: tuple[str, str | None]) -> dict:
    variant, seed = job
    os.environ["LENR_VARIANT"] = variant
    if seed is None:
        os.environ.pop("LENR_SEED", None)
    else:
        os.environ["LENR_SEED"] = seed
    t0 = time.time()
    rows = [bench.run_one(sc) for sc in bench.scenarios(False)]
    out = aggregate(rows)
    out.update(variant=variant, seed=seed if seed is not None else "default",
               wall_s=round(time.time() - t0, 1))
    return out


def summarise(runs: list[dict]) -> dict:
    s = {"n_seeds": len(runs)}
    for m in METRICS:
        v = [r[m] for r in runs if r[m] is not None]
        if not v:
            s[m] = None
            continue
        s[m] = {"mean": statistics.mean(v), "min": min(v), "max": max(v),
                "sd": statistics.stdev(v) if len(v) > 1 else 0.0}
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--out", default="seed_variance_results.json")
    ap.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    args = ap.parse_args()
    seeds = [str(i) for i in range(1, args.seeds + 1)]
    jobs = [(v, s) for v in VARIANTS for s in seeds] + [(v, None) for v in VARIANTS]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        res = list(ex.map(run_job, jobs))
    by_v = {v: [r for r in res if r["variant"] == v and r["seed"] != "default"] for v in VARIANTS}
    default = {r["variant"]: {k: r[k] for k in METRICS + ("n_effect_claimed", "n_null_claimed")}
               for r in res if r["seed"] == "default"}
    # paired (same seed) differences against the selected design
    paired = {}
    for v in VARIANTS[1:]:
        d = [b["decisive_score"] - a["decisive_score"]
             for a, b in zip(by_v["selected"], by_v[v])]
        paired[v] = {"mean_diff_decisive_vs_selected": statistics.mean(d),
                     "min": min(d), "max": max(d),
                     "n_seeds_better": sum(x > 0 for x in d),
                     "n_seeds_worse": sum(x < 0 for x in d),
                     "n_seeds_tied": sum(x == 0 for x in d)}
    # scenario-level instability: in how many scenarios does the claim flip across seeds
    flips = {}
    for v in VARIANTS:
        cl = [r["claims"] for r in by_v[v]]
        flips[v] = sum(len(set(col)) > 1 for col in zip(*cl))
    out = {
        "benchmark": "full (48 scenarios: 24 effect, 24 null)",
        "seeds": seeds,
        "summary": {v: summarise(by_v[v]) for v in VARIANTS},
        "paired_vs_selected": paired,
        "scenarios_with_seed_dependent_claim": flips,
        "default_seed_runs": default,
        "per_seed": {v: [{k: r[k] for k in ("seed",) + METRICS
                          + ("n_effect_claimed", "n_null_claimed")} for r in by_v[v]]
                     for v in VARIANTS},
        "wall_s": round(time.time() - t0, 1),
    }
    with open(args.out, "w") as f:
        json.dump(out, f, indent=2)
    for v in VARIANTS:
        s = out["summary"][v]
        print(f"{v:11s} decisive {s['decisive_score']['mean']:+.3f} "
              f"[{s['decisive_score']['min']:+.3f},{s['decisive_score']['max']:+.3f}]  "
              f"power {s['power']['mean']:.3f} [{s['power']['min']:.3f},{s['power']['max']:.3f}]  "
              f"fpr {s['false_positive_rate']['mean']:.3f} [{s['false_positive_rate']['min']:.3f},"
              f"{s['false_positive_rate']['max']:.3f}]  cost ${s['mean_cost_usd']['mean']:.0f}  "
              f"failures max {s['failures']['max']}")
    print(f"wrote {args.out} in {out['wall_s']} s")


if __name__ == "__main__":
    main()
