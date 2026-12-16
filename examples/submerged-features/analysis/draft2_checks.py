"""Operating characteristics of the Step 1a rule as rewritten in draft 2 of protocol.md.

    python3 examples/submerged-features/analysis/draft2_checks.py

Needs numpy. Writes draft2-checks.json next to this file. Fixed seed. No site data.

Draft 2 changes the rule in three ways, each tested here against draft 1's rule:
  * sand cover persists in TIME (a two-state chain in years, not per image), so the 11-year gap
    between the 1946 and 1957 flights is treated differently from the 3-year gaps after 2008;
  * a detection can be false (rate f), so one early false detection no longer makes a wall
    unrefutable;
  * the bar is 100 to 1.
A variant that also required at least three absent images before the first detection is kept
here because it was proposed in review: at 100 to 1 it changes nothing, so draft 2 omits it.
Walls simulated: one that predates every image (any refutation is false), one built in 1965
and one built in 2000 (a refutation is correct). All numbers are ours and illustrative.
"""
from __future__ import annotations

import json
import math
import pathlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
RNG = np.random.default_rng(20261216)
YEARS = np.array([1946, 1957, 1977, 1984, 1997, 2004, 2008, 2011, 2014, 2017, 2020, 2023])
GAPS = np.diff(YEARS)
T = len(YEARS)
N = 100_000
F = 0.02  # false-detection rate per image (ours; the protocol measures it on decoy polygons)


def trans(s: float, tau: float, gap: float) -> tuple[float, float]:
    """P(buried | buried), P(buried | exposed) after `gap` years; marginal s, mean burial tau."""
    e = math.exp(-gap / (tau * (1 - s)))
    return s + (1 - s) * e, s * (1 - e)


def simulate(built: int | None, s: float, tau: float, p: np.ndarray) -> np.ndarray:
    buried = np.empty((N, T), bool)
    buried[:, 0] = RNG.random(N) < s
    for t in range(1, T):
        bb, eb = trans(s, tau, GAPS[t - 1])
        buried[:, t] = RNG.random(N) < np.where(buried[:, t - 1], bb, eb)
    exists = np.ones(T, bool) if built is None else YEARS > built
    true_seen = exists & ~buried & (RNG.random((N, T)) < p)
    return true_seen | (RNG.random((N, T)) < F)


def loglik_exists(seen, p, s, tau, start, f):
    """Forward algorithm for images start..T-1 given the wall exists throughout them."""
    if start >= T:
        return np.zeros(len(seen))
    em_b = np.where(seen, f, 1 - f)                      # buried: only a false detection
    pe = p + (1 - p) * f
    em_e = np.where(seen, pe, 1 - pe)
    ab, ae = s * em_b[:, start], (1 - s) * em_e[:, start]
    for t in range(start + 1, T):
        bb, eb = (s, s) if tau is None else trans(s, tau, GAPS[t - 1])
        nb = (ab * bb + ae * eb) * em_b[:, t]
        ne = (ab * (1 - bb) + ae * (1 - eb)) * em_e[:, t]
        ab, ae = nb, ne
    with np.errstate(divide="ignore"):
        return np.log(ab + ae)


def refutes(seen, p, s, tau, f, bar, min_absent):
    """max over t of L(built after image t) / L(predates every image) > bar."""
    l_pre = loglik_exists(seen, p, s, tau, 0, f)
    lead_abs = np.cumprod(~seen, axis=1).sum(axis=1)     # absent images before first detection
    best = np.full(len(seen), -np.inf)
    l_none = np.zeros(len(seen))
    for t in range(T):
        if f == 0:
            l_none = np.where(seen[:, t], -np.inf, l_none)
        else:
            l_none = l_none + np.log(np.where(seen[:, t], f, 1 - f))
        with np.errstate(invalid="ignore"):
            lr = l_none + loglik_exists(seen, p, s, tau, t + 1, f) - l_pre
        best = np.fmax(best, lr)
    return (best > math.log(bar)) & (lead_abs >= min_absent)


RULES = {  # name: (model: None = independent images, f assumed, bar, min absent images)
    "draft 1: independent, no false detections, 20:1": (None, 0.0, 20, 0),
    "independent, no false detections, 100:1": (None, 0.0, 100, 0),
    "time-persistent + false detections, 20:1": ("true", F, 20, 0),
    "draft 2: time-persistent + false detections, 100:1": ("true", F, 100, 0),
    "dropped variant: as draft 2, and >=3 absent images": ("true", F, 100, 3),
}


def main():
    out = {}
    p = RNG.uniform(0.75, 0.98, (N, T))  # intertidal detection power, as design_stats.py
    for s, tau in ((0.08, 1.0), (0.15, 5.0), (0.15, 15.0), (0.25, 30.0)):
        row = {}
        for label, built in (("old wall wrongly refuted", None), ("built 1965 refuted", 1965),
                             ("built 2000 refuted", 2000)):
            seen = simulate(built, s, tau, p)
            for name, (mtau, f, bar, k) in RULES.items():
                r = refutes(seen, p, s, tau if mtau == "true" else None, f, bar, k)
                row.setdefault(name, {})[label] = round(float(r.mean()), 4)
        out[f"s={s}, mean burial {tau:g} yr"] = row
    (HERE / "draft2-checks.json").write_text(json.dumps(out, indent=1) + "\n")
    for k, row in out.items():
        print(k)
        for name, v in row.items():
            print("   ", name, v)


if __name__ == "__main__":
    main()
