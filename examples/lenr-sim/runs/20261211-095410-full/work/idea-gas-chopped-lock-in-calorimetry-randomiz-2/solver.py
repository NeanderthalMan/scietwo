"""Gas-chopped lock-in calorimetry experimenter.

Idea: treat the gas as a modulation carrier. Both cells are switched together between H2 and Ar
in short blocks with a randomised order, while the input power climbs a ladder of rungs. The
statistic is the treated-minus-control gas contrast of each block,

    D_b = mean(X_A - X_B | H2) - mean(X_A - X_B | Ar)        (settled samples only)

Gas conduction, wire mismatch and calibration-slope differences are linear in input power, so
the low "blank" rungs (below any plausible trigger) fix a straight-line null trend
D(P) = a + b P; the higher rungs are tested against its extrapolation with a Westfall-Young
max-statistic randomisation (sign flips of detrended block contrasts). A discovery is only
claimed after fresh confirmation blocks at the selected rung and at the lowest rung replicate it.

Calibration: each block's Ar segment (known DC power; no effect is possible in Ar) refreshes
each cell's heat-loss slope, so slow thermocouple gain drift cancels; the H2/Ar conduction ratio
is carried by the blank-rung trend. Blank rungs are 10 and 32 W, so that they stay below any
plausible trigger and give a longer lever arm for the extrapolation.

Equipment: isoperibolic cells (as the baseline), DC drives (no triac misreading); the room
probe is part of every reading and is used for an ambient regression. No second meter, no
reference heater: the money goes on epochs.

Interface (called by bench.py in its own process): Experimenter(info), .setup(),
.next_epoch(data), .conclude().  Standard library only; decisions use instrument data alone.
"""
from __future__ import annotations

import math
import random
import statistics

SEED = 7_314_159          # solver's own randomisation seed; fixed, scenario-independent
BLANK_RUNGS = (10.0, 32.0)
TEST_RUNGS = (40.0, 48.0, 54.0, 60.0)
COND_POWER = 40.0
MEASURE_H = 24.0          # settled measuring time per gas segment
WY_DRAWS = 10_000
DISCOVERY_ALPHA = 0.02
CONFIRM_ALPHA = 0.01
CONFIRM_POS_FRAC = 0.6
FUTILITY_CP = 0.10
Z_GUARD = 2.33            # confirmation z including the blank-trend extrapolation error
USE_Z_GUARD = True


class _Stop(Exception):
    pass


def _ols(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    b = sxy / sxx if sxx > 0 else 0.0
    return my - b * mx, b, mx, sxx


def _norm_cdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.dt = float(info.get("dt_h", 1 / 6))
        self.max_h = float(info["max_days"]) * 24
        self.budget = float(info["budget_usd"])
        self.costs = info["costs"]
        self.rng = random.Random(SEED)
        self.t_h = 0.0
        self.cost = 0.0
        self.gas = "vac"
        self.records: list[dict] = []   # {"spec": spec, "data": data}
        self.pending = None
        self.gen = None
        self.block_id = 0
        self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
        self.log: dict = {}

    # ------------------------------------------------------------------ equipment
    def setup(self) -> dict:
        s = {"calorimeter": "isoperibolic", "drive": "dc", "second_meter": False,
             "ref_heater": False}
        self.cost = self.costs["isoperibolic"] + self.costs["dc_drive"]
        return s

    # ------------------------------------------------------------------ epoch loop
    def next_epoch(self, data):
        if data is not None and self.pending is not None:
            self.records.append({"spec": self.pending, "data": data})
            if data.get("t_h"):
                self.t_h = float(data["t_h"][-1])
            self.cost = float(data.get("cost_usd_so_far", self.cost))
            self.gas = self.pending["gas"]
            self.pending = None
        if self.gen is None:
            self.gen = self._protocol()
        try:
            spec = next(self.gen)
        except StopIteration:
            return None
        self.pending = spec
        cell = lambda w: {"gas": spec["gas"], "wire": w, "power_w": spec["P"], "cal_w": 0.0}
        return {"hours": spec["hours"], "A": cell("treated"), "B": cell("untreated")}

    def conclude(self) -> dict:
        return dict(self.result)

    # ------------------------------------------------------------------ limits
    def _epoch_cost(self, hours, gas, cur_gas):
        c = self.costs["lab_day"] * hours / 24
        if gas != cur_gas and gas != "vac":
            c += 2 * self.costs["gas_fill"]
        return c

    def _can(self, hours, gas):
        if self.t_h + hours > self.max_h - 0.5:
            return False
        return self.cost + self._epoch_cost(hours, gas, self.gas) <= self.budget - 50

    def _spec(self, gas, P, hours, phase, discard=0.0, block=None):
        if not self._can(hours, gas):
            raise _Stop()
        return {"gas": gas, "P": float(P), "hours": float(hours), "phase": phase,
                "discard": float(discard), "block": block}

    def _block_days(self):
        return 2 * (self.L + MEASURE_H) / 24

    def _block_cost(self):
        return 2 * (self._epoch_cost(self.L + MEASURE_H, "H2", "Ar"))

    def _blocks_left(self):
        days = (self.max_h - 0.5 - self.t_h) / 24
        money = self.budget - 50 - self.cost
        return max(0, min(int(days // self._block_days()), int(money // self._block_cost())))

    # ------------------------------------------------------------------ data helpers
    def _settled(self, rec, start_h=None):
        """Settled samples (t, room, TA, TB) of a record, after its discard period."""
        d = rec["data"]
        t0 = d["t_h"][0] - self.dt
        skip = rec["spec"]["discard"] if start_h is None else start_h
        out = []
        for i, t in enumerate(d["t_h"]):
            if t - t0 > skip + 1e-9:
                out.append((t, d["room_c"][i], d["A"]["signal"][i], d["B"]["signal"][i]))
        return out

    def _fit_beta(self):
        """Ambient coefficient per cell: within-record detrended regression of T on room."""
        sxy = {"A": 0.0, "B": 0.0}
        sxx = 0.0
        for rec in self.records:
            skip = max(rec["spec"]["discard"], 2.0)
            s = self._settled(rec, skip)
            if len(s) < 24:
                continue
            ts = [p[0] for p in s]
            rooms = [p[1] for p in s]
            a_r, b_r, _, _ = _ols(ts, rooms)
            rr = [r - (a_r + b_r * t) for t, r in zip(ts, rooms)]
            sxx += sum(v * v for v in rr)
            for ci, c in ((2, "A"), (3, "B")):
                ys = [p[ci] for p in s]
                a_y, b_y, _, _ = _ols(ts, ys)
                sxy[c] += sum(v * (y - (a_y + b_y * t)) for v, y, t in zip(rr, ys, ts))
        self.beta = {c: (sxy[c] / sxx if sxx > 0 else 0.0) for c in "AB"}

    def _corr(self, c, T, room):
        return T - self.beta[c] * (room - 21.0)

    def _hourly(self, recs, start_h=0.0):
        """Hourly means of ambient-corrected (A, B) temperatures, with time since recs[0]."""
        pts = []
        t_start = recs[0]["data"]["t_h"][0] - self.dt
        for rec in recs:
            d = rec["data"]
            for i, t in enumerate(d["t_h"]):
                if t - t_start > start_h:
                    pts.append((t - t_start, self._corr("A", d["A"]["signal"][i], d["room_c"][i]),
                                self._corr("B", d["B"]["signal"][i], d["room_c"][i])))
        out = []
        per = max(1, round(1.0 / self.dt))
        for j in range(0, len(pts) - per + 1, per):
            ch = pts[j:j + per]
            out.append((statistics.mean(p[0] for p in ch), statistics.mean(p[1] for p in ch),
                        statistics.mean(p[2] for p in ch)))
        return out

    def _seg_value(self, rec):
        """Settled, ambient-corrected mean temperature per cell, in watts via k_ref."""
        s = self._settled(rec)
        xa = statistics.mean(self._corr("A", p[2], p[1]) for p in s)
        xb = statistics.mean(self._corr("B", p[3], p[1]) for p in s)
        return xa, xb

    def _blocks(self, phases):
        """Block contrasts: list of dicts {P, D, phase, block}."""
        self._fit_beta()
        by = {}
        for rec in self.records:
            sp = rec["spec"]
            if sp["block"] is None or sp["phase"] not in phases:
                continue
            by.setdefault(sp["block"], []).append(rec)
        out = []
        for bid, recs in sorted(by.items()):
            if len(recs) != 2:
                continue
            v = {}
            for rec in recs:
                xa, xb = self._seg_value(rec)
                v[rec["spec"]["gas"]] = (xa * self.kref["A"], xb * self.kref["B"], xa, xb)
            if "H2" not in v or "Ar" not in v:
                continue
            # Per-block calibration refresh: the block's own Ar segment (known DC power, no
            # effect possible in Ar) gives each cell's current heat-loss slope y_Ar / P, which
            # tracks slow thermocouple gain drift. Calibrated output = y / slope; the Ar
            # excess is then zero by construction and the H2 excess is P * (y_H2/y_Ar - 1).
            # What remains of the H2-vs-Ar conduction difference is linear in P and is
            # removed by the blank-rung trend.
            P = recs[0]["spec"]["P"]
            if v["Ar"][2] <= 0 or v["Ar"][3] <= 0:
                continue
            exA = P * (v["H2"][2] / v["Ar"][2] - 1)
            exB = P * (v["H2"][3] / v["Ar"][3] - 1)
            D = exA - exB
            out.append({"P": recs[0]["spec"]["P"], "D": D, "phase": recs[0]["spec"]["phase"],
                        "block": bid, "raw": v})
        return out

    # ------------------------------------------------------------------ statistics
    @staticmethod
    def _disc_stats(Ps, Ds):
        blank = [(p, d) for p, d in zip(Ps, Ds) if p in BLANK_RUNGS]
        bx, by = [p for p, _ in blank], [d for _, d in blank]
        a, b, mx, sxx = _ols(bx, by)
        ss = sum((d - (a + b * p)) ** 2 for p, d in blank)
        df = len(blank) - 2
        groups = {}
        for p, d in zip(Ps, Ds):
            if p not in BLANK_RUNGS:
                groups.setdefault(p, []).append(d)
        for g in groups.values():
            if len(g) > 1:
                m = sum(g) / len(g)
                ss += sum((v - m) ** 2 for v in g)
                df += len(g) - 1
        s2 = ss / df if df > 0 else 1.0
        s2 = max(s2, 1e-6)
        S = {}
        for p, g in groups.items():
            m = sum(g) / len(g)
            pred = a + b * p
            var = s2 * (1 / len(g) + 1 / len(blank) + (p - mx) ** 2 / sxx)
            S[p] = (m - pred) / math.sqrt(var)
        return S, (a, b, mx, sxx, s2, len(blank))

    def _westfall_young(self, blocks):
        Ps = [x["P"] for x in blocks]
        Ds = [x["D"] for x in blocks]
        S, _ = self._disc_stats(Ps, Ds)
        smax = max(S.values())
        a0, b0, _, _ = _ols(Ps, Ds)
        fit = [a0 + b0 * p for p in Ps]
        res = [d - f for d, f in zip(Ds, fit)]
        rng = random.Random(SEED + 1)
        ge = 0
        for _ in range(WY_DRAWS):
            Dstar = [f + (r if rng.random() < 0.5 else -r) for f, r in zip(fit, res)]
            Ss, _ = self._disc_stats(Ps, Dstar)
            if max(Ss.values()) >= smax - 1e-12:
                ge += 1
        p = (1 + ge) / (1 + WY_DRAWS)
        best = max(S, key=S.get)
        return p, best, S

    # ------------------------------------------------------------------ protocol
    def _block(self, P, phase):
        self.block_id += 1
        order = ["H2", "Ar"] if self.rng.random() < 0.5 else ["Ar", "H2"]
        for g in order:
            yield self._spec(g, P, self.L + MEASURE_H, phase, discard=self.L, block=self.block_id)

    def _protocol(self):
        try:
            yield from self._protocol_body()
        except _Stop:
            self.log["stopped"] = "limits"
            return

    def _protocol_body(self):
        # (1) argon reference: ambient coefficient, reference conductance, noise level
        yield self._spec("Ar", COND_POWER, 24.0, "ar_ref", discard=3.0)
        ar = self.records[-1]
        self._fit_beta()
        s = self._settled(ar)
        self.kref = {}
        pm = {c: statistics.mean(ar["data"][c]["p1_w"]) for c in "AB"}
        for ci, c in ((2, "A"), (3, "B")):
            self.kref[c] = pm[c] / statistics.mean(self._corr(c, p[ci], p[1]) for p in s)
        hr = self._hourly([ar], 3.0)
        diff = [(t, (a * self.kref["A"] - b * self.kref["B"])) for t, a, b in hr]
        a0, b0, _, _ = _ols([x[0] for x in diff], [x[1] for x in diff])
        self.sigma_h = statistics.stdev([d - (a0 + b0 * t) for t, d in diff])

        # (2) conditioning in H2 (loading, oxide reduction), excluded from inference
        cond = []
        self.tau = None
        while True:
            yield self._spec("H2", COND_POWER, 12.0, "cond")
            cond.append(self.records[-1])
            h2 = 12.0 * len(cond)
            if h2 == 48.0:
                self._fit_beta()
                self.tau = self._fit_tau(cond)
            if h2 >= 120.0:
                if self._slope_ok(cond) or h2 >= 216.0:
                    break
        self.L = float(min(24, max(6, math.ceil(3 * self.tau))))
        self.log.update(tau=self.tau, L=self.L, cond_h=12.0 * len(cond))

        # (3)-(5) ladder, climbed upward, blank rungs first
        rungs = list(BLANK_RUNGS) + list(TEST_RUNGS)
        left = self._blocks_left()
        n0 = 3 if left >= 3 * len(rungs) + 16 else 2
        for P in rungs:
            for _ in range(n0):
                yield from self._block(P, "ladder")

        rounds = 0
        while True:
            blocks = self._blocks({"ladder"})
            p_adj, best, S = self._westfall_young(blocks)
            self.log.setdefault("looks", []).append((round(p_adj, 4), best,
                                                     {k: round(v, 2) for k, v in S.items()}))
            if p_adj < DISCOVERY_ALPHA:
                break
            # futility: conditional power at the top rung under the current trend
            top = TEST_RUNGS[-1]
            n_top = sum(1 for x in blocks if x["P"] == top)
            left = self._blocks_left()
            extra_possible = max(0, (left - 16) // len(TEST_RUNGS))
            if extra_possible < 1:
                self.log["end"] = "no time for extra round"
                return
            t = n_top / (n_top + extra_possible)
            z = S[top]
            cp = 1 - _norm_cdf((2.5 - z / math.sqrt(t)) / math.sqrt(1 - t))
            self.log.setdefault("cp", []).append(round(cp, 3))
            if cp < FUTILITY_CP:
                self.log["end"] = "futility"
                return
            for P in TEST_RUNGS:
                yield from self._block(P, "ladder")
            rounds += 1

        # (6) confirmation at the selected rung and the lowest rung, randomised order
        sel, low = best, BLANK_RUNGS[0]
        m = min(8, self._blocks_left() // 2)
        self.log["confirm"] = {"sel": sel, "m": m, "p_adj": p_adj}
        if m < 7:
            self.log["end"] = "no time to confirm"
            return
        plan = [sel] * m + [low] * m
        self.rng.shuffle(plan)
        for P in plan:
            yield from self._block(P, "confirm")
        self._confirm(sel, low)

    def _fit_tau(self, cond):
        """Settling constant from cell B's step response after the Ar->H2 switch."""
        hr = self._hourly(cond, 4.0)
        ts = [h[0] for h in hr]
        ys = [h[2] for h in hr]
        best = (float("inf"), 4.0)
        tau = 2.0
        while tau <= 16.0:
            e = [math.exp(-t / tau) for t in ts]
            # least squares on [1, t, e]
            sse = self._lsq3(ts, e, ys)
            if sse < best[0]:
                best = (sse, tau)
            tau += 0.25
        return best[1]

    @staticmethod
    def _lsq3(ts, e, ys):
        n = len(ts)
        X = [[1.0, t, v] for t, v in zip(ts, e)]
        A = [[sum(X[k][i] * X[k][j] for k in range(n)) for j in range(3)] for i in range(3)]
        bvec = [sum(X[k][i] * ys[k] for k in range(n)) for i in range(3)]
        # Gaussian elimination
        M = [row[:] + [bv] for row, bv in zip(A, bvec)]
        for i in range(3):
            piv = max(range(i, 3), key=lambda r: abs(M[r][i]))
            M[i], M[piv] = M[piv], M[i]
            if abs(M[i][i]) < 1e-12:
                return float("inf")
            for r in range(3):
                if r != i:
                    f = M[r][i] / M[i][i]
                    M[r] = [x - f * y for x, y in zip(M[r], M[i])]
        coef = [M[i][3] / M[i][i] for i in range(3)]
        return sum((y - (coef[0] + coef[1] * x[1] + coef[2] * x[2])) ** 2 for x, y in zip(X, ys))

    def _slope_ok(self, cond):
        """Conditioning done when the A-B slope over the last 72 h is within 3 SE (Ar noise)."""
        self._fit_beta()
        hr = self._hourly(cond, 0.0)[-72:]
        ts = [h[0] for h in hr]
        ys = [h[1] * self.kref["A"] - h[2] * self.kref["B"] for h in hr]
        _, b, _, sxx = _ols(ts, ys)
        se = self.sigma_h / math.sqrt(sxx)
        self.log["cond_slope"] = (round(b, 5), round(se, 5))
        return abs(b) < 3 * se

    def _confirm(self, sel, low):
        lad = self._blocks({"ladder"})
        conf = self._blocks({"confirm"})
        blank = [x for x in lad + conf if x["P"] in BLANK_RUNGS]
        a, b, mx, sxx = _ols([x["P"] for x in blank], [x["D"] for x in blank])
        nb = len(blank)
        s2 = sum((x["D"] - (a + b * x["P"])) ** 2 for x in blank) / max(1, nb - 2)
        e_sel = [x["D"] - (a + b * sel) for x in conf if x["P"] == sel]
        e_low = [x["D"] - (a + b * low) for x in conf if x["P"] == low]
        if len(e_sel) < 2 or len(e_low) < 2:
            return
        q = statistics.mean(e_sel) - statistics.mean(e_low)
        vals = [(v, 1) for v in e_sel] + [(v, -1) for v in e_low]
        n = len(vals)
        ge = 0
        for mask in range(1 << n):
            qs = 0.0
            for i, (v, side) in enumerate(vals):
                sgn = -1 if (mask >> i) & 1 else 1
                qs += side * sgn * v / (len(e_sel) if side == 1 else len(e_low))
            if qs >= q - 1e-12:
                ge += 1
        p = ge / (1 << n)
        frac = sum(1 for v in e_sel if v > 0) / len(e_sel)
        s2_all = max(s2, statistics.variance(e_sel)) if len(e_sel) > 1 else s2
        var_pred = s2 * (1 / nb + (sel - mx) ** 2 / sxx)
        z = statistics.mean(e_sel) / math.sqrt(s2_all / len(e_sel) + var_pred)
        claim = p < CONFIRM_ALPHA and frac >= CONFIRM_POS_FRAC and (not USE_Z_GUARD or z >= Z_GUARD)
        self.log["confirm"].update(p=p, frac=frac, z=round(z, 2), q=round(q, 3))
        # (7) magnitude from the confirmation phase only, converted to H2 calibration of cell A
        scale = self._h2_scale_A(blank)
        est = statistics.mean(e_sel) * scale
        se = math.sqrt(s2_all / len(e_sel) + var_pred) * scale
        self.result = {"claim": bool(claim), "excess_w": est, "sigma_w": se}

    def _h2_scale_A(self, blank):
        """Per-gas calibration of cell A from the blank-rung Joule steps: k_H2 / k_ref."""
        hi = max(BLANK_RUNGS)
        r = [x["raw"]["H2"][2] / x["raw"]["Ar"][2] for x in blank if x["P"] == hi]
        if not r or statistics.mean(r) <= 0:
            return 1.0
        return 1.0 / statistics.mean(r)   # k_H2 / k_Ar of cell A
