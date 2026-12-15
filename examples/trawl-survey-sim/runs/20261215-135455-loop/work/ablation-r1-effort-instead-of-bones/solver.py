"""Bone-tracer surveyor: an artefact-to-bone ratio-of-ratios estimator.

Pleistocene bones come up on the same trawl path as the artefacts, so they share effort and its
VMS error, fleet reporting, depletion and Holocene burial. The deep/shallow occupation ratio is
estimated as

    R = (G_C / B_C) / (G_A / B_A) * D_bone

where G_b = artefact reports in band b times the verified share that is genuine (drowned-landscape)
and B_b = bone reports in band b. Effort, reporting rate (non-reporting fleets add nothing to either
count), depletion and burial cancel to first order. Verification is bought sequentially in batches
of ~20 reports, ~2/3 of each batch in band C, and stops once the posterior is decisive or the
expected gain in decision value from another batch is below its cost.

Departures forced by what the simulator actually offers (see NOTES.md):
  * bones are reported in their own stream and `verify` classifies artefact reports only into
    genuine / later-period / false, so the composition model is a Beta (two-category Dirichlet)
    on the genuine share of the artefact stream per band, not a three-way artefact/bone/stone mix;
  * `verify` is per cell, so stratification is by band and by cell (weighted by report count), not
    by fleet;
  * cores return Holocene thickness only, not bone counts, so D_bone cannot be measured. It is
    carried as a prior, log D_bone ~ N(0, 0.25^2), and nothing is spent on cores (co-burial cannot
    be tested by them either, and burial cancels in the tracer if it holds);
  * every cell of A and C borders band B, so a one-cell boundary trim would discard everything;
    no trim is applied (misplacement affects artefacts and bones alike and largely cancels).
"""
from __future__ import annotations

import math
import random

BATCH = 20
FRAC_C = 2.0 / 3.0
P_DECIDE = 0.8
CUT = 0.5
WRONG = 4.0
COST_SCALE = 200000.0
LOG_DBONE_SD = 0.25
MAX_VERIFY_SPEND = 40000.0
NDRAW = 2000


def _gamma(r: random.Random, shape: float) -> float:
    return r.gammavariate(max(shape, 1e-3), 1.0)


def _beta(r: random.Random, a: float, b: float) -> float:
    x, y = _gamma(r, a), _gamma(r, b)
    return x / (x + y) if x + y > 0 else 0.5


class Surveyor:
    def __init__(self, info: dict):
        self.info = info
        self.costs = info["costs"]
        self.budget = float(info["budget_usd"])
        self.spent = 0.0
        self.rng = random.Random(12345)
        self.cells = {b: [c for c in info["cells"] if c["band"] == b] for b in ("A", "C")}
        self.art, self.bone, self.disp = {}, {}, {}
        for b, cells in self.cells.items():
            a_y = [0] * info["history_years"]
            b_y = [0] * info["history_years"]
            for c in cells:
                for rep in c["reports"].values():
                    for y, v in enumerate(rep["artefact_reports_by_year"]):
                        a_y[y] += v
                    for y, v in enumerate(rep["bone_reports_by_year"]):
                        b_y[y] += v
            self.art[b], self.bone[b] = sum(a_y), sum(b_y)
            self.disp[b] = {"art": self._overdisp(a_y), "bone": self._overdisp(b_y)}
        # ABLATION: swept area E_b = sum over cells and fleets of VMS h/yr * years * km2/h
        self.effort = {
            b: max(sum(float(h) for c in cells for h in c["vms_effort_h_per_yr"].values())
                   * info["history_years"] * info["swept_km2_per_h"], 1e-9)
            for b, cells in self.cells.items()}
        # verification tallies per band: genuine vs not (later-period or false)
        self.ver = {b: [0, 0] for b in ("A", "C")}
        self.pool = {c["id"]: sum(r["artefact_reports"] for r in c["reports"].values())
                     for b in ("A", "C") for c in self.cells[b]}
        self.used = {k: 0 for k in self.pool}
        self.queue: list[dict] = []
        self.done = False

    # ---- counts -----------------------------------------------------------------------------
    @staticmethod
    def _overdisp(ys: list[int]) -> float:
        """Negative-binomial dispersion factor phi = var/mean of yearly counts (>= 1)."""
        m = sum(ys) / len(ys)
        if m <= 0:
            return 1.0
        v = sum((y - m) ** 2 for y in ys) / max(len(ys) - 1, 1)
        return max(1.0, min(v / m, 10.0))

    def _count_draw(self, n: int, phi: float) -> float:
        # Gamma posterior for a Poisson mean inflated by phi, Jeffreys prior
        return phi * _gamma(self.rng, (n + 0.5) / phi)

    # ---- posterior --------------------------------------------------------------------------
    def _draws(self, ver=None, ndraw: int = NDRAW) -> list[float]:
        ver = ver or self.ver
        out = []
        for _ in range(ndraw):
            g = {}
            for b in ("A", "C"):
                p = _beta(self.rng, ver[b][0] + 0.5, ver[b][1] + 0.5)
                art = self._count_draw(self.art[b], self.disp[b]["art"])
                g[b] = (p * art) / self.effort[b]  # ABLATION: VMS swept area replaces bones
            out.append(max(g["C"] / max(g["A"], 1e-12), 1e-9))
        return out

    @staticmethod
    def _value(draws: list[float]) -> float:
        p_s = sum(d < CUT for d in draws) / len(draws)
        return max(0.0, (1 + WRONG) * p_s - WRONG, (1 + WRONG) * (1 - p_s) - WRONG)

    def _p_sparse(self, draws=None) -> float:
        draws = draws or self._draws()
        return sum(d < CUT for d in draws) / len(draws)

    # ---- purchasing -------------------------------------------------------------------------
    def _batch_plan(self) -> list[dict]:
        plan = []
        want = {"C": round(BATCH * FRAC_C), "A": BATCH - round(BATCH * FRAC_C)}
        for b, n in want.items():
            cells = sorted(self.cells[b], key=lambda c: -(self.pool[c["id"]] - self.used[c["id"]]))
            left = {c["id"]: self.pool[c["id"]] - self.used[c["id"]] for c in cells}
            tot = sum(v for v in left.values() if v > 0)
            if tot <= 0:
                continue
            n = min(n, tot)
            # allocate proportional to unverified reports per cell (largest remainder)
            alloc = {k: int(n * v / tot) for k, v in left.items() if v > 0}
            rest = n - sum(alloc.values())
            for k in sorted(left, key=lambda k: -(n * left[k] / tot - alloc.get(k, 0))):
                if rest <= 0:
                    break
                if left[k] > alloc.get(k, 0):
                    alloc[k] = alloc.get(k, 0) + 1
                    rest -= 1
            for k, v in alloc.items():
                if v > 0:
                    plan.append({"action": "verify", "cell": k, "n": v})
        return plan

    def _worth_another_batch(self, plan: list[dict]) -> bool:
        n_add = {"A": 0, "C": 0}
        for q in plan:
            n_add[q["cell"][0]] += q["n"]
        if sum(n_add.values()) == 0:
            return False
        cost = sum(n_add.values()) * self.costs["verify_report"]
        if self.spent + cost > min(self.budget, MAX_VERIFY_SPEND):
            return False
        if sum(self.ver["A"]) + sum(self.ver["C"]) == 0:
            return True  # the first random batch is always bought: the prior alone is not data
        draws = self._draws(ndraw=1500)
        p_s = self._p_sparse(draws)
        if p_s > P_DECIDE or (1 - p_s) > P_DECIDE:
            return False
        now = self._value(draws)
        # preposterior: simulate the batch's outcomes from the current Beta posteriors
        sims, tot = 12, 0.0
        for _ in range(sims):
            ver = {}
            for b in ("A", "C"):
                p = _beta(self.rng, self.ver[b][0] + 0.5, self.ver[b][1] + 0.5)
                k = sum(self.rng.random() < p for _ in range(n_add[b]))
                ver[b] = [self.ver[b][0] + k, self.ver[b][1] + n_add[b] - k]
            tot += self._value(self._draws(ver, ndraw=600))
        gain = tot / sims - now
        return gain > cost / COST_SCALE

    def next_action(self, data):
        if data is not None and data.get("action") == "verify":
            b = data["cell"][0]
            self.ver[b][0] += data["genuine"]
            self.ver[b][1] += data["later_period"] + data["false"]
            self.spent = float(data["cost_usd_so_far"])
        elif data is not None:
            self.spent = float(data.get("cost_usd_so_far", self.spent))
        if self.done:
            return None
        if not self.queue:
            plan = self._batch_plan()
            if not plan or not self._worth_another_batch(plan):
                self.done = True
                return None
            self.queue = plan
        req = self.queue.pop(0)
        if self.spent + req["n"] * self.costs["verify_report"] > self.budget:
            self.done, self.queue = True, []
            return None
        self.used[req["cell"]] += req["n"]
        return req

    def conclude(self) -> dict:
        draws = sorted(self._draws(ndraw=4000))
        n = len(draws)
        p_s = sum(d < CUT for d in draws) / n
        med = draws[n // 2]
        lo, hi = draws[int(0.025 * n)], draws[min(n - 1, int(0.975 * n))]
        if p_s > P_DECIDE:
            call = "deep_sparse"
        elif 1 - p_s > P_DECIDE:
            call = "no_deficit"
        else:
            call = "undetermined"
        lo, hi = min(lo, med), max(hi, med)
        return {"ratio": med, "ci": [lo, hi], "call": call}
