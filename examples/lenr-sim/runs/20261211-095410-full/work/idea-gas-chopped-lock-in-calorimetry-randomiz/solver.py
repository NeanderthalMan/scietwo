"""Gas-chopped lock-in calorimetry with a power ladder, an internal low-power blank and a
held-out confirmation.

Gas is the modulation carrier. Both cells (treated wire in A, untreated control in B) are
switched together between H2 and Ar in short blocks whose order is drawn from the solver's own
random.Random (fixed seed, independent of the scenario). Each block gives one contrast

    D_b = mean(e_A - e_C | H2) - mean(e_A - e_C | Ar)        (settled samples only)

where e is each cell's calibrated excess. Blocks are run on a ladder of input powers climbed
upward; the lowest two rungs are an internal blank whose linear trend a + b*P is subtracted
from the higher rungs. The max over higher rungs of the studentized excess is tested with a
Westfall-Young sign-flip randomization; if adjusted p < 0.02 a fresh, randomized confirmation
(selected rung vs lowest rung, paired blocks) must pass a one-sided sign-flip test at p < 0.01
with >= 60 % of pairs positive before anything is claimed. Magnitude = confirmation mean.

Equipment: isoperibolic cells, DC drives (no triac misreading), reference heaters (a known
Joule step in every gas segment for the per-gas heat-loss slope); room temperature is the
ambient probe. Standard library only; decisions use instrument data alone.

Interface (called by bench.py in a separate process): Experimenter(info), .setup(),
.next_epoch(data), .conclude().
"""
from __future__ import annotations

import math
import random
import statistics

SEED = 20240611  # fixed constant; the same for every scenario
RUNGS = [30.0, 36.0, 44.0, 50.0, 55.0, 60.0]  # wire power, W; two lowest = blank
N_BLANK = 2
COND_P = 45.0  # conditioning power (mid ladder)
STEP_W = 10.0  # reference-heater Joule step (capped so P + step <= 60 W)
F_RESOLVED = 20.0  # F statistic needed to call a post-switch transient resolved
L1_H = 3.0  # settled hours per segment with cal off, before the step
L2_H = 5.0  # hours with the Joule step on (first STEP_SETTLE_H discarded)
L3_H = 5.0  # hours with the step off again (first STEP_SETTLE_H discarded): P, P+dP, P
STEP_SETTLE_H = 2.5  # ~3 thermal time constants after the step
M_CONFIRM = 7  # confirmation pairs (2^7 = 128 sign patterns, so p can reach < 0.01)
N_RAND = 10000
P_DISCOVER = 0.02
P_CONFIRM = 0.01
FUTILITY_CP = 0.05


def _mean(x):
    return sum(x) / len(x)


def _ols(x, y):
    """y = a + b x; returns a, b, xbar, sxx."""
    xb, yb = _mean(x), _mean(y)
    sxx = sum((xi - xb) ** 2 for xi in x)
    b = sum((xi - xb) * (yi - yb) for xi, yi in zip(x, y)) / sxx if sxx > 0 else 0.0
    return yb - b * xb, b, xb, sxx


def _solve(a, b):
    """Gaussian elimination for small dense systems."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        if abs(m[i][i]) < 1e-12:
            return None
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                for c in range(i, n + 1):
                    m[r][c] -= f * m[i][c]
    return [m[i][n] / m[i][i] for i in range(n)]


class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.rng = random.Random(SEED)
        self.dt = info["dt_h"]
        self.max_h = info["max_days"] * 24.0
        self.budget = info["budget_usd"]
        self.costs = info["costs"]
        self.t = 0.0
        self.cost = 0.0
        self.gas = {"A": "vac", "B": "vac"}
        self.segments: list[dict] = []  # each: gas, P, rung, block, phase, samples
        self.blocks: list[dict] = []  # each: rung P, phase, order, seg ids, D
        self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
        self.log: dict = {}
        self._pending = None
        self._gen = self._design()

    # ---------------------------------------------------------------- interface
    def setup(self) -> dict:
        eq = {"calorimeter": "isoperibolic", "drive": "dc", "second_meter": False,
              "ref_heater": True}
        self.cost = self.costs["isoperibolic"] + self.costs["dc_drive"] + self.costs["ref_heater"]
        return eq

    def next_epoch(self, data):
        if data is not None:
            self.cost = data["cost_usd_so_far"]
            self.t = data["t_h"][-1] if data["t_h"] else self.t
            if self._pending is not None:
                self._pending(data)
        try:
            ep, cb = next(self._gen)
        except StopIteration:
            return None
        self._pending = cb
        return ep

    def conclude(self) -> dict:
        return self.result

    # ---------------------------------------------------------------- helpers
    def _ep(self, hours, gas, p, cal=0.0):
        ep = {"hours": hours,
              "A": {"gas": gas, "wire": "treated", "power_w": p, "cal_w": cal},
              "B": {"gas": gas, "wire": "untreated", "power_w": p, "cal_w": cal}}
        self.gas = {"A": gas, "B": gas}
        return ep

    @staticmethod
    def _samples(data, p, cal, skip):
        out = []
        for i in range(skip, len(data["t_h"])):
            out.append({"t": data["t_h"][i], "room": data["room_c"][i], "P": p + cal,
                        "A": data["A"]["signal"][i], "B": data["B"]["signal"][i]})
        return out

    def _segment(self, gas, p, discard_h, meta):
        """Generator: one gas segment = settle (discarded) + L1 cal-off + L2 Joule step."""
        seg = dict(meta, gas=gas, P=p, samples=[], raw=[])
        step = min(STEP_W, 60.0 - p)
        holder = {}

        def keep(skip_h, cal):
            def cb(data):
                skip = int(round(skip_h / self.dt))
                seg["samples"].extend(self._samples(data, p, cal, skip))
                seg["raw"].append(data)
            return cb

        def settle(data):
            holder["settle"] = data
        yield self._ep(discard_h, gas, p), settle
        yield self._ep(L1_H, gas, p), keep(0.0, 0.0)
        if step >= 1.0:
            yield self._ep(L2_H, gas, p, step), keep(STEP_SETTLE_H, step)
            yield self._ep(L3_H, gas, p), keep(STEP_SETTLE_H, 0.0)
        else:
            yield self._ep(L2_H + L3_H - 2 * STEP_SETTLE_H, gas, p), keep(0.0, 0.0)
        seg["settle_data"] = holder.get("settle")
        self.segments.append(seg)

    def _block(self, p, discard_h, phase, rung_idx):
        order = ["H2", "Ar"] if self.rng.random() < 0.5 else ["Ar", "H2"]
        blk = {"P": p, "rung": rung_idx, "phase": phase, "order": order, "segs": []}
        for gas in order:
            yield from self._segment(gas, p, discard_h, {"phase": phase, "block": len(self.blocks)})
            blk["segs"].append(len(self.segments) - 1)
        self.blocks.append(blk)

    def _block_hours(self, discard_h):
        return 2 * (discard_h + L1_H + L2_H + L3_H)

    def _block_cost(self, discard_h):
        return self.costs["lab_day"] * self._block_hours(discard_h) / 24 + 4 * self.costs["gas_fill"]

    def _can_run(self, nblocks, discard_h):
        return (self.t + nblocks * self._block_hours(discard_h) <= self.max_h - 1.0
                and self.cost + nblocks * self._block_cost(discard_h) <= self.budget - 50)

    # ---------------------------------------------------------------- calibration
    def _calibrate(self, segs):
        """Per cell: slope per gas (from within-segment variation = the P, P+dP, P Joule step)
        and ambient beta (from within-segment room variation), with a within-segment linear time
        trend absorbing slow drift and chemistry tails. Offset is left to the blank."""
        cal = {}
        nr = 4
        for c in "AB":
            ata = [[0.0] * nr for _ in range(nr)]
            atb = [0.0] * nr
            for s in segs:
                sm = s["samples"]
                if len(sm) < 6:
                    continue
                mp = _mean([x["P"] for x in sm])
                mr = _mean([x["room"] for x in sm])
                ms = _mean([x[c] for x in sm])
                mt = _mean([x["t"] for x in sm])
                for x in sm:
                    dp = x["P"] - mp
                    row = [dp if s["gas"] == "H2" else 0.0, dp if s["gas"] == "Ar" else 0.0,
                           x["room"] - mr, x["t"] - mt]
                    y = x[c] - ms
                    for i in range(nr):
                        atb[i] += row[i] * y
                        for j in range(nr):
                            ata[i][j] += row[i] * row[j]
            for i in range(nr):
                ata[i][i] += 1e-9
            sol = _solve(ata, atb)
            if sol is None or sol[0] <= 0 or sol[1] <= 0:
                sol = [8.0, 8.0, 0.0, 0.0]
            cal[c] = {"H2": sol[0], "Ar": sol[1], "beta": sol[2]}
        return cal

    def _excess_diff(self, seg, cal):
        g = seg["gas"]
        vals = []
        for x in seg["samples"]:
            e = {}
            for c in "AB":
                e[c] = (x[c] - cal[c]["beta"] * (x["room"] - 21.0)) / cal[c][g] - x["P"]
            vals.append(e["A"] - e["B"])
        return _mean(vals)

    def _contrasts(self, blocks):
        cal = self._calibrate(self.segments)
        out = []
        for b in blocks:
            d = {}
            for si in b["segs"]:
                s = self.segments[si]
                d[s["gas"]] = self._excess_diff(s, cal)
            out.append(d["H2"] - d["Ar"])
        return out

    # ---------------------------------------------------------------- statistics
    @staticmethod
    def _max_stat(P, D, rung_ps):
        blank_ps = rung_ps[:N_BLANK]
        bx = [p for p in P if p in blank_ps]
        by = [d for p, d in zip(P, D) if p in blank_ps]
        a, b, xb, sxx = _ols(bx, by)
        # pooled between-block SD about rung means
        ss, df = 0.0, 0
        groups = {}
        for p, d in zip(P, D):
            groups.setdefault(p, []).append(d)
        for g in groups.values():
            if len(g) > 1:
                m = _mean(g)
                ss += sum((v - m) ** 2 for v in g)
                df += len(g) - 1
        sd = math.sqrt(ss / df) if df > 0 else 1.0
        sd = max(sd, 1e-6)
        best, best_k, stats = -1e9, None, {}
        nb = len(bx)
        for pk in rung_ps[N_BLANK:]:
            g = groups.get(pk)
            if not g:
                continue
            r = _mean(g) - (a + b * pk)
            se = sd * math.sqrt(1.0 / len(g) + 1.0 / nb + ((pk - xb) ** 2 / sxx if sxx > 0 else 0))
            s = r / se
            stats[pk] = (s, r, se)
            if s > best:
                best, best_k = s, pk
        return best, best_k, stats

    def _discovery_test(self, P, D, rung_ps):
        obs, k, stats = self._max_stat(P, D, rung_ps)
        # residuals under the global null D = a + b P (fit to all blocks)
        a, b, _, _ = _ols(P, D)
        fit = [a + b * p for p in P]
        res = [d - f for d, f in zip(D, fit)]
        rr = random.Random(SEED + 1)
        ge = 0
        for _ in range(N_RAND):
            Ds = [f + (r if rr.random() < 0.5 else -r) for f, r in zip(fit, res)]
            s, _, _ = self._max_stat(P, Ds, rung_ps)
            if s >= obs:
                ge += 1
        return (ge + 1) / (N_RAND + 1), k, obs, stats

    # ---------------------------------------------------------------- design
    def _fit_tau(self, data, skip, tau_max):
        """Fit the summed-cell signal after a step: c + A exp(-t/tau) + beta*(room-21), tau on a
        log grid. Returns (tau, F) where F is the F statistic of the exponential term against
        c + beta*(room-21) alone (is a transient actually resolved above the noise?)."""
        n = len(data["t_h"])
        t0 = data["t_h"][0] - self.dt
        ys = [data["A"]["signal"][i] + data["B"]["signal"][i] for i in range(skip, n)]
        ts = [data["t_h"][i] - t0 for i in range(skip, n)]
        rs = [data["room_c"][i] - 21.0 for i in range(skip, n)]

        def fit(X):
            k = len(X[0])
            ata = [[sum(x[i] * x[j] for x in X) for j in range(k)] for i in range(k)]
            atb = [sum(x[i] * y for x, y in zip(X, ys)) for i in range(k)]
            sol = _solve(ata, atb)
            if sol is None:
                return float("inf"), None
            res = [y - sum(s * xi for s, xi in zip(sol, x)) for x, y in zip(X, ys)]
            return sum(r * r for r in res), res

        def sse_of(X):
            return fit(X)[0]
        sse0, res0 = fit([[1.0, r] for r in rs])
        best = (float("inf"), 1.0)
        tau = 0.2
        while tau <= tau_max:
            sse = sse_of([[1.0, math.exp(-t / tau), r] for t, r in zip(ts, rs)])
            if sse < best[0]:
                best = (sse, tau)
            tau *= 1.1
        # residuals are autocorrelated (ambient wander), so count effective samples only
        rho = 0.0
        if res0:
            num = sum(a * b for a, b in zip(res0, res0[1:]))
            den = sum(a * a for a in res0)
            rho = max(0.0, min(0.95, num / den)) if den > 0 else 0.0
        n_eff = len(ys) * (1 - rho) / (1 + rho)
        dof = max(1.0, n_eff - 4)
        f = (sse0 - best[0]) / 2 / (best[0] / len(ys)) * (dof / len(ys)) if best[0] > 0 else 0.0
        return best[1], f

    def _design(self):
        # (2a) a first argon segment to measure argon noise (no chemistry from vacuum in Ar)
        ar0 = {}

        def keep_ar(d):
            ar0["d"] = d
        yield self._ep(24.0, "Ar", COND_P), keep_ar
        k0 = {c: COND_P / _mean(ar0["d"][c]["signal"][24:]) for c in "AB"}

        def diff_series(d):
            return [d["A"]["signal"][i] * k0["A"] - d["B"]["signal"][i] * k0["B"]
                    for i in range(len(d["t_h"]))]
        ard = diff_series(ar0["d"])[24:]
        hourly = [_mean(ard[i:i + 6]) for i in range(0, len(ard) - 5, 6)]
        sd_day = statistics.stdev(hourly) / math.sqrt(24)  # noise of a 24 h mean

        # (2b) conditioning in H2 at mid power until the A-B drift slope is flat
        means = []
        k_win = 3
        while True:
            got = {}

            def keep_c(d):
                got["d"] = d
            yield self._ep(24.0, "H2", COND_P), keep_c
            means.append(_mean(diff_series(got["d"])))
            if len(means) >= k_win + 1:
                w = means[-k_win:]
                _, slope, _, sxx = _ols(list(range(k_win)), w)
                tol = 2.0 * sd_day / math.sqrt(sxx)
                if abs(slope) < tol or len(means) >= 10:
                    break
        self.log["cond_days"] = len(means)

        # (2c) one gas switch to measure the settling time constant from the step response
        sw = {}

        def keep_sw(d):
            sw["d"] = d
        yield self._ep(48.0, "Ar", COND_P), keep_sw
        tau, f_sw = self._fit_tau(sw["d"], 3, 36.0)
        self.log["tau_switch_fit"] = (round(tau, 2), round(f_sw, 1))
        if f_sw < F_RESOLVED:
            # no slow transient resolved above the noise after the switch: the settling time
            # is the thermal one, measured from a known Joule step in the same gas
            js = {}

            def keep_js(d):
                js["d"] = d
            yield self._ep(8.0, "Ar", COND_P, STEP_W), keep_js
            tau, _ = self._fit_tau(js["d"], 0, 12.0)
        discard = float(math.ceil(3 * tau))
        discard = max(discard, 2.0)
        self.log["tau_h"] = tau

        # plan: reserve the confirmation, then n0 blocks per rung
        n_conf = 2 * M_CONFIRM
        n0 = 0
        while self._can_run((n0 + 1) * len(RUNGS) + n_conf, discard):
            n0 += 1
        fallback = n0 < 2
        if fallback:
            # gas switching too slow for the chopped design: long crossovers, one per rung,
            # with the discard shrunk to whatever lets 2 blocks per rung plus confirmation fit
            while discard > 3.0 and not self._can_run(2 * len(RUNGS) + n_conf, discard):
                discard -= 1.0
            n0 = 2 if self._can_run(2 * len(RUNGS) + n_conf, discard) else 1
        self.log.update(discard_h=discard, n0=n0, fallback=fallback)

        # (5) ladder, climbing upward
        P, D = [], []
        for ri, p in enumerate(RUNGS):
            for j in range(n0):
                if not self._can_run(1 + n_conf, discard):
                    break
                yield from self._block(p, discard, "discover", ri)
                # futility: halfway through the top rung, conditional power of the final test
                if ri == len(RUNGS) - 1 and j == n0 // 2 - 1 and n0 >= 2:
                    blks = [b for b in self.blocks if b["phase"] == "discover"]
                    Dc = self._contrasts(blks)
                    Pc = [b["P"] for b in blks]
                    _, _, stats = self._max_stat(Pc, Dc, RUNGS)
                    if p in stats:
                        s, r, se = stats[p]
                        # se after the remaining blocks shrinks ~ sqrt(n_now/n0)
                        se_final = se * math.sqrt((j + 1) / n0)
                        z = (r - 2.33 * se_final) / se_final
                        cp = 0.5 * math.erfc(-z / math.sqrt(2))
                        others = max((v[0] for k, v in stats.items() if k != p), default=-9)
                        if cp < FUTILITY_CP and others < 1.0:
                            self.log["futility"] = True
                            return
        blks = [b for b in self.blocks if b["phase"] == "discover"]
        D = self._contrasts(blks)
        P = [b["P"] for b in blks]
        rung_ps = sorted(set(P))
        if len(rung_ps) <= N_BLANK:
            return
        pval, ksel, obs, stats = self._discovery_test(P, D, rung_ps)
        self.log.update(p_discover=pval, k_sel=ksel, S=obs)
        if pval >= P_DISCOVER or ksel is None:
            return

        # (6) confirmation: fresh paired blocks at the selected rung and at the lowest rung
        low = RUNGS[0]
        pairs = []
        for i in range(M_CONFIRM):
            if not self._can_run(2, discard):
                break
            order = [ksel, low] if self.rng.random() < 0.5 else [low, ksel]
            ids = {}
            for p in order:
                yield from self._block(p, discard, "confirm", RUNGS.index(p))
                ids[p] = len(self.blocks) - 1
            pairs.append((ids[ksel], ids[low]))
        if len(pairs) < 2:
            return
        Dall = self._contrasts(self.blocks)
        d = [Dall[h] - Dall[l] for h, l in pairs]
        m = len(d)
        obs_c = _mean(d)
        ge = 0
        for mask in range(1 << m):
            s = sum(v if not (mask >> i) & 1 else -v for i, v in enumerate(d))
            if s / m >= obs_c - 1e-12:
                ge += 1
        p_conf = ge / (1 << m)
        frac_pos = sum(v > 0 for v in d) / m
        sigma = statistics.stdev(d) / math.sqrt(m) if m > 1 else 0.0
        self.log.update(p_confirm=p_conf, frac_pos=frac_pos, confirm_mean=obs_c)
        self.result = {"claim": p_conf < P_CONFIRM and frac_pos >= 0.6 and obs_c > 0,
                       "excess_w": obs_c, "sigma_w": sigma}
