"""Surveyor: covariance-intersection fusion of a bone-tracer estimate T and an effort-corrected
CPUE estimate E, with a disagreement veto and cheap verification top-ups.

T (bone tracer): Pleistocene bones travel the same taphonomic path as artefacts (burial, effort,
retention, reporting, depletion), so the ratio of ratios
    R_T = (genuine artefacts_C / bones_C) / (genuine artefacts_A / bones_A) * D_bone
cancels those confounds. Genuine-artefact share per band comes from verification (Dirichlet
draws); D_bone, the unknown band ratio of bone density, is drawn from a log-normal prior
centred on 1. Cores are bought as in the seed design; they feed E's burial correction.

E (effort-corrected CPUE): negative-binomial GLM fitted by IRLS,
    mu_cfy = q_f * E_fc * d_band * exp(-k * cumE_c,y-1)
over reporting fleets, multiplied by the same Dirichlet draws of the genuine share and divided by
the core-measured exposed fraction. T and E share bootstrap indices (cells, Dirichlet, cores), so
their draws are paired.

Fusion: covariance intersection (valid for any T-E correlation), veto on disagreement, calls at
P > 0.8, verification top-ups (20 reports, 70% band C) only while 0.6 < max(P, 1-P) < 0.8 and the
preposterior decision value beats the batch cost.

Interface: see bench.py / NOTES.md.
"""
from __future__ import annotations

import math
import random

Z90 = 1.6449
Z95 = 1.96
LOG_HALF = math.log(0.5)
WRONG_W = 4.0
COST_SCALE = 200000.0
B_T = 2000          # bootstrap draws for T (cheap)
B_E = 120           # paired draws that also refit the GLM
D_BONE_SD = 0.20    # sd of log bone-density band ratio (log-uniform 0.7-1.4 => ~0.2)
TOPUP_CAP = 3000.0
BATCH = 20


def _ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _var(xs):
    m = sum(xs) / len(xs)
    return sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1)


def _robust_var(xs):
    s = sorted(xs)
    n = len(s)
    q = lambda p: s[min(n - 1, max(0, int(p * (n - 1) + 0.5)))]
    iqr_sd = (q(0.8413) - q(0.1587)) / 2
    return max(iqr_sd ** 2, 1e-6)


def _quant(xs, p):
    s = sorted(xs)
    i = p * (len(s) - 1)
    lo = int(math.floor(i))
    hi = min(len(s) - 1, lo + 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


class Surveyor:
    def __init__(self, info: dict):
        self.info = info
        self.costs = info["costs"]
        self.budget = info["budget_usd"]
        self.Y = info["history_years"]
        self.cells = {c["id"]: c for c in info["cells"]}
        self.band_cells = {b: [c["id"] for c in info["cells"] if c["band"] == b] for b in info["bands"]}
        self.spent = 0.0
        self.topup_spent = 0.0
        # verification tallies per cell: [genuine, later, false]
        self.ver = {cid: [0, 0, 0] for cid in self.cells}
        self.cores = {}
        self.queue = self._initial_plan()
        self.phase = "initial"
        self.state = None
        self.rng = random.Random(12345)

    # ------------------------------------------------------------------ data helpers
    def _arte(self, cid):
        return sum(r["artefact_reports"] for r in self.cells[cid]["reports"].values())

    def _bone(self, cid):
        return sum(r["bone_reports"] for r in self.cells[cid]["reports"].values())

    def _effort(self, cid):
        return sum(self.cells[cid]["vms_effort_h_per_yr"].values())

    def _initial_plan(self):
        plan = []
        # stratified verification: about 2/3 of band C reports, a sample of band A reports
        for band, frac, cap in (("C", 2 / 3, 90), ("A", 0.3, 45)):
            cells = [c for c in self.band_cells[band] if self._arte(c) > 0]
            tot = sum(self._arte(c) for c in cells)
            target = min(cap, max(1, int(round(frac * tot)))) if tot else 0
            if band == "A":
                target = max(target, min(tot, 25))
            alloc = {}
            for c in sorted(cells, key=lambda c: -self._arte(c)):
                n = int(math.ceil(target * self._arte(c) / tot)) if tot else 0
                n = min(n, self._arte(c), target - sum(alloc.values()))
                if n > 0:
                    alloc[c] = n
            for c, n in alloc.items():
                plan.append({"action": "verify", "cell": c, "n": int(n)})
        # cores: exposed fraction, most-fished cells; 4 in C, 2 in A
        for band, k in (("C", 4), ("A", 2)):
            for c in sorted(self.band_cells[band], key=lambda c: -self._effort(c))[:k]:
                plan.append({"action": "core", "cell": c})
        return plan

    def _cost_of(self, req):
        a = req["action"]
        if a == "verify":
            return self.costs["verify_report"] * req["n"]
        if a == "core":
            return self.costs["core"]
        return 0.0

    # ------------------------------------------------------------------ action loop
    def _absorb(self, data):
        if not data:
            return
        if "cost_usd_so_far" in data:
            self.spent = float(data["cost_usd_so_far"])
        a = data.get("action")
        if a == "verify":
            v = self.ver[data["cell"]]
            v[0] += data["genuine"]
            v[1] += data["later_period"]
            v[2] += data["false"]
        elif a == "core":
            self.cores[data["cell"]] = float(data["thickness_m"])

    def next_action(self, data):
        self._absorb(data)
        while self.queue:
            req = self.queue.pop(0)
            if self.spent + self._cost_of(req) <= self.budget:
                return req
        # initial purchases done: analyse and consider top-ups
        self.state = self._analyse()
        if self.state["topup_ok"]:
            req = self._topup_request()
            if req is not None:
                return req
        return None

    # ------------------------------------------------------------------ estimation
    def _prop_genuine_draw(self, band, rng):
        g = l = f = 0
        for c in self.band_cells[band]:
            g, l, f = g + self.ver[c][0], l + self.ver[c][1], f + self.ver[c][2]
        x = rng.gammavariate(g + 0.5, 1)
        y = rng.gammavariate(l + f + 0.5, 1)
        return x / (x + y)

    def _ver_counts(self, band):
        g = n = 0
        for c in self.band_cells[band]:
            g += self.ver[c][0]
            n += sum(self.ver[c])
        return g, n

    def _access_draw(self, band, rng, boot=True):
        cored = [c for c in self.band_cells[band] if c in self.cores]
        if not cored:
            return 1.0
        pick = [rng.choice(cored) for _ in cored] if boot else cored
        acc = []
        for c in pick:
            t = self.cores[c] * (math.exp(rng.gauss(0, 0.2)) if boot else 1.0)
            acc.append(math.exp(-t / self.info["burial_scale_m"]))
        return max(sum(acc) / len(acc), 1e-4)

    def _T_from(self, cellsA, cellsC, pgA, pgC, dbone, rng):
        aA = sum(self._arte(c) for c in cellsA)
        bA = sum(self._bone(c) for c in cellsA)
        aC = sum(self._arte(c) for c in cellsC)
        bC = sum(self._bone(c) for c in cellsC)
        aA = rng.gammavariate(aA + 0.5, 1)
        bA = rng.gammavariate(bA + 0.5, 1)
        aC = rng.gammavariate(aC + 0.5, 1)
        bC = rng.gammavariate(bC + 0.5, 1)
        return math.log(pgC * aC / bC) - math.log(pgA * aA / bA) + dbone

    def _glm_rows(self, cellsA, cellsC, fleets):
        """Rows (fleet_index, band_is_C, log_offset, cumE, y) for resampled cells."""
        rows = []
        for band, cells in (("A", cellsA), ("C", cellsC)):
            for c in cells:
                eff = self.cells[c]["vms_effort_h_per_yr"]
                tot = sum(eff.values())
                for fi, f in enumerate(fleets):
                    e = eff[f]
                    if e <= 0:
                        continue
                    ys = self.cells[c]["reports"][f]["artefact_reports_by_year"]
                    for y in range(self.Y):
                        rows.append((fi, 1 if band == "C" else 0, math.log(e), tot * y / 1000.0, ys[y]))
        return rows

    def _fit_glm(self, rows, nf, init=None):
        """NB GLM by IRLS. Params: [log q_f ... , delta_C, k]. Returns (delta_C, k, params)."""
        P = nf + 2
        beta = list(init) if init else [0.0] * P
        if not init:
            tot = sum(r[4] for r in rows) + 0.5
            off = sum(math.exp(r[2]) for r in rows)
            beta[:nf] = [math.log(tot / off)] * nf
        theta = 1.0  # NB size; refreshed by moments
        for it in range(25):
            XtWX = [[0.0] * P for _ in range(P)]
            XtWz = [0.0] * P
            pear = 0.0
            for fi, isC, off, cum, yv in rows:
                eta = beta[fi] + beta[nf] * isC - beta[nf + 1] * cum + off
                eta = max(-30, min(30, eta))
                mu = math.exp(eta)
                w = mu / (1 + mu / theta)
                z = (eta - off) + (yv - mu) / mu
                x = [(fi, 1.0)]
                if isC:
                    x.append((nf, 1.0))
                x.append((nf + 1, -cum))
                for i, xi in x:
                    XtWz[i] += w * xi * z
                    for j, xj in x:
                        XtWX[i][j] += w * xi * xj
                pear += (yv - mu) ** 2 / (mu * (1 + mu / theta))
            for i in range(P):
                XtWX[i][i] += 1e-6 + (1e-2 if i == nf + 1 else 0)
            new = _solve(XtWX, XtWz)
            if new is None:
                break
            new[nf + 1] = max(new[nf + 1], 0.0)  # depletion cannot add artefacts
            diff = max(abs(a - b) for a, b in zip(new, beta))
            beta = new
            # moment update of theta
            mus = []
            num = den = 0.0
            for fi, isC, off, cum, yv in rows:
                eta = max(-30, min(30, beta[fi] + beta[nf] * isC - beta[nf + 1] * cum + off))
                mu = math.exp(eta)
                num += (yv - mu) ** 2 - mu
                den += mu * mu
            phi = max(num / den, 1e-3) if den > 0 else 1e-3
            theta = 1.0 / phi
            if diff < 1e-5 and it > 2:
                break
        return beta[nf], beta[nf + 1], beta

    def _analyse(self):
        rng = random.Random(777)
        A, C = self.band_cells["A"], self.band_cells["C"]
        fleets = [f for f in self.info["fleets"]
                  if sum(self.cells[c]["reports"][f]["artefact_reports"] for c in self.cells) > 0]
        nf = len(fleets)
        # point fit of E
        rows0 = self._glm_rows(A, C, fleets)
        d0, k0, beta0 = self._fit_glm(rows0, nf)
        draws_T, draws_E, draws_Tp = [], [], []
        for b in range(B_T):
            cA = [rng.choice(A) for _ in A]
            cC = [rng.choice(C) for _ in C]
            pgA = self._prop_genuine_draw("A", rng)
            pgC = self._prop_genuine_draw("C", rng)
            db = rng.gauss(0, D_BONE_SD)
            t = self._T_from(cA, cC, pgA, pgC, db, rng)
            draws_T.append(t)
            if b < B_E:
                accA = self._access_draw("A", rng)
                accC = self._access_draw("C", rng)
                rows = self._glm_rows(cA, cC, fleets)
                d, k, _ = self._fit_glm(rows, nf, init=beta0)
                draws_E.append(d + math.log(pgC / pgA) - math.log(accC / accA))
                draws_Tp.append(t)
        # point estimates
        gA, nA = self._ver_counts("A")
        gC, nC = self._ver_counts("C")
        pgA0, pgC0 = (gA + 0.5) / (nA + 1), (gC + 0.5) / (nC + 1)
        aA = sum(self._arte(c) for c in A) + 0.5
        bA = sum(self._bone(c) for c in A) + 0.5
        aC = sum(self._arte(c) for c in C) + 0.5
        bC = sum(self._bone(c) for c in C) + 0.5
        mT = math.log(pgC0 * aC / bC) - math.log(pgA0 * aA / bA)
        accA0 = self._access_draw("A", rng, boot=False)
        accC0 = self._access_draw("C", rng, boot=False)
        mE = d0 + math.log(pgC0 / pgA0) - math.log(accC0 / accA0)
        VT = _robust_var(draws_T)
        VE = _robust_var(draws_E)
        T_lo, T_hi = _quant(draws_T, 0.025), _quant(draws_T, 0.975)

        # covariance intersection
        best = None
        for i in range(21):
            w = i / 20
            inv = w / VT + (1 - w) / VE
            V = 1 / inv
            if best is None or V < best[0] - 1e-15:
                best = (V, w)
        V, w = best
        m = V * (w * mT / VT + (1 - w) * mE / VE)

        PT_sparse = _ncdf((LOG_HALF - mT) / math.sqrt(VT))
        PE_sparse = _ncdf((LOG_HALF - mE) / math.sqrt(VE))
        P_sparse = _ncdf((LOG_HALF - m) / math.sqrt(V))

        # disagreement veto from paired draws
        deltas = [t - e for t, e in zip(draws_Tp, draws_E)]
        dlt = mT - mE
        vd = _robust_var(deltas)
        z2 = dlt * dlt / vd
        opposite = (mT - LOG_HALF) * (mE - LOG_HALF) < 0
        strong = max(PT_sparse, 1 - PT_sparse) > 0.7 or max(PE_sparse, 1 - PE_sparse) > 0.7
        veto = z2 > 3.84 or (opposite and strong)

        if veto:
            call = "undetermined"
            est = mT
            infl = dlt * dlt / 4
            sd = math.sqrt(VT + infl)
            lo = min(T_lo, mT - Z95 * sd)
            hi = max(T_hi, mT + Z95 * sd)
        else:
            est = m
            # union of CI-fused interval and T's own bootstrap interval
            lo = min(m - Z95 * math.sqrt(V), T_lo)
            hi = max(m + Z95 * math.sqrt(V), T_hi)
            if P_sparse > 0.8 and PT_sparse >= 0.6:
                call = "deep_sparse"
            elif 1 - P_sparse > 0.8 and 1 - PT_sparse >= 0.6:
                call = "no_deficit"
            else:
                call = "undetermined"
        pmax = max(P_sparse, 1 - P_sparse)
        topup_ok = (not veto) and 0.6 < pmax < 0.8
        return {"m": m, "V": V, "w": w, "mT": mT, "VT": VT, "mE": mE, "VE": VE,
                "est": est, "lo": lo, "hi": hi, "call": call, "veto": veto,
                "P": P_sparse, "topup_ok": topup_ok, "pgA": pgA0, "pgC": pgC0,
                "nA": nA, "nC": nC, "k": k0, "z2": z2}

    # ------------------------------------------------------------------ top-ups
    def _decision_value(self, m, V):
        p = _ncdf((LOG_HALF - m) / math.sqrt(V))
        return max(0.0, p - WRONG_W * (1 - p), (1 - p) - WRONG_W * p)

    def _preposterior(self, m, V, Vnew):
        """Expected decision value after the posterior variance drops from V to Vnew."""
        s = math.sqrt(max(V - Vnew, 0.0))
        if s <= 0:
            return self._decision_value(m, V)
        # Gauss-Hermite-ish: 21-point grid over N(m, s^2)
        tot = wsum = 0.0
        for i in range(-10, 11):
            x = i * 0.4
            wt = math.exp(-x * x / 2)
            tot += wt * self._decision_value(m + s * x, Vnew)
            wsum += wt
        return tot / wsum

    def _topup_request(self):
        st = self.state
        cost = BATCH * self.costs["verify_report"]
        if self.topup_spent + cost > TOPUP_CAP + 1e-9 or self.spent + cost > self.budget:
            return None
        nC_add, nA_add = int(round(0.7 * BATCH)), BATCH - int(round(0.7 * BATCH))
        # delta method on Dirichlet: var(log p) ~ (1-p)/(p (n+1))
        def dv(p, n, add):
            p = min(max(p, 1e-3), 1 - 1e-3)
            return (1 - p) / p * (1 / (n + 1) - 1 / (n + 1 + add))
        dlog = dv(st["pgC"], st["nC"], nC_add) + dv(st["pgA"], st["nA"], nA_add)
        VT2 = max(st["VT"] - dlog, 1e-6)
        VE2 = max(st["VE"] - dlog, 1e-6)
        Vnew = min(1 / (w / 20 / VT2 + (1 - w / 20) / VE2) for w in range(21))
        Vnew = min(Vnew, st["V"])
        gain = self._preposterior(st["m"], st["V"], Vnew) - self._decision_value(st["m"], st["V"])
        if gain * COST_SCALE <= cost:
            return None
        # pick cells: most-reported cells in each band (sampling restarts per call)
        req = self._pick_cell("C", nC_add) or self._pick_cell("A", nA_add)
        if req is None:
            return None
        self.topup_spent += req["n"] * self.costs["verify_report"]
        # remaining part of the batch goes to the next call(s) via queue
        if req["cell"][0] == "C":
            other = self._pick_cell("A", nA_add)
            if other:
                self.topup_spent += other["n"] * self.costs["verify_report"]
                self.queue.append(other)
        return req

    def _pick_cell(self, band, n):
        cells = [c for c in self.band_cells[band] if self._arte(c) > 0]
        if not cells or n <= 0:
            return None
        # cell with most reports per verification already done
        c = max(cells, key=lambda c: self._arte(c) / (1 + sum(self.ver[c])))
        return {"action": "verify", "cell": c, "n": int(n)}

    # ------------------------------------------------------------------ conclusion
    def conclude(self) -> dict:
        if self.state is None:
            self.state = self._analyse()
        st = self.state
        ratio = math.exp(max(-20, min(20, st["est"])))
        lo = math.exp(max(-20, min(20, st["lo"])))
        hi = math.exp(max(-20, min(20, st["hi"])))
        lo, hi = min(lo, ratio), max(hi, ratio)
        return {"ratio": ratio, "ci": [lo, hi], "call": st["call"]}


def _solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i]))
        if abs(M[p][i]) < 1e-12:
            return None
        M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                if f:
                    for c in range(i, n + 1):
                        M[r][c] -= f * M[i][c]
    return [M[i][n] / M[i][i] for i in range(n)]
