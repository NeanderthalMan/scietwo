"""Isothermal power-compensation servo calorimetry (see the idea in the task statement).

Each cell is run in closed loop: the solver's PI controller sets every 1-hour epoch's DC input
power so that the cell's (ambient-corrected) temperature reading holds a setpoint. The
setpoint is stepped up a ladder of 8 rungs (required power ~25 W .. ~59 W), back down, and up
again. A heat source on the treated wire appears directly as *less electricity needed* at the
same temperature. A source that switches on above an input-power threshold appears as a
downward step in the treated cell's "required power vs setpoint" curve (and, near threshold, as
a bistable toggling of the servo power).

Pipeline:
  1. Equipment: isoperibolic cells, DC drive, a second (true-RMS) meter per cell; the room
     probe is part of the instrument data. (No second thermocouple is available in this lab.)
  2. 1 day in argon, open loop, with a power step: gives each cell's static gain (K per W),
     the first-epoch step fraction (used to tune the PI gains) and the ambient coefficient.
  3. H2 loading at a low setpoint until the drift of required power flattens; discarded.
  4. Ladder up / down / up (an extra down+up pair only when the evidence is ambiguous). Each rung
     is held until the servo error stays in the noise band for 3 epochs, then 18 epochs are
     kept.
  5. Statistic: per rung, mean required power. Fit each cell with a smooth loss curve
     (1, S, S^2, S^4) plus a thermocouple-drift term S*t and the room temperature; D = treated
     residual - control residual. One-sided sup-Wald for a downward step at an unknown rung
     boundary; null from a moving-block bootstrap of within-rung D fluctuations. Second
     fingerprint: treated/control within-rung servo-power variance ratio at the rung above the
     step. Fisher-combined.
  6. Replication gate: the per-sweep step location on both up-ladders within +-1 rung of the
     pooled one, and the down-ladder step negative.
  7. Sequential stop: after the first up-sweep, bootstrap p > 0.5 => stop, no claim.
  8. Magnitude: step size from the replication sweeps only.
"""
from __future__ import annotations

import math
import random
import statistics

EPOCH_H = 1.0
LADDER_W = [25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 55.0, 59.3]
SETTLE_N = 3
SETTLE_MAX = 12
MEASURE_N = 18
ALPHA = 0.01
N_BOOT = 999
BLOCK = 6


# ----------------------------------------------------------------------------- linear algebra
def _solve(a, b):
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError("singular")
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                if f:
                    for k in range(c, n + 1):
                        m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inv(a):
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


class OLS:
    """Precomputed projection for a fixed design: beta = H y."""

    def __init__(self, X):
        self.X = X
        p = len(X[0])
        xtx = [[sum(r[i] * r[j] for r in X) for j in range(p)] for i in range(p)]
        self.inv = _inv(xtx)
        self.H = [[sum(self.inv[i][k] * r[k] for k in range(p)) for r in X] for i in range(p)]
        self.n, self.p = len(X), p

    def fit(self, y):
        beta = [sum(h * v for h, v in zip(row, y)) for row in self.H]
        res = [v - sum(b * x for b, x in zip(beta, r)) for v, r in zip(y, self.X)]
        s2 = sum(e * e for e in res) / max(1, self.n - self.p)
        return beta, res, s2

    def tstat(self, y, j):
        beta, _, s2 = self.fit(y)
        se = math.sqrt(max(s2 * self.inv[j][j], 1e-30))
        return beta[j] / se, beta[j], se


def _mean(x):
    return sum(x) / len(x)


def _fisher(p1, p2):
    x = -2 * (math.log(p1) + math.log(p2))
    return math.exp(-x / 2) * (1 + x / 2)


def _var(x):
    return statistics.variance(x) if len(x) > 1 else 0.0


# ----------------------------------------------------------------------------- experimenter
class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.max_h = info["max_days"] * 24 - 2
        self.t_h = 0.0
        self.issued: list[dict] = []  # metadata of each epoch we asked for
        self.epochs: list[dict] = []  # per-epoch summaries (with metadata)
        self.phase = "argon"
        self.argon_plan = [30.0] * 12 + [42.0] * 12
        self.P = {"A": 30.0, "B": 30.0}
        self.G = {}  # K per W
        self.c_amb = {"A": 0.0, "B": 0.0}
        self.Kp = {}
        self.Ki = {}
        self.integ = {"A": 0.0, "B": 0.0}
        self.Pff = {"A": 0.0, "B": 0.0}
        self.S_set = {"A": 0.0, "B": 0.0}
        self.band = 2.0
        self.load_start = None
        self.sweeps: list[tuple[str, list[int]]] = []
        self.sweep_i = 0
        self.rung_i = 0
        self.rung_id = -1
        self.rung_ep = 0
        self.settle_ct = 0
        self.measuring = False
        self.meas_ct = 0
        self.extra_done = False
        self.early_stop = False
        self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}

    def setup(self) -> dict:
        return {"calorimeter": "isoperibolic", "drive": "dc", "second_meter": True,
                "ref_heater": False}

    # ------------------------------------------------------------------ helpers
    def _summ(self, data, meta):
        room = _mean(data["room_c"]) - self.info.get("nominal_room_c", 21.0)
        e = dict(meta)
        e["t"] = data["t_h"][-1]
        e["room"] = room
        for c in "AB":
            p = [v for v in data[c]["p2_w"] if v is not None] or data[c]["p1_w"]
            e["P" + c] = _mean(p)
            e["S" + c] = _mean(data[c]["signal"])
            e["Sc" + c] = e["S" + c] - self.c_amb[c] * room
        return e

    def _epoch(self, gas, wire_a="treated", wire_b="untreated"):
        return {"hours": EPOCH_H,
                "A": {"gas": gas, "wire": wire_a, "power_w": round(self.P["A"], 4), "cal_w": 0.0},
                "B": {"gas": gas, "wire": wire_b, "power_w": round(self.P["B"], 4), "cal_w": 0.0}}

    def _servo(self, e):
        """PI update from the last epoch's ambient-corrected reading."""
        errs = {}
        for c in "AB":
            err = self.S_set[c] - (e["S" + c] - self.c_amb[c] * e["room"])
            errs[c] = err
            p_new = self.Pff[c] + self.Kp[c] * err + self.Ki[c] * (self.integ[c] + err)
            if 0.0 < p_new < 60.0 or (p_new >= 60.0 and err < 0) or (p_new <= 0 and err > 0):
                self.integ[c] += err  # anti-windup
            p_new = self.Pff[c] + self.Kp[c] * err + self.Ki[c] * self.integ[c]
            self.P[c] = min(60.0, max(1.0, p_new))
        return errs

    def _set_setpoint(self, S_new):
        """Bumpless setpoint change with feed-forward from the H2 gain."""
        for c in "AB":
            dS = S_new - self.S_set[c]
            p_now = self.Pff[c] + self.Ki[c] * self.integ[c]
            self.Pff[c] = p_now + dS / self.G[c]
            self.integ[c] = 0.0
            self.S_set[c] = S_new
            self.P[c] = min(60.0, max(1.0, self.Pff[c]))

    # ------------------------------------------------------------------ main loop
    def next_epoch(self, data):
        if data is not None:
            meta = self.issued[len(self.epochs)]
            e = self._summ(data, meta)
            self.epochs.append(e)
            self.t_h = e["t"]
            self._after(e)
        if self.phase == "done":
            return None
        if self.t_h + EPOCH_H > self.max_h:
            self._finish()
            return None
        return self._issue()

    def _issue(self):
        if self.phase == "argon":
            i = len(self.issued)
            self.P = {"A": self.argon_plan[i], "B": self.argon_plan[i]}
            self.issued.append({"phase": "argon", "i": i})
            return self._epoch("Ar")
        if self.phase == "load":
            self.issued.append({"phase": "load"})
            return self._epoch("H2")
        sname, levels = self.sweeps[self.sweep_i]
        self.issued.append({"phase": "ladder", "sweep": self.sweep_i, "sname": sname,
                            "level": levels[self.rung_i], "rung": self.rung_id,
                            "meas": self.measuring})
        return self._epoch("H2")

    def _after(self, e):
        if self.phase == "argon":
            if e["i"] == len(self.argon_plan) - 1:
                self._tune()
                self.phase = "load"
                self.load_start = len(self.epochs)
            return
        errs = self._servo(e)
        if self.phase == "load":
            self._check_loaded()
            return
        # ladder
        self.rung_ep += 1
        if not self.measuring:
            ok = all(abs(v) < self.band for v in errs.values())
            self.settle_ct = self.settle_ct + 1 if ok else 0
            if self.settle_ct >= SETTLE_N or self.rung_ep >= SETTLE_MAX:
                self.measuring = True
                self.meas_ct = 0
        elif e["meas"]:
            self.meas_ct += 1
            if self.meas_ct >= MEASURE_N:
                self._next_rung()

    def _tune(self):
        a = [e for e in self.epochs if e["phase"] == "argon"]
        lo, hi = a[4:12], a[16:24]
        sd = []
        for c in "AB":
            # ambient coefficient: S = m_step + c*room over settled epochs
            X = [[1.0, 0.0, e["room"]] for e in lo] + [[0.0, 1.0, e["room"]] for e in hi]
            y = [e["S" + c] for e in lo + hi]
            try:
                fit = OLS(X)
                beta, res, s2 = fit.fit(y)
                cam = beta[2] if abs(beta[2]) < 8 else 0.0
                sd.append(math.sqrt(s2))
            except ValueError:
                cam = 0.0
                sd.append(1.0)
            self.c_amb[c] = cam
            s_lo = _mean([e["S" + c] - cam * e["room"] for e in lo])
            s_hi = _mean([e["S" + c] - cam * e["room"] for e in hi])
            p_lo = _mean([e["P" + c] for e in lo])
            p_hi = _mean([e["P" + c] for e in hi])
            G = max(1.0, (s_hi - s_lo) / max(1e-6, p_hi - p_lo))
            self.G[c] = G
            # step response: fraction of the step seen in the first epoch after it
            s1 = a[12]["S" + c] - cam * a[12]["room"]
            f1 = min(0.95, max(0.2, (s1 - s_lo) / max(1e-6, s_hi - s_lo)))
            # PI tuning from the step response: proportional part covers the lag,
            # integral part corrects a fraction of the remaining error per epoch.
            self.Ki[c] = 0.5 * f1 / G
            self.Kp[c] = 0.3 * (1 - f1) / G
        self.band = max(1.5, 2.5 * _mean(sd))
        # loading setpoint: low power (~25 W in H2, guessing H2 conducts ~15% better)
        s_low = 25.0 * min(self.G.values()) / 1.15
        for c in "AB":
            self.integ[c] = 0.0
            self.S_set[c] = s_low
            self.Pff[c] = 25.0
            self.P[c] = 25.0

    def _check_loaded(self):
        ld = self.epochs[self.load_start:]
        n = len(ld)
        if n < 36:
            return
        flat = True
        for c in "AB":
            a = _mean([e["P" + c] for e in ld[-24:-12]])
            b = _mean([e["P" + c] for e in ld[-12:]])
            if abs(b - a) > 0.08:
                flat = False
        if flat or n >= 144:
            for c in "AB":
                tail = ld[-12:]
                self.G[c] = _mean([e["S" + c] - self.c_amb[c] * e["room"] for e in tail]) / \
                    _mean([e["P" + c] for e in tail])
            self.sweeps = [("up", list(range(8))), ("down", list(range(6, -1, -1))),
                           ("up", list(range(1, 8)))]
            self.phase = "ladder"
            self.sweep_i = 0
            self.rung_i = -1
            self._next_rung()

    def _next_rung(self):
        self.rung_i += 1
        _, levels = self.sweeps[self.sweep_i]
        if self.rung_i >= len(levels):
            if not self._end_of_sweep():
                return
            _, levels = self.sweeps[self.sweep_i]
            self.rung_i = 0
            if self.sweeps[self.sweep_i][0] == "up":
                self._refresh_gain()
        self.rung_id += 1
        self.rung_ep = 0
        self.settle_ct = 0
        self.measuring = False
        lvl = levels[self.rung_i]
        self._set_setpoint(LADDER_W[lvl] * self.G["A"])

    def _refresh_gain(self):
        """Re-derive the treated cell's gain from the last (lowest) rung before climbing."""
        rows = [e for e in self.epochs if e["phase"] == "ladder" and e["meas"]
                and e["rung"] == self.rung_id]
        if rows:
            for c in "AB":
                self.G[c] = _mean([e["Sc" + c] for e in rows]) / _mean([e["P" + c] for e in rows])

    def _end_of_sweep(self):
        """Called after a sweep. Returns True to continue with the next sweep."""
        done = self.sweep_i + 1
        if done == 1:
            p, _ = self._first_sweep_test()
            if p > 0.5:
                self.early_stop = True
                self._finish()
                return False
        if done >= len(self.sweeps):
            res = self._analyse()
            ambiguous = (res["p"] < 0.1 and not (res["p"] < ALPHA and res["gate"])) or \
                (ALPHA <= res["p_comb"] < 0.1)
            budget_h = (len(self.sweeps[1][1]) + len(self.sweeps[2][1])) * 24
            if ambiguous and not self.extra_done and self.t_h + budget_h < self.max_h:
                self.extra_done = True
                self.sweeps += [("down", list(range(6, -1, -1))), ("up", list(range(1, 8)))]
            else:
                self._finish(res)
                return False
        self.sweep_i += 1
        return True

    def _finish(self, res=None):
        self.phase = "done"
        if self.early_stop:
            self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
            return
        if res is None:
            try:
                res = self._analyse()
            except Exception:
                res = None
        if res is None:
            self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
            return
        claim = res["p_comb"] < ALPHA and res["gate"]
        self.result = {"claim": bool(claim), "excess_w": res["mag"], "sigma_w": res["mag_se"]}

    def conclude(self) -> dict:
        if self.phase != "done":
            self._finish()
        return self.result

    # ------------------------------------------------------------------ analysis
    def _rungs(self, sweeps=None):
        by = {}
        for e in self.epochs:
            if e["phase"] == "ladder" and e["meas"] and (sweeps is None or e["sweep"] in sweeps):
                by.setdefault(e["rung"], []).append(e)
        out = []
        for rid in sorted(by):
            es = by[rid]
            if len(es) < 4:
                continue
            r = {"rung": rid, "level": es[0]["level"], "sweep": es[0]["sweep"],
                 "sname": es[0]["sname"], "n": len(es),
                 "t": _mean([e["t"] for e in es]) / 24.0, "room": _mean([e["room"] for e in es])}
            for c in "AB":
                r["P" + c] = _mean([e["P" + c] for e in es])
                r["S" + c] = _mean([e["S" + c] for e in es])
                r["v" + c] = _var([e["P" + c] for e in es])
            # within-rung D fluctuations (for the block bootstrap)
            mA, mB = r["PA"], r["PB"]
            r["d"] = [(e["PA"] - mA) - (e["PB"] - mB) for e in es]
            r["eA"] = [e["PA"] - mA for e in es]
            r["eB"] = [e["PB"] - mB for e in es]
            out.append(r)
        return out

    @staticmethod
    def _basis(r, c, full, s0):
        z = r["S" + c] / s0
        row = [1.0, z, z * z]
        if full:
            row += [z ** 4, z * r["t"], r["room"]]
        return row

    def _Y(self, rows, full):
        """Treated required power minus the control's residual from its smooth fit."""
        s0 = max(max(r["SA"], r["SB"]) for r in rows)
        XB = [self._basis(r, "B", full, s0) for r in rows]
        _, resB, _ = OLS(XB).fit([r["PB"] for r in rows])
        y = [r["PA"] - rb for r, rb in zip(rows, resB)]
        XA = [self._basis(r, "A", full, s0) for r in rows]
        return y, XA

    def _supwald(self, rows, full, rng, nboot=N_BOOT):
        y, XA = self._Y(rows, full)
        levels = sorted({r["level"] for r in rows})
        cands = []
        for j in levels[2:]:
            X = [x + [1.0 if r["level"] >= j else 0.0] for x, r in zip(XA, rows)]
            try:
                cands.append((j, OLS(X)))
            except ValueError:
                pass
        if not cands:
            return 1.0, None, 0.0
        stats = [(-ols.tstat(y, len(XA[0]))[0], j) for j, ols in cands]
        stat, jbest = max(stats)
        # null fit (no step) and block bootstrap of within-rung D fluctuations
        null = OLS(XA)
        b0, _, _ = null.fit(y)
        yhat = [sum(b * x for b, x in zip(b0, row)) for row in XA]
        series = [r["d"] for r in rows if len(r["d"]) >= BLOCK]
        ge = 0
        for _ in range(nboot):
            ys = []
            for r, yh in zip(rows, yhat):
                draws = []
                while len(draws) < r["n"]:
                    s = rng.choice(series)
                    st = rng.randrange(0, len(s) - BLOCK + 1)
                    draws.extend(s[st:st + BLOCK])
                ys.append(yh + _mean(draws[:r["n"]]))
            sb = max(-ols.tstat(ys, len(XA[0]))[0] for _, ols in cands)
            if sb >= stat:
                ge += 1
        return (1 + ge) / (nboot + 1), jbest, stat

    def _first_sweep_test(self):
        rows = self._rungs({0})
        rng = random.Random(len(rows) * 7919 + 17)
        try:
            p, j, _ = self._supwald(rows, False, rng, 499)
        except ValueError:
            return 0.0, None
        if j is None:
            return p, j
        return _fisher(p, self._var_test(rows, j, rng, 499)), j

    @staticmethod
    def _var_test(rows, j, rng, nboot=N_BOOT):
        """Treated/control within-rung servo-power variance ratio at the rung above the step,
        against a block bootstrap of the within-rung fluctuations of the rungs well below it."""
        obs_rows = [r for r in rows if r["level"] == j]
        ref = [r for r in rows if r["level"] < j - 1] or [r for r in rows if r["level"] < j]
        ref = [r for r in ref if r["n"] >= BLOCK]
        if not obs_rows or not ref:
            return 1.0

        # a cell pinned at the 60 W clip shows no servo variance; floor the control's
        # variance at its typical (median) reference-rung value so clipping cannot fake a ratio
        vb_floor = statistics.median([r["vB"] for r in ref])

        def lr(va, vb):
            return math.log((va + 1e-9) / (max(vb, vb_floor) + 1e-9))

        obs = _mean([lr(r["vA"], r["vB"]) for r in obs_rows])
        series = [(r["eA"], r["eB"]) for r in ref]
        ge = 0
        for _ in range(nboot):
            vals = []
            for r in obs_rows:
                da, db = [], []
                while len(da) < r["n"]:
                    sa, sb = rng.choice(series)
                    st = rng.randrange(0, len(sa) - BLOCK + 1)
                    da.extend(sa[st:st + BLOCK])
                    db.extend(sb[st:st + BLOCK])
                vals.append(lr(_var(da[:r["n"]]), _var(db[:r["n"]])))
            if _mean(vals) >= obs:
                ge += 1
        return (1 + ge) / (nboot + 1)

    def _sweep_break(self, rows):
        """Best downward-step location within one sweep, and its t value."""
        y, XA = self._Y(rows, False)
        XA = [x[:2] for x in XA]
        best = None
        for j in sorted({r["level"] for r in rows})[1:]:
            X = [x + [1.0 if r["level"] >= j else 0.0] for x, r in zip(XA, rows)]
            try:
                t = -OLS(X).tstat(y, 2)[0]
            except ValueError:
                continue
            if best is None or t > best[0]:
                best = (t, j)
        return best

    def _sweep_sign(self, rows, j):
        y, XA = self._Y(rows, False)
        XA = [x[:2] for x in XA]
        X = [x + [1.0 if r["level"] >= j else 0.0] for x, r in zip(XA, rows)]
        try:
            return OLS(X).tstat(y, 2)[1]
        except ValueError:
            return 0.0

    def _analyse(self):
        rows = self._rungs()
        rng = random.Random(len(rows) * 104729 + 3)
        p, j, stat = self._supwald(rows, True, rng)
        res = {"p": p, "j": j, "p_comb": 1.0, "gate": False, "mag": 0.0, "mag_se": 0.0}
        if j is None:
            return res
        p_var = self._var_test(rows, j, rng)
        res["p_comb"] = _fisher(p, p_var)
        res["p_var"] = p_var
        # replication gate
        nsw = len({r["sweep"] for r in rows})
        ups_ok, downs_ok = [], []
        for s in range(nsw):
            sr = [r for r in rows if r["sweep"] == s]
            if len({r["level"] for r in sr}) < 3:
                continue
            if sr[0]["sname"] == "up":
                b = self._sweep_break(sr)
                ups_ok.append(b is not None and abs(b[1] - j) <= 1)
            else:
                # the descent starts from the top rung of the preceding climb
                prev = [r for r in rows if r["sweep"] == s - 1]
                top = [r for r in prev if r["level"] == max(x["level"] for x in prev)]
                downs_ok.append(self._sweep_sign(top + sr, j) < 0)
        res["gate"] = sum(ups_ok) >= 2 and ups_ok[0] and bool(downs_ok) and all(downs_ok)
        # magnitude from the replication sweeps (all but the first up-sweep)
        y, XA = self._Y(rows, True)
        X = [x + [1.0 if (r["level"] >= j and r["sweep"] == 0) else 0.0,
                  1.0 if (r["level"] >= j and r["sweep"] != 0) else 0.0]
             for x, r in zip(XA, rows)]
        try:
            _, beta, se = OLS(X).tstat(y, len(X[0]) - 1)
            res["mag"], res["mag_se"] = -beta, se
        except ValueError:
            pass
        return res
