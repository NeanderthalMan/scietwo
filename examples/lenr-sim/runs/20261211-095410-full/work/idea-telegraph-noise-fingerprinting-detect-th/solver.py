"""Telegraph-noise fingerprinting experimenter.

Detect an intermittent excess-heat effect by its on/off switching statistics (plus a
pre-registered dithered mean contrast), under randomised high/low power dithering, with an
exact within-block randomisation test.

Equipment: the cheapest set -- two isoperibolic cells, triac drives, one meter each.
Treated wire in cell A, untreated control in cell B, both in H2, both driven at the same
commanded power every epoch.

Measurement: per epoch, the control-referenced treated-cell reading q = mean(A) / mean(B)
of the ambient-regressed temperature rises. With both cells at the same power, conductance
mismatch, gas conduction, thermocouple gain and settling lag all enter q as a common factor
(constant or smooth in time), and the triac meter is never used, so its loading-dependent
misreading cannot enter. A treated-wire excess E at power P raises q by the fraction E / P.
z = q / median(q in block) - 1.

Phases
  1. Gate: H2 at P_LO until the slope of z over the last 72 h is below a pre-set tolerance
     (hard cap 10 days). Nothing from this phase is tested. The settling time s (in samples)
     is set from the step response of the first gating epoch.
  2. Rungs P_hi in (59, 54, 48, 40) W, each a block of N epochs whose powers are a random,
     balanced, logged permutation of P_hi / P_LO. The first s samples after a power change
     are discarded.
  3. Statistics per block (label-dependent, computed for the observed and every permuted
     label vector):
       - switching LLR: within-state first differences of z between consecutive same-power
         epochs, standardised by their within-epoch standard errors; the high-power
         differences are scored with a two-state (no jump / +-a jump) mixture likelihood
         ratio against a no-switch Gaussian whose variance is taken from the low-power
         differences of the same block;
       - dithered mean contrast (the idea's stated fallback for slow switching): the
         coefficient of the high label in z ~ 1 + t + label.
     Max-over-rungs via min-p over a joint within-block permutation null; Bonferroni over
     the two statistics. Claim only for an excess (positive contrast).
  4. Sequential: a look after each rung, O'Brien-Fleming boundaries over 4 looks
     (overall one-sided alpha ~ 0.01); stop for a null when the conditional power of the
     remaining rungs (current trend) is below 5 %.
  5. Magnitude: on-state amplitude x on-fraction from a two-state mixture fitted to the
     high-power epochs, times P_hi, from significant rungs other than the selected one when
     there are any.
"""
from __future__ import annotations

import bisect
import math
import random
import statistics
import time

P_LO = 20.0
RUNGS = (59.0, 54.0, 48.0, 40.0)  # descending: see conclude/futility notes in the summary
EPOCH_H = 6.0
N_PER_BLOCK = 36
GATE_MIN_H = 72.0
GATE_MAX_H = 240.0
GATE_WIN_H = 72.0
GATE_SLOPE_TOL = 1e-4  # |dz/dt| per hour
N_PERM = 4000
OBF_C = 2.42  # one-sided alpha ~0.01 over K=4 looks
FUTILITY_CP = 0.05
M_GRID = (2.0, 3.0, 4.5, 7.0)
PI_GRID = (0.05, 0.15, 0.3, 0.5)


def _phi_bar(x: float) -> float:
    return 0.5 * math.erfc(x / math.sqrt(2))


class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.dt = info.get("dt_h", 1.0 / 6.0)
        self.seed = time.time_ns()
        self.rng = random.Random(self.seed)
        self.log = {"seed": self.seed, "labels": [], "looks": []}
        self.phase = "gate"
        self.gate = []  # epochs: dict(power, sigA, sigB, room)
        self.s = 14  # settling samples, re-estimated from the first gating epoch
        self.blocks = []  # list of dict(power, labels, epochs)
        self.rung_i = -1
        self.last_power = None
        self.pending = None  # the epoch we asked for, waiting for its data
        self.decision = None

    # ---------------------------------------------------------------- lab interface
    def setup(self) -> dict:
        return {"calorimeter": "isoperibolic", "drive": "triac", "second_meter": False,
                "ref_heater": False}

    def _ep(self, p: float) -> dict:
        return {"hours": EPOCH_H,
                "A": {"gas": "H2", "wire": "treated", "power_w": p, "cal_w": 0.0},
                "B": {"gas": "H2", "wire": "untreated", "power_w": p, "cal_w": 0.0}}

    def next_epoch(self, data):
        if data is not None:
            self._ingest(data)
        if self.decision is not None:
            return None
        if self.phase == "gate":
            if self._gate_done():
                self.phase = "blocks"
                self._new_block()
            else:
                return self._ask(P_LO)
        blk = self.blocks[-1]
        if len(blk["epochs"]) >= len(blk["labels"]):
            self._look()
            if self.decision is not None:
                return None
            self._new_block()
            blk = self.blocks[-1]
        lab = blk["labels"][len(blk["epochs"])]
        return self._ask(blk["p_hi"] if lab else P_LO)

    def _ask(self, p):
        self.pending = p
        return self._ep(p)

    def _new_block(self):
        self.rung_i += 1
        labels = [1] * (N_PER_BLOCK // 2) + [0] * (N_PER_BLOCK - N_PER_BLOCK // 2)
        self.rng.shuffle(labels)
        self.log["labels"].append(list(labels))
        self.blocks.append({"p_hi": RUNGS[self.rung_i], "labels": labels, "epochs": []})

    def _ingest(self, data):
        p = self.pending
        changed = self.last_power is None or p != self.last_power
        self.last_power = p
        ep = {"power": p, "changed": changed, "t": data["t_h"][-1],
              "sigA": list(data["A"]["signal"]), "sigB": list(data["B"]["signal"]),
              "room": list(data["room_c"])}
        if self.phase == "gate":
            if not self.gate:
                self._estimate_settling(ep["sigA"], ep["sigB"])
            self.gate.append(ep)
        else:
            self.blocks[-1]["epochs"].append(ep)

    # ---------------------------------------------------------------- gating
    def _estimate_settling(self, a, b):
        tail = a[-6:]
        plateau = statistics.mean(tail)
        tau_n = len(a)
        for i, v in enumerate(a):
            if v >= (1 - math.exp(-1)) * plateau:
                tau_n = i + 1
                break
        self.s = max(3, min(30, int(math.ceil(3 * tau_n)) + 1))
        self.log["settle_samples"] = self.s

    def _gate_done(self) -> bool:
        hours = len(self.gate) * EPOCH_H
        if hours >= GATE_MAX_H:
            return True
        if hours < GATE_MIN_H:
            return False
        k = int(GATE_WIN_H / EPOCH_H)
        eps = self.gate[1:]  # skip the first (step) epoch
        beta = self._beta(eps)
        qs = [self._q(e, beta)[0] for e in eps[-k:]]
        med = statistics.median(qs)
        z = [q / med - 1 for q in qs]
        t = [e["t"] for e in eps[-k:]]
        tm, zm = statistics.mean(t), statistics.mean(z)
        sxx = sum((x - tm) ** 2 for x in t)
        slope = sum((x - tm) * (y - zm) for x, y in zip(t, z)) / sxx
        if abs(slope) < GATE_SLOPE_TOL:
            self.log["gate_hours"] = hours
            return True
        return False

    # ---------------------------------------------------------------- measurement
    def _kept(self, e):
        s = self.s if e["changed"] else 0
        return e["sigA"][s:], e["sigB"][s:], e["room"][s:]

    def _beta(self, eps):
        """Ambient coefficient per cell, pooled within-epoch regression on room temperature,
        from epochs with no power change (no settling tail to alias)."""
        use = [e for e in eps if not e["changed"]] or eps
        out = []
        for key in ("sigA", "sigB"):
            sxy = sxx = 0.0
            for e in use:
                ys, rs = self._kept(e)[0 if key == "sigA" else 1], self._kept(e)[2]
                ym, rm = statistics.mean(ys), statistics.mean(rs)
                for y, r in zip(ys, rs):
                    sxy += (r - rm) * (y - ym)
                    sxx += (r - rm) ** 2
            out.append(sxy / sxx if sxx > 0 else 0.0)
        return out

    def _q(self, e, beta):
        a, b, r = self._kept(e)
        ac = [x - beta[0] * (rr - 21.0) for x, rr in zip(a, r)]
        bc = [x - beta[1] * (rr - 21.0) for x, rr in zip(b, r)]
        q = statistics.mean(ac) / statistics.mean(bc)
        ratios = [x / y for x, y in zip(ac, bc)]
        se = statistics.stdev(ratios) / math.sqrt(len(ratios))
        return q, se

    def _block_series(self, blk, beta):
        qs = [self._q(e, beta) for e in blk["epochs"]]
        med = statistics.median(q for q, _ in qs)
        z = [q / med - 1 for q, _ in qs]
        se = [s / med for _, s in qs]
        t = [e["t"] for e in blk["epochs"]]
        return z, se, t

    # ---------------------------------------------------------------- statistics
    @staticmethod
    def _prep(z, se, t):
        n = len(z)
        tm = sum(t) / n
        tc = [x - tm for x in t]
        stt = sum(x * x for x in tc)
        zm = sum(z) / n
        bz = sum(tc[j] * (z[j] - zm) for j in range(n)) / stt
        zr = [z[i] - zm - bz * tc[i] for i in range(n)]
        diffs = [((z[i] - z[i - 1]) / math.sqrt(se[i] ** 2 + se[i - 1] ** 2)) for i in range(1, n)]
        return {"n": n, "tc": tc, "stt": stt, "zr": zr, "diffs": diffs}

    @staticmethod
    def _mean_stat(pr, lab):
        n, tc, stt, zr = pr["n"], pr["tc"], pr["stt"], pr["zr"]
        lm = sum(lab) / n
        bl = sum(tc[i] * (lab[i] - lm) for i in range(n)) / stt
        lr = [lab[i] - lm - bl * tc[i] for i in range(n)]
        den = sum(x * x for x in lr)
        coef = sum(lr[i] * zr[i] for i in range(n)) / den
        return coef, lr, den

    @staticmethod
    def _llr_stat(pr, lab):
        d = pr["diffs"]
        hi, lo = [], []
        for i in range(1, pr["n"]):
            if lab[i] == lab[i - 1]:
                (hi if lab[i] else lo).append(d[i - 1])
        if not hi:
            return 0.0
        k2 = sum(u * u for u in lo) / len(lo) if len(lo) >= 2 else 1.0
        k = math.sqrt(max(k2, 1e-12))
        v = [u / k for u in hi]
        best = 0.0
        for m in M_GRID:
            em = math.exp(-m * m / 2)
            ch = [math.cosh(min(m * x, 700.0)) for x in v]
            for p in PI_GRID:
                s = 0.0
                for c in ch:
                    s += math.log(1 - p + p * em * c)
                if s > best:
                    best = s
        return best

    def _rung_stats(self, blk, beta):
        z, se, t = self._block_series(blk, beta)
        pr = self._prep(z, se, t)
        lab = blk["labels"]
        coef, lr, den = self._mean_stat(pr, lab)
        resid = [pr["zr"][i] - coef * lr[i] for i in range(pr["n"])]
        s2 = sum(r * r for r in resid) / max(1, pr["n"] - 3)
        se_coef = math.sqrt(s2 / den)
        return pr, coef, se_coef, z

    def _look(self):
        k = len(self.blocks)
        eps = [e for b in self.blocks for e in b["epochs"]]
        beta = self._beta(eps)
        rs = [self._rung_stats(b, beta) for b in self.blocks]
        # joint permutation null: index 0 is the observed labelling
        T = {"mean": [], "llr": []}
        for (pr, _, _, _), b in zip(rs, self.blocks):
            lab = b["labels"]
            perms = [lab] + [self.rng.sample(lab, len(lab)) for _ in range(N_PERM)]
            T["mean"].append([self._mean_stat(pr, l)[0] for l in perms])
            T["llr"].append([self._llr_stat(pr, l) for l in perms])
        pvals, sel = {}, {}
        for name, per in T.items():
            B1 = N_PERM + 1
            pj = []
            for col in per:
                order = sorted(col, reverse=True)
                # p of each value = #(>= value) / B1
                neg = [-x for x in order]
                pj.append([bisect.bisect_right(neg, -x) / B1 for x in col])
            minp = [min(pj[j][b] for j in range(k)) for b in range(B1)]
            obs = minp[0]
            pvals[name] = sum(1 for x in minp if x <= obs) / B1
            sel[name] = min(range(k), key=lambda j: pj[j][0])
            pvals[name + "_rung"] = [pj[j][0] for j in range(k)]
        p_comb = min(1.0, 2 * min(pvals["mean"], pvals["llr"]))
        win = "mean" if pvals["mean"] <= pvals["llr"] else "llr"
        j = sel[win]
        coefs = [r[1] for r in rs]
        ses = [r[2] for r in rs]
        excess_sign = coefs[j] > 0
        bound = _phi_bar(OBF_C * math.sqrt(len(RUNGS) / k))
        look = {"k": k, "p_mean": pvals["mean"], "p_llr": pvals["llr"], "p": p_comb,
                "bound": bound, "coef_w": [c * b["p_hi"] for c, b in zip(coefs, self.blocks)]}
        mag, msig = self._magnitude(rs, pvals, j)
        if p_comb < bound and excess_sign:
            look["action"] = "claim"
            self.decision = {"claim": True, "excess_w": mag, "sigma_w": msig}
        elif k == len(RUNGS):
            look["action"] = "final-null"
            self.decision = {"claim": False, "excess_w": mag, "sigma_w": msig}
        else:
            cp = self._cond_power(coefs, ses, k)
            look["cp"] = cp
            if cp < FUTILITY_CP:
                look["action"] = "futility"
                self.decision = {"claim": False, "excess_w": mag, "sigma_w": msig}
            else:
                look["action"] = "continue"
        self.log["looks"].append(look)

    def _cond_power(self, coefs, ses, k):
        e_w = [c * b["p_hi"] for c, b in zip(coefs, self.blocks)]
        se_z = statistics.mean(ses)
        e_hat = max(0.0, max(e_w))
        crit = 3.02  # ~ Phi^-1(1 - 0.01 / (2 stats * 4 rungs))
        miss = 1.0
        for p in RUNGS[k:]:
            mu = e_hat / (se_z * p)
            miss *= 1 - _phi_bar(crit - mu)
        return 1 - miss

    # ---------------------------------------------------------------- magnitude
    def _mixture(self, pr, coef, lab, p_hi):
        """Two-state mixture on high-epoch residuals: off mean 0 (low baseline), on mean mu,
        on fraction pi, shared sigma from low-epoch residuals. Returns pi*mu*P_hi in W."""
        n = pr["n"]
        lm = sum(lab) / n
        # baseline from low epochs: zr already detrended over all; re-centre on low epochs
        lo = [pr["zr"][i] for i in range(n) if not lab[i]]
        hi = [pr["zr"][i] for i in range(n) if lab[i]]
        base = statistics.mean(lo)
        x = [h - base for h in hi]
        sig = statistics.stdev([v - base for v in lo]) if len(lo) > 2 else statistics.stdev(x)
        sig = max(sig, 1e-9)
        mu, pi = max(max(x), 1e-9), 0.5
        for _ in range(200):
            w = []
            for v in x:
                a = pi * math.exp(-((v - mu) ** 2) / (2 * sig * sig))
                b = (1 - pi) * math.exp(-(v ** 2) / (2 * sig * sig))
                w.append(a / (a + b) if a + b > 0 else 0.5)
            sw = sum(w)
            pi = min(max(sw / len(x), 1e-3), 1.0)
            mu = sum(wi * v for wi, v in zip(w, x)) / sw if sw > 0 else 0.0
        return pi * mu * p_hi

    def _magnitude(self, rs, pvals, j):
        k = len(rs)
        sig = [min(pvals["mean_rung"][i], pvals["llr_rung"][i]) < 0.05 for i in range(k)]
        use = [i for i in range(k) if sig[i] and i != j] or [j]
        est, ses = [], []
        for i in use:
            pr, coef, se_c, _ = rs[i]
            b = self.blocks[i]
            est.append(self._mixture(pr, coef, b["labels"], b["p_hi"]))
            ses.append(se_c * b["p_hi"])
        m = statistics.mean(est)
        s = math.sqrt(sum(x * x for x in ses)) / len(ses)
        return m, s

    def conclude(self) -> dict:
        if self.decision is None:
            # ran out without a final look (should not happen)
            return {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
        return self.decision
