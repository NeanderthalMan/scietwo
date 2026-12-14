"""Large-sample calibration of the screen-then-confirm solver (reviewer: large-null-calibration).

    python calib.py [--n-null 1000] [--n-effect 1000] [--out calib_results.json]

Draws fresh scenarios from sim.Scenario with seeds disjoint from bench.py (bench uses 1000-1011
and 5000-5329; here 7_000_000 + i for nulls and 8_000_000 + i for effects) and runs three
experimenter configurations on each, in-process, with the same lab-limit checks bench.run_one
applies (budget, days, check_setup/check_epoch; a violation or exception is a failure, counted
as a claim on a null and a miss on an effect):

  selected     solver.Experimenter unchanged (screen a1=0.05 -> placebo veto -> confirm a2=0.05)
  no_veto      same, placebo veto disabled
  screen_only  stage 1 only at alpha=0.01 (no veto, no confirmation): the plain telegraph test

The experimenter sees only instrument data, as in bench; this script (the harness side) reads the
hidden scenario parameters only to score and to break power down by threshold / duty / amplitude.

Reported per configuration: FPR with a Clopper-Pearson 95% CI, power (bench definition: claim and
>= 24 h treated-in-H2 above trigger), decisive_score, failures, cost/days; on nulls the
distribution of the final stage-1 max-over-rungs p1, of p2 (for nulls reaching stage 2), of the
placebo p-values, KS distance of p1 / p2 from Uniform(0,1) over the run-to-completion values, the
mean of the per-block excess z (W) and of standardised z; on effects power by p_star bin, duty bin,
amplitude bin, and the reason for each miss (never triggered / no flag / vetoed / p2 fail /
inconsistent / unfunded).
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing as mp
import re
import statistics
import time

import sim
import solver

NULL_SEED0 = 7_000_000
EFFECT_SEED0 = 8_000_000


# ------------------------------------------------------------------ configurations
class NoVeto(solver.Experimenter):
    def _vetoed(self, r, bA):
        super()._vetoed(r, bA)      # still log the placebo p-values for the record
        return False


class ScreenOnly(solver.Experimenter):
    ALPHA = 0.01

    def _end_rung(self):
        yA, bA, sig_s, groups = self._screen_stats()
        ok = [i for i, r in enumerate(self.rungs) if groups[i][0]]
        p1, arg = self._perm_p(groups, ok)
        self.log.append(f"rung {self.cur_rung} P={self.rungs[self.cur_rung]['p']} p1={p1:.4f} "
                        f"arg={arg}")
        if arg >= 0 and p1 < self.ALPHA and statistics.mean(b["zp"] for b in bA[arg]) > 0:
            zs = [b["zp"] for b in bA[arg]]
            se = statistics.stdev(zs) / math.sqrt(len(zs)) if len(zs) > 1 else 0.0
            self.result = {"claim": True, "excess_w": statistics.mean(zs), "sigma_w": se}
            self.phase = "done"
            self.queue = []
            return
        self._start_next_rung()


CONFIGS = {"selected": solver.Experimenter, "no_veto": NoVeto, "screen_only": ScreenOnly}


# ------------------------------------------------------------------ one scenario
def run_one(job):
    cfg, seed, effect = job
    sc = sim.Scenario(seed, effect=effect)
    exp = None
    lab = None
    triggered_h = 0.0
    try:
        exp = CONFIGS[cfg](sim.info())
        setup = sim.check_setup(exp.setup())
        lab = sim.Lab(sc, setup)
        data = None
        while True:
            ep = exp.next_epoch(data)
            if ep is None:
                break
            ep = sim.check_epoch(json.loads(json.dumps(ep)), setup)
            data = lab.run_epoch(ep)
            data = json.loads(json.dumps(data))
            for c in "AB":
                st = ep[c]
                if (st["wire"].startswith("treated") and st["gas"] == "H2"
                        and st["power_w"] >= sc.p_star_w):
                    triggered_h += ep["hours"]
            if lab.cost > sim.BUDGET_USD or lab.t_h > sim.MAX_DAYS * 24 + 1e-6:
                raise ValueError("over budget or time")
        res = exp.conclude()
        claim, excess = bool(res["claim"]), float(res["excess_w"])
        ok = True
    except Exception as e:  # noqa: BLE001
        claim, excess, ok = not effect, 0.0, False
        print(f"FAILURE {cfg} seed={seed}: {e!r}", flush=True)
    row = {"cfg": cfg, "seed": seed, "effect": effect, "ok": ok, "claim": claim,
           "excess_w": excess, "effect_w": sc.effect_w, "p_star_w": sc.p_star_w,
           "duty": sc.duty, "on_mean_h": sc.on_mean_h, "target_w": sc.effect_w * sc.duty,
           "visible": effect and triggered_h >= 24, "triggered_h": triggered_h,
           "cost": lab.cost if lab else 0.0, "days": lab.t_h / 24 if lab else 0.0}
    row.update(diagnostics(exp) if exp is not None else {})
    return row


def diagnostics(exp) -> dict:
    log = exp.log
    p1s = [float(m.group(1)) for s in log for m in [re.search(r" p1=([0-9.]+)", s)] if m]
    p2s = [float(m.group(1)) for s in log for m in [re.search(r"confirm p2=([0-9.]+)", s)] if m]
    plac = [(float(m.group(1)), float(m.group(2))) for s in log
            for m in [re.search(r"control p=([0-9.]+), low-only p=([0-9.]+)", s)] if m]
    flagged = any(" p1=" in s and float(re.search(r" p1=([0-9.]+)", s).group(1)) < solver.ALPHA1
                  for s in log)
    # stage-1 block excesses (all screen rungs, as run) for mean-of-z on nulls
    zs, ts = [], []
    try:
        stage1 = [i for i, r in enumerate(exp.rungs) if r.get("stage", 1) == 1]
        if stage1 and exp.epochs:
            yA = exp._y("A")
            bA = exp._blocks("A", yA, set(range(len(exp.rungs))))
            sig_s = exp._sig_s(bA)
            for r in stage1:
                for b in bA.get(r, []):
                    zs.append(b["zp"])
                    ts.append(b["zp"] / exp._sig_z(b, sig_s))
    except Exception:  # noqa: BLE001
        pass
    vetoes = sum(s.startswith("veto rung") for s in log)
    reached_confirm = exp.confirm is not None
    unfunded = any("unfunded" in s or "too short" in s for s in log)
    return {"p1_final": p1s[-1] if p1s else None, "p1_min": min(p1s) if p1s else None,
            "p1_all": p1s, "p2": p2s[-1] if p2s else None, "placebo": plac,
            "flagged": flagged, "vetoes": vetoes, "reached_confirm": reached_confirm,
            "unfunded": unfunded, "z_mean": statistics.mean(zs) if zs else None,
            "t_mean": statistics.mean(ts) if ts else None, "n_blocks1": len(zs),
            "z_all": zs, "t_all": ts}


# ------------------------------------------------------------------ statistics
def _betainc_cf(a, b, x):
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c; c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))
        d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c; c = c if abs(c) > tiny else tiny
        dl = d * c
        h *= dl
        if abs(dl - 1) < 1e-12:
            break
    return h


def betainc(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betainc_cf(a, b, x) / a
    return 1 - math.exp(lb) * _betainc_cf(b, a, 1 - x) / b


def beta_ppf(q, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if betainc(a, b, mid) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else beta_ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta_ppf(1 - alpha / 2, k + 1, n - k)
    return [lo, hi]


def rate(k, n):
    return {"k": k, "n": n, "rate": k / n if n else None, "ci95": clopper_pearson(k, n)}


def ks_uniform(ps):
    ps = sorted(ps)
    n = len(ps)
    if not n:
        return None
    d = max(max((i + 1) / n - p, p - i / n) for i, p in enumerate(ps))
    # asymptotic Kolmogorov p-value
    lam = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * d
    pv = 2 * sum((-1) ** (j - 1) * math.exp(-2 * j * j * lam * lam) for j in range(1, 101))
    return {"n": n, "D": d, "p_value": min(max(pv, 0.0), 1.0)}


def quantiles(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    s = sorted(xs)
    q = lambda f: s[min(len(s) - 1, int(f * (len(s) - 1) + 0.5))]  # noqa: E731
    return {"n": len(s), "min": s[0], "q05": q(0.05), "q25": q(0.25), "median": q(0.5),
            "q75": q(0.75), "q95": q(0.95), "max": s[-1], "mean": statistics.mean(s)}


def hist(ps, edges=(0, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0000001)):
    ps = [p for p in ps if p is not None]
    return {f"[{edges[i]:g},{min(edges[i + 1], 1):g})": sum(edges[i] <= p < edges[i + 1] for p in ps)
            for i in range(len(edges) - 1)}


def mean_se(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return {"n": len(xs), "mean": xs[0] if xs else None, "se": None}
    m = statistics.mean(xs)
    se = statistics.stdev(xs) / math.sqrt(len(xs))
    return {"n": len(xs), "mean": m, "se": se, "t": m / se if se > 0 else None}


def breakdown(eff, key, edges):
    out = {}
    for lo, hi in zip(edges, edges[1:]):
        rows = [r for r in eff if lo <= r[key] < hi]
        k = sum(r["claim"] and r["visible"] for r in rows)
        out[f"{key}[{lo:g},{hi:g})"] = {**rate(k, len(rows)),
                                         "visible": sum(r["visible"] for r in rows)}
    return out


def miss_reason(r):
    if r["claim"] and r["visible"]:
        return "claimed"
    if r["claim"]:
        return "claimed_but_not_visible"
    if not r["ok"]:
        return "failure"
    if not r["visible"]:
        return "never_triggered_24h"
    if r.get("unfunded"):
        return "confirm_unfunded"
    if r.get("reached_confirm"):
        p2 = r.get("p2")
        if p2 is not None and p2 >= solver.ALPHA2:
            return "confirm_p2_fail"
        return "confirm_inconsistent_or_sign"
    if r.get("vetoes"):
        return "vetoed_no_other_flag"
    return "no_stage1_flag"


def summarise(rows):
    null = [r for r in rows if not r["effect"]]
    eff = [r for r in rows if r["effect"]]
    fp = sum(r["claim"] for r in null)
    pw = sum(r["claim"] and r["visible"] for r in eff)
    errs = [abs(r["excess_w"] - r["target_w"]) / r["target_w"]
            for r in eff if r["claim"] and r["visible"] and r["ok"]]
    reasons = {}
    for r in eff:
        k = miss_reason(r)
        reasons[k] = reasons.get(k, 0) + 1
    nz = [z for r in null for z in r["z_all"]]
    nt = [t for r in null for t in r["t_all"]]
    p1_final = [r["p1_final"] for r in null if r["p1_final"] is not None]
    p2n = [r["p2"] for r in null if r["p2"] is not None]
    plc = [p for r in null for p in r["placebo"]]
    return {
        "n_null": len(null), "n_effect": len(eff),
        "false_positive": rate(fp, len(null)),
        "power": rate(pw, len(eff)),
        "power_given_visible": rate(pw, sum(r["visible"] for r in eff)),
        "decisive_score": pw / len(eff) - 5 * fp / len(null),
        "magnitude_error_median": statistics.median(errs) if errs else None,
        "failures": sum(not r["ok"] for r in rows),
        "mean_cost_usd": statistics.mean(r["cost"] for r in rows),
        "mean_days": statistics.mean(r["days"] for r in rows),
        "mean_cost_usd_null": statistics.mean(r["cost"] for r in null),
        "nulls": {
            "flagged_stage1": rate(sum(r["flagged"] for r in null), len(null)),
            "vetoed": rate(sum(r["vetoes"] > 0 for r in null), len(null)),
            "reached_confirm": rate(sum(r["reached_confirm"] for r in null), len(null)),
            "p1_final_hist": hist(p1_final),
            "p1_final_quantiles": quantiles(p1_final),
            "p1_min_over_looks_hist": hist([r["p1_min"] for r in null]),
            "p1_final_ks_uniform_note": "p1_final is the last max-over-rungs p after early stops "
                                        "and sequential looks; not expected exactly uniform",
            "p1_final_ks_uniform": ks_uniform(p1_final),
            "p2_hist": hist(p2n), "p2_quantiles": quantiles(p2n),
            "p2_ks_uniform": ks_uniform(p2n),
            "p2_below_alpha2": rate(sum(p < solver.ALPHA2 for p in p2n), len(p2n)),
            "placebo_control_p_hist": hist([a for a, _ in plc]),
            "placebo_lowonly_p_hist": hist([b for _, b in plc]),
            "z_block_w_pooled": mean_se(nz),
            "z_block_std_pooled": {**mean_se(nt),
                                   "sd": statistics.stdev(nt) if len(nt) > 1 else None},
            "z_scenario_mean_w": mean_se([r["z_mean"] for r in null]),
            "z_scenario_mean_std": mean_se([r["t_mean"] for r in null]),
            "mean_blocks_stage1": statistics.mean(r["n_blocks1"] for r in null),
        },
        "effects": {
            "visible": rate(sum(r["visible"] for r in eff), len(eff)),
            "outcome": reasons,
            "by_p_star_w": breakdown(eff, "p_star_w", [32, 40, 48, 54, 59, 60]),
            "by_duty": breakdown(eff, "duty", [0.4, 0.55, 0.7, 0.85, 1.0001]),
            "by_effect_w": breakdown(eff, "effect_w", [0.3, 0.6, 1.0, 1.7, 3.0001]),
            "by_on_mean_h": breakdown(eff, "on_mean_h", [12, 30, 50, 72.0001]),
            "by_target_w": breakdown(eff, "target_w", [0, 0.3, 0.6, 1.2, 3.0001]),
            "flagged_stage1": rate(sum(r["flagged"] for r in eff), len(eff)),
            "vetoed_any": rate(sum(r["vetoes"] > 0 for r in eff), len(eff)),
            "reached_confirm": rate(sum(r["reached_confirm"] for r in eff), len(eff)),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-null", type=int, default=1000)
    ap.add_argument("--n-effect", type=int, default=1000)
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--out", default="calib_results.json")
    ap.add_argument("--workers", type=int, default=0)
    a = ap.parse_args()
    cfgs = a.configs.split(",")
    jobs = [(c, NULL_SEED0 + i, False) for c in cfgs for i in range(a.n_null)]
    jobs += [(c, EFFECT_SEED0 + i, True) for c in cfgs for i in range(a.n_effect)]
    t0 = time.time()
    with mp.Pool(a.workers or mp.cpu_count()) as pool:
        rows = pool.map(run_one, jobs, chunksize=4)
    out = {"design": {"n_null": a.n_null, "n_effect": a.n_effect,
                      "null_seeds": [NULL_SEED0, NULL_SEED0 + a.n_null - 1],
                      "effect_seeds": [EFFECT_SEED0, EFFECT_SEED0 + a.n_effect - 1],
                      "alpha1": solver.ALPHA1, "alpha2": solver.ALPHA2,
                      "alpha_veto": solver.ALPHA_VETO, "screen_only_alpha": ScreenOnly.ALPHA,
                      "runtime_s": None},
           "configs": {}}
    for c in cfgs:
        out["configs"][c] = summarise([r for r in rows if r["cfg"] == c])
    # nulls that the selected method falsely claimed, for inspection
    out["selected_false_positive_seeds"] = [r["seed"] for r in rows
                                            if r["cfg"] == cfgs[0] and not r["effect"] and r["claim"]]
    out["design"]["runtime_s"] = round(time.time() - t0, 1)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=2)
    brief = {c: {k: out["configs"][c][k] for k in ("decisive_score", "failures")}
             | {"fpr": out["configs"][c]["false_positive"]["rate"],
                "fpr_ci": out["configs"][c]["false_positive"]["ci95"],
                "power": out["configs"][c]["power"]["rate"]} for c in cfgs}
    print(json.dumps(brief, indent=1))


if __name__ == "__main__":
    main()
