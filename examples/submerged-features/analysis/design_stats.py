"""Design statistics for the Salmedina Shoal pre-registration (protocol.md). No site data: these are
operating characteristics of the decision rules, computed before anything is measured.

    python3 examples/submerged-features/analysis/design_stats.py

Needs numpy and scipy. Writes design-stats.json next to this file and prints a summary. Every
section is named after the protocol rule it checks; statistics.md explains each result.
Fixed seed, so the numbers are reproducible.
"""
from __future__ import annotations

import json
import math
import pathlib

import numpy as np
from scipy import stats

HERE = pathlib.Path(__file__).resolve().parent
RNG = np.random.default_rng(20261215)
YEARS = np.array([1946, 1957, 1977, 1984, 1997, 2004, 2008, 2011, 2014, 2017, 2020, 2023])
N_SIM = 200_000


# --- A. Step 1a: how many control features make "detection probability >= 0.9" trustworthy? ---
def controls_needed() -> dict:
    """Smallest number of controls n such that, with m of them missed, the one-sided 95%
    Clopper-Pearson lower bound on the detection rate is still >= 0.9."""
    out = {}
    for misses in (0, 1, 2, 3):
        n = misses + 1
        while stats.beta.ppf(0.05, n - misses, misses + 1) < 0.9:
            n += 1
        out[f"misses_{misses}"] = n
    # what the protocol's "10 controls, all seen" actually supports
    out["lower_bound_10_of_10"] = round(float(stats.beta.ppf(0.05, 10, 1)), 3)
    out["lower_bound_9_of_10"] = round(float(stats.beta.ppf(0.05, 9, 2)), 3)
    return out


# --- B. Step 1a: false-refutation rate of the ">20 to 1" likelihood rule for a wall that is old ---
def lr_rule_refutes(seen: np.ndarray, p: np.ndarray, s: float, threshold: float) -> np.ndarray:
    """protocol.md Step 1a, vectorised over rows. seen: (N, T) bool, p: (N, T) detection
    probabilities. Returns True where some 'built after image t' account beats 'predates every
    image' by more than `threshold`."""
    l_det = np.log((1 - s) * p)
    l_abs = np.log(s + (1 - s) * (1 - p))
    l_pre = np.where(seen, l_det, l_abs)  # per-image log-likelihood under "predates"
    # "built after t": images 0..t must be absences (log-lik 0), any detection there rules it out
    absent_prefix = np.cumprod(~seen, axis=1).astype(bool)
    # log LR(after t vs predates) = -sum_{i<=t} l_pre[i]
    log_lr = -np.cumsum(l_pre, axis=1)
    log_lr = np.where(absent_prefix, log_lr, -np.inf)
    return log_lr.max(axis=1) > math.log(threshold)


def burial_paths(n: int, s: float, mean_run_images: float) -> np.ndarray:
    """Sand cover over the 12 images as a two-state Markov chain with marginal rate s and mean
    run length `mean_run_images` (1/(1-s) is independence)."""
    stay = 1 - 1 / mean_run_images          # P(buried -> buried)
    enter = s * (1 - stay) / (1 - s)        # keeps the marginal at s
    b = np.empty((n, len(YEARS)), bool)
    b[:, 0] = RNG.random(n) < s
    for t in range(1, len(YEARS)):
        u = RNG.random(n)
        b[:, t] = np.where(b[:, t - 1], u < stay, u < enter)
    return b


def false_refutation_1a() -> dict:
    out = {}
    for depth, (lo, hi) in {"intertidal": (0.75, 0.98), "8 m": (0.2, 0.6)}.items():
        p = RNG.uniform(lo, hi, (N_SIM, len(YEARS)))
        rows = {}
        for s in (0.08, 0.15, 0.25):
            for run in (1 / (1 - s), 2.0, 3.0):
                buried = burial_paths(N_SIM, s, run)
                seen = (~buried) & (RNG.random(p.shape) < p)
                ref = lr_rule_refutes(seen, p, s, 20.0)
                key = f"s={s} run={'indep' if run < 1.5 else run}"
                rows[key] = round(float(ref.mean()), 4)
        # the rule when the analyst under-estimates sand cover (true 0.15, assumed 0.08)
        buried = burial_paths(N_SIM, 0.15, 2.0)
        seen = (~buried) & (RNG.random(p.shape) < p)
        rows["true s=0.15 run=2, analyst assumes s=0.08"] = round(float(lr_rule_refutes(seen, p, 0.08, 20.0).mean()), 4)
        # and the fix: s from the controls' own run structure, threshold raised to 100
        rows["s=0.15 run=2, threshold 100"] = round(float(lr_rule_refutes(seen, p, 0.15, 100.0).mean()), 4)
        out[depth] = rows
    return out


# --- C. Multiplicity: several walls, two refuting routes per wall ---
def multiplicity() -> dict:
    out = {}
    for alpha in (0.005, 0.01, 0.02):
        out[f"per-wall-per-route {alpha}"] = {
            f"{k} walls x 2 routes": round(1 - (1 - alpha) ** (2 * k), 3) for k in (1, 3, 5)}
    return out


# --- D. Step 1b: blocks share one equation bias, so the ">50% move" fraction is not binomial ---
def step_1b_fraction() -> dict:
    """12 'in place' blocks whose true critical velocity sits a little above the 1755 forcing.
    Compare P(>50% of blocks move) when the equation error is drawn per block (independent)
    against drawn once per site (shared, as Cox et al. 2020 imply: the equations are biased,
    not noisy). Same marginal error, sd 0.4 in log units."""
    n_blocks, sd = 12, 0.4
    margin = np.log(1.3)  # blocks' critical velocity 30% above the forcing, on the log scale
    jitter = RNG.normal(0, 0.15, (N_SIM, n_blocks))  # block-to-block spread (photogrammetry)
    indep = margin + jitter + RNG.normal(0, sd, (N_SIM, n_blocks))
    shared = margin + jitter + RNG.normal(0, sd, (N_SIM, 1))
    f_indep = (indep < 0).mean(axis=1)
    f_shared = (shared < 0).mean(axis=1)
    return {
        "P(>50% move), errors independent per block": round(float((f_indep > 0.5).mean()), 4),
        "P(>50% move), one shared equation error": round(float((f_shared > 0.5).mean()), 4),
        "sd of moved fraction, independent": round(float(f_indep.std()), 3),
        "sd of moved fraction, shared": round(float(f_shared.std()), 3),
        "note": "with a shared error the fraction is nearly all-or-nothing; a per-block binomial "
                "treatment understates how often the whole wall is called mobile by a biased equation",
    }


# --- E. Analyst agreement: how many items give a usable kappa / ICC bound? ---
def agreement_sample_size() -> dict:
    def kappa_n(po: float, pe: float, floor: float) -> int:
        k = (po - pe) / (1 - pe)
        n = 2
        while k - 1.645 * math.sqrt(po * (1 - po) / (n * (1 - pe) ** 2)) < floor:
            n += 1
        return n

    def icc_lower(icc: float, n: int, k: int = 2) -> float:
        # Shrout & Fleiss F-based one-sided 95% lower bound for ICC(1,1)-type agreement
        f_obs = (1 + (k - 1) * icc) / (1 - icc)
        f_crit = stats.f.ppf(0.95, n - 1, n * (k - 1))
        fl = f_obs / f_crit
        return (fl - 1) / (fl + k - 1)

    icc_n = next(n for n in range(5, 500) if icc_lower(0.9, n) >= 0.75)
    return {
        "kappa: items for lower bound >= 0.6 if observed agreement 90%, chance 50%": kappa_n(0.9, 0.5, 0.6),
        "kappa: items for lower bound >= 0.6 if observed agreement 85%, chance 50%": kappa_n(0.85, 0.5, 0.6),
        "ICC: blocks for lower bound >= 0.75 if observed ICC 0.9 (two analysts)": icc_n,
    }


# --- F. Step 2 identification parade: foils per rater for a useful d' ---
def parade_foils() -> dict:
    def se_dprime(d: float, n: int) -> float:
        h, f = stats.norm.cdf(d / 2), stats.norm.cdf(-d / 2)
        phi = stats.norm.pdf(d / 2)
        return math.sqrt(h * (1 - h) / (n * phi ** 2) + f * (1 - f) / (n * phi ** 2))

    out = {}
    for n in (6, 12, 24, 48):
        out[f"{n} built + {n} natural foils: SE of one rater's d' at d'=1"] = round(se_dprime(1.0, n), 2)
        out[f"{n} + {n}, six raters pooled: SE of mean d'"] = round(se_dprime(1.0, n) / math.sqrt(6), 2)
    return out


# --- G. What an "ancient_built" verdict is worth at a realistic prior (stw-cb9.15) ---
def verdict_ppv(error_bounds: dict | None) -> dict:
    if error_bounds:
        sens = error_bounds["ancient_upheld"]["rate"]
        fpr = error_bounds["false_uphold_of_non_ancient"]["rate"]
        fpr_hi = error_bounds["false_uphold_of_non_ancient"]["ci95"][1]
    else:
        sens, fpr, fpr_hi = 0.77, 0.0067, 0.0131
    out = {"sensitivity": sens, "false_uphold_rate": fpr, "false_uphold_upper95": fpr_hi}
    for prior in (0.25, 0.05, 0.01, 0.001):
        ppv = prior * sens / (prior * sens + (1 - prior) * fpr)
        ppv_lo = prior * sens / (prior * sens + (1 - prior) * fpr_hi)
        out[f"prior {prior}"] = {"P(truly ancient | verdict ancient)": round(ppv, 3),
                                 "at the upper-bound false-uphold rate": round(ppv_lo, 3)}
    return out


def main() -> None:
    eb_path = HERE.parent.parent / "submerged-features-sim/analysis/error-bounds.json"
    eb = json.loads(eb_path.read_text()) if eb_path.exists() else None
    out = {
        "A_controls_needed": controls_needed(),
        "B_step1a_false_refutation": false_refutation_1a(),
        "C_multiplicity": multiplicity(),
        "D_step1b_shared_error": step_1b_fraction(),
        "E_agreement": agreement_sample_size(),
        "F_parade": parade_foils(),
        "G_verdict_ppv": verdict_ppv(eb),
    }
    (HERE / "design-stats.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
