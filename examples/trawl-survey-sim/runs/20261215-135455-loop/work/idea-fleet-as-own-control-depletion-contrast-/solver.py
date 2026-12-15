"""Fleet-as-own-control depletion contrast with sequential value-of-information purchases.

1. Per cell and fleet, VMS effort -> swept-area exposure with depletion. The stock in a cell
   decays with the cumulative effort of *all* fleets (VMS sees the non-reporting fleet too), so the
   removal model is written against cumulative effort (DeLury form of the Leslie removal model):
       E[reports_fct] = q_f r_f * D_c * A * (1 - exp(-k E_cf)) * exp(-k * cumE_c,t)
   k (swept area x retention / cell area) is the scalar depletion coefficient, profiled on a grid
   by Poisson likelihood with band-x-fleet nuisance levels; overdispersion (NB-style phi) comes from
   cell-to-cell Pearson residuals.
2. Within each fleet, log(D_C / D_A) = log(R_fC / X_fC) - log(R_fA / X_fA): q_f r_f cancels.
3. Fleets with near-zero reports are dropped; fleet log-ratios are combined by inverse variance;
   Cochran's Q widens the interval when fleets disagree.
4. Every A or C cell adjoins band B, so there are no "core" cells away from a boundary; band
   leakage of misplaced reports enters as a sensitivity variance component instead.
5. Parametric bootstrap over VMS error (lognormal sd 0.3), NB counts, the depletion grid, burial
   (thickness posterior from cores) and genuine-report fractions (Beta posterior from verification).
6. Purchases are chosen sequentially by expected value of information under a Gaussian
   preposterior: right call +1, wrong -4, cost/200000. Packages (cores per band, verification per
   band, an ROV pair) are scored jointly; the first action of the best package with positive net
   value is bought, then everything is recomputed.
7. ratio = bootstrap median, ci = 90% bootstrap interval, call only if P(correct side of 0.5) > 0.8.
"""
from __future__ import annotations

import math
import random

LOG_HALF = math.log(0.5)
WRONG = 4.0
COST_SCALE = 200000.0
VMS_SIGMA = 0.3
N_DRAWS = 300
# burial model (generic assumptions, not read from the simulator)
T_GRID = [math.exp(math.log(0.02) + i * (math.log(1.8) - math.log(0.02)) / 59) for i in range(60)]
CELL_SD = 0.3      # assumed log-scatter of thickness between cells of a band
CORE_SD = 0.2      # assumed log measurement error of a core
LEAK = 0.05        # assumed share of a band's reports logged in the adjacent band (sensitivity only)
GH = [(-3.4361591188, 7.64043285523e-06), (-2.53273167423, 0.00134364574678),
      (-1.7566836493, 0.0338743944555), (-1.03661082979, 0.240138611082),
      (-0.342901327224, 0.610862633735), (0.342901327224, 0.610862633735),
      (1.03661082979, 0.240138611082), (1.7566836493, 0.0338743944555),
      (2.53273167423, 0.00134364574678), (3.4361591188, 7.64043285523e-06)]


def phi_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def trigamma(x):
    s = 0.0
    while x < 6:
        s += 1 / (x * x)
        x += 1
    x2 = 1 / (x * x)
    return s + 1 / x + x2 / 2 + (1 / x ** 3) * (1 / 6 - x2 * (1 / 30 - x2 / 42))


def utility(p_sparse):
    return max(p_sparse - WRONG * (1 - p_sparse), (1 - p_sparse) - WRONG * p_sparse, 0.0)


def gauss_value(m, v):
    return utility(phi_cdf((LOG_HALF - m) / math.sqrt(max(v, 1e-9))))


class Surveyor:
    def __init__(self, info: dict):
        self.info = info
        self.rng = random.Random(12345)
        self.Y = info["history_years"]
        self.fleets = list(info["fleets"])
        self.sw = info["swept_km2_per_h"]
        self.bscale = info["burial_scale_m"]
        self.budget = info["budget_usd"]
        self.costs = info["costs"]
        self.spent = 0.0
        self.cells = {b: [c for c in info["cells"] if c["band"] == b] for b in ("A", "B", "C")}
        self.cell_by_id = {c["id"]: c for c in info["cells"]}
        self.cores = {}          # cell -> measured thickness
        self.verified = {}       # cell -> (checked, genuine)
        self.rov = {}            # cell -> count
        self.plan = []
        self._fit_depletion()
        self._update()

    # ---------------------------------------------------------------- depletion fit
    def _exposure(self, k, cell, f, eff_scale=1.0):
        """Per-year exposure A * p_cf * S_ct for cell and fleet at depletion coefficient k."""
        E = cell["vms_effort_h_per_yr"]
        etot = sum(E.values())
        p = 1 - math.exp(-k * E[f] * eff_scale)
        A = cell["area_km2"]
        return [A * p * math.exp(-k * t * etot) for t in range(self.Y)]

    def _fit_depletion(self):
        A = self.cells["A"][0]["area_km2"]
        self.kgrid = [self.sw * math.exp(math.log(0.01) + i * (math.log(1.0) - math.log(0.01)) / 29) / A
                      for i in range(30)]
        R = {}
        for b in ("A", "B", "C"):
            for f in self.fleets:
                R[f, b] = [sum(c["reports"][f]["artefact_reports_by_year"][t] for c in self.cells[b])
                           for t in range(self.Y)]
        # fleets with near-zero reports in both bands carry no information
        self.keep = [f for f in self.fleets if sum(R[f, "A"]) + sum(R[f, "C"]) >= 5]
        self.R = R
        lls = []
        for k in self.kgrid:
            ll = 0.0
            for f in self.keep:
                for b in ("A", "B", "C"):
                    X = [0.0] * self.Y
                    for c in self.cells[b]:
                        for t, x in enumerate(self._exposure(k, c, f)):
                            X[t] += x
                    sx, sr = sum(X), sum(R[f, b])
                    if sx <= 0 or sr <= 0:
                        continue
                    th = sr / sx
                    ll += sum(r * math.log(th * x) - th * x for r, x in zip(R[f, b], X) if x > 0)
            lls.append(ll)
        kbest = self.kgrid[max(range(len(lls)), key=lambda i: lls[i])]
        # overdispersion from cell-to-cell Pearson residuals at the best k
        num, n, p = 0.0, 0, 0
        for f in self.keep:
            for b in ("A", "B", "C"):
                ws = [sum(self._exposure(kbest, c, f)) for c in self.cells[b]]
                rs = [c["reports"][f]["artefact_reports"] for c in self.cells[b]]
                if sum(ws) <= 0 or sum(rs) <= 0:
                    continue
                th = sum(rs) / sum(ws)
                p += 1
                for w, r in zip(ws, rs):
                    mu = th * w
                    if mu > 0.2:
                        num += (r - mu) ** 2 / mu
                        n += 1
        self.phi = max(1.0, num / max(1, n - p)) if n > p else 2.0
        mx = max(lls)
        wts = [math.exp((l - mx) / self.phi) for l in lls]
        s = sum(wts)
        self.kw = [w / s for w in wts]
        self.kbest = kbest

    # ---------------------------------------------------------------- burial posterior
    def _mu_post(self, band, cores):
        lp = []
        for t in T_GRID:
            mu = math.log(t)
            l = math.log(t)  # uniform prior on thickness -> weight t on the log grid
            for c in self.cells[band]:
                if c["id"] in cores:
                    z = math.log(max(cores[c["id"]], 1e-3)) - mu
                    l -= z * z / (2 * (CELL_SD ** 2 + CORE_SD ** 2))
            lp.append(l)
        mx = max(lp)
        w = [math.exp(x - mx) for x in lp]
        s = sum(w)
        return [x / s for x in w]

    def _draw_access(self, band, mu_post, cores, rng):
        mu = math.log(rng.choices(T_GRID, weights=mu_post)[0])
        acc = {}
        pc, pm = 1 / CELL_SD ** 2, 1 / CORE_SD ** 2
        for c in self.cells[band]:
            if c["id"] in cores:
                m = (mu * pc + math.log(max(cores[c["id"]], 1e-3)) * pm) / (pc + pm)
                lt = rng.gauss(m, math.sqrt(1 / (pc + pm)))
            else:
                lt = rng.gauss(mu, CELL_SD)
            acc[c["id"]] = math.exp(-math.exp(lt) / self.bscale)
        return acc

    def _cell_weight(self, band):
        return {c["id"]: sum(sum(self._exposure(self.kbest, c, f)) for f in self.keep)
                for c in self.cells[band]}

    def _burial_var(self, band, cores, rng, n=120):
        post = self._mu_post(band, cores)
        w = self._cell_weight(band)
        sw = sum(w.values()) or 1.0
        xs = []
        for _ in range(n):
            acc = self._draw_access(band, post, cores, rng)
            xs.append(math.log(max(sum(w[c] * acc[c] for c in acc) / sw, 1e-300)))
        m = sum(xs) / n
        return sum((x - m) ** 2 for x in xs) / (n - 1)

    def _burial_pred(self, band, extra, rng, sims=10):
        """Expected posterior variance of log effective access after `extra` more cores."""
        if extra == 0:
            return self.vcomp["bur" + band]
        todo = self._core_order(band)[:extra]
        if not todo:
            return self.vcomp["bur" + band]
        post = self._mu_post(band, self.cores)
        out = 0.0
        for _ in range(sims):
            mu = math.log(rng.choices(T_GRID, weights=post)[0])
            sim = dict(self.cores)
            for cid in todo:
                sim[cid] = math.exp(rng.gauss(mu, CELL_SD) + rng.gauss(0, CORE_SD))
            out += self._burial_var(band, sim, rng, n=60)
        return out / sims

    def _core_order(self, band):
        w = self._cell_weight(band)
        return [c for c in sorted(w, key=lambda c: -w[c]) if c not in self.cores]

    # ---------------------------------------------------------------- genuine fraction
    def _beta(self, band):
        a, b = 0.5, 0.5  # Jeffreys prior on the genuine fraction
        for c in self.cells[band]:
            if c["id"] in self.verified:
                n, g = self.verified[c["id"]]
                a += g
                b += n - g
        return a, b

    def _verified_totals(self, band):
        n = g = 0
        for c in self.cells[band]:
            if c["id"] in self.verified:
                have = sum(r["artefact_reports"] for r in c["reports"].values())
                chk, gen = self.verified[c["id"]]
                if chk >= have:  # the whole cell pool was checked: its genuine count is known
                    n += chk
                    g += gen
        return n, g

    def _band_reports(self, band):
        return sum(sum(r["artefact_reports"] for r in c["reports"].values()) for c in self.cells[band])

    def _verify_capacity(self, band):
        return sum(sum(r["artefact_reports"] for r in c["reports"].values())
                   for c in self.cells[band] if c["id"] not in self.verified)

    def _gen_pred(self, band, n, rng, sims=40):
        a, b = self._beta(band)
        if n == 0:
            return trigamma(a) - trigamma(a + b)
        out = 0.0
        for _ in range(sims):
            g = rng.betavariate(a, b)
            x = sum(rng.random() < g for _ in range(n))
            out += trigamma(a + x) - trigamma(a + b + n)
        return out / sims

    # ---------------------------------------------------------------- posterior
    def _update(self):
        rng = random.Random(777 + len(self.cores) * 31 + len(self.verified) * 7 + len(self.rov))
        keep = self.keep
        postA, postC = self._mu_post("A", self.cores), self._mu_post("C", self.cores)
        ga, gb = {b: self._beta(b) for b in "AC"}, None
        RA = {f: sum(self.R[f, "A"]) for f in keep}
        RC = {f: sum(self.R[f, "C"]) for f in keep}
        RB = {f: sum(self.R[f, "B"]) for f in keep}
        # point estimates for weights, Q and leakage sensitivity
        wpt = {b: {c["id"]: {f: sum(self._exposure(self.kbest, c, f)) for f in keep}
                   for c in self.cells[b]} for b in "AC"}
        ys, ws, ys_leak = {}, {}, {}
        for f in keep:
            XA = sum(wpt["A"][c][f] for c in wpt["A"])
            XC = sum(wpt["C"][c][f] for c in wpt["C"])
            if XA <= 1e-9 or XC <= 1e-9:
                continue
            ys[f] = math.log((RC[f] + 0.5) / XC) - math.log((RA[f] + 0.5) / XA)
            ws[f] = 1 / (self.phi / (RA[f] + 0.5) + self.phi / (RC[f] + 0.5))
            ca = max(RA[f] - LEAK * RB[f], 0) / (1 - LEAK)
            cc = max(RC[f] - LEAK * RB[f], 0) / (1 - LEAK)
            ys_leak[f] = math.log((cc + 0.5) / XC) - math.log((ca + 0.5) / XA)
        self.usable = list(ys)
        if not ys:
            self.draws = None
            return
        sw = sum(ws.values())
        ybar = sum(ws[f] * ys[f] for f in ys) / sw
        ybar_leak = sum(ws[f] * ys_leak[f] for f in ys) / sw
        Q = sum(ws[f] * (ys[f] - ybar) ** 2 for f in ys)
        df = len(ys) - 1
        vQ = (Q / df - 1) / sw if df > 0 and Q > df else 0.0
        self.vleak = (ybar_leak - ybar) ** 2  # diagnostic only; leakage is drawn below
        self.Q = Q
        draws, comp = [], {"burA": [], "burC": [], "genA": [], "genC": []}
        cellsAC = {b: self.cells[b] for b in "AC"}
        for _ in range(N_DRAWS):
            k = rng.choices(self.kgrid, weights=self.kw)[0]
            acc = {"A": self._draw_access("A", postA, self.cores, rng),
                   "C": self._draw_access("C", postC, self.cores, rng)}
            g = {}
            for b in "AC":
                gu = rng.betavariate(*ga[b])
                tot_b, (vchk, vgen) = self._band_reports(b), self._verified_totals(b)
                unv = max(tot_b - vchk, 0)
                g[b] = max((min(vgen, tot_b) + gu * unv) / max(tot_b, 1), 1e-6)
            X = {(f, b): 0.0 for f in ys for b in "AC"}
            num = {b: 0.0 for b in "AC"}
            for b in "AC":
                for c in cellsAC[b]:
                    a = acc[b][c["id"]]
                    for f in ys:
                        sc = math.exp(rng.gauss(0, VMS_SIGMA))
                        x = sum(self._exposure(k, c, f, sc))
                        X[f, b] += a * x
                    num[b] += a * sum(wpt[b][c["id"]][f] for f in ys)
            for b in "AC":
                den = sum(sum(wpt[b][c["id"]][f] for f in ys) for c in cellsAC[b]) or 1.0
                comp["bur" + b].append(math.log(max(num[b] / den, 1e-300)))
                comp["gen" + b].append(math.log(g[b]))
            tot = 0.0
            lam = rng.uniform(0, 2 * LEAK)  # band-leakage sensitivity, drawn per replicate
            gB = 0.5 * (g["A"] + g["C"])
            for f in ys:
                # genuine own-band counts, then their NB/Jeffreys-Poisson posterior
                nA = max(g["A"] * RA[f] - lam * gB * RB[f], 0.0)
                nC = max(g["C"] * RC[f] - lam * gB * RB[f], 0.0)
                rA = rng.gammavariate((nA + 0.5) / self.phi, self.phi)
                rC = rng.gammavariate((nC + 0.5) / self.phi, self.phi)
                y = math.log(max(rC, 1e-300) / max(X[f, "C"], 1e-300)) - \
                    math.log(max(rA, 1e-300) / max(X[f, "A"], 1e-300))
                tot += ws[f] * y
            y = tot / sw + rng.gauss(0, math.sqrt(vQ))
            draws.append(y)
        # ROV: given the total surface finds, the deep share is binomial in ratio x access ratio;
        # used as importance weights on the bootstrap draws (zero finds -> no information)
        if self.rov:
            nA = sum(v for c, v in self.rov.items() if c[0] == "A")
            nC = sum(v for c, v in self.rov.items() if c[0] == "C")
            kA = sum(1 for c in self.rov if c[0] == "A")
            kC = sum(1 for c in self.rov if c[0] == "C")
            if kA and kC and nA + nC > 0:
                lw = []
                for y, la, lc in zip(draws, comp["burA"], comp["burC"]):
                    z = math.log(kC) + y + lc - math.log(kA) - la
                    lp = -math.log1p(math.exp(-z)) if z > -700 else z
                    lq = -math.log1p(math.exp(z)) if z < 700 else -z
                    lw.append(nC * lp + nA * lq)
                mx = max(lw)
                wts = [math.exp(x - mx) for x in lw]
                draws = rng.choices(draws, weights=wts, k=N_DRAWS)
        self.draws = sorted(draws)
        m = sum(draws) / N_DRAWS
        self.m = m
        self.v = sum((d - m) ** 2 for d in draws) / (N_DRAWS - 1)
        self.vcomp = {}
        for key, xs in comp.items():
            mm = sum(xs) / N_DRAWS
            self.vcomp[key] = sum((x - mm) ** 2 for x in xs) / (N_DRAWS - 1)
        self.p_sparse = sum(1 for d in draws if d < LOG_HALF) / N_DRAWS

    # ---------------------------------------------------------------- value of information
    def _choose_package(self):
        if self.draws is None:
            return None
        rng = random.Random(99 + len(self.cores) + 13 * len(self.verified))
        u0 = utility(self.p_sparse)
        left = self.budget - self.spent
        core_c, ver_c, rov_c = self.costs["core"], self.costs["verify_report"], self.costs["rov"]
        bur = {b: [self._burial_pred(b, k, rng) for k in range(5)] for b in "AC"}
        vopts = (0, 10, 25, 50)
        gen = {b: {n: self._gen_pred(b, min(n, self._verify_capacity(b)), rng) for n in vopts} for b in "AC"}
        base = self.v - sum(self.vcomp.values())
        # expected surface finds per transect, learnt from transects so far (prior 0.5 each band)
        lam = {}
        for b in "AC":
            nb = sum(v for c, v in self.rov.items() if c[0] == b)
            kb = sum(1 for c in self.rov if c[0] == b)
            lam[b] = (nb + 0.5) / (kb + 1)
        rov_info = lam["A"] * lam["C"] / (lam["A"] + lam["C"])
        best, best_gain = None, 0.0
        for kA in range(5):
            for kC in range(5):
                for nA in vopts:
                    for nC in vopts:
                        for rv in (0, 1):
                            nAe = min(nA, self._verify_capacity("A"))
                            nCe = min(nC, self._verify_capacity("C"))
                            if (nA and nAe == 0) or (nC and nCe == 0):
                                continue
                            cost = (kA + kC) * core_c + (nAe + nCe) * ver_c + 2 * rv * rov_c
                            if cost == 0 or cost > left:
                                continue
                            vnew = base + bur["A"][kA] + bur["C"][kC] + gen["A"][nA] + gen["C"][nC]
                            if rv:  # one more ROV pair: binomial split of surface finds
                                vnew = 1 / (1 / vnew + rov_info) if rov_info > 0 else vnew
                            vnew = max(min(vnew, self.v), 1e-6)
                            sd_shift = math.sqrt(max(self.v - vnew, 0.0))
                            ev = sum(w * gauss_value(self.m + math.sqrt(2) * x * sd_shift, vnew)
                                     for x, w in GH) / math.sqrt(math.pi)
                            gain = ev - u0 - cost / COST_SCALE
                            if gain > best_gain:
                                best_gain, best = gain, (kA, kC, nAe, nCe, rv)
        return best

    def _first_action(self, pkg):
        kA, kC, nA, nC, rv = pkg
        # burial only ever lowers band C, so cores come first, then verification, then ROV
        for band, k in (("C", kC), ("A", kA)):
            if k:
                order = self._core_order(band)
                if order:
                    return {"action": "core", "cell": order[0]["id"] if isinstance(order[0], dict) else order[0]}
        for band, n in (("C", nC), ("A", nA)):
            if n:
                cands = [c for c in self.cells[band] if c["id"] not in self.verified]
                cands.sort(key=lambda c: -sum(r["artefact_reports"] for r in c["reports"].values()))
                c = cands[0]
                have = sum(r["artefact_reports"] for r in c["reports"].values())
                if have > 0:
                    return {"action": "verify", "cell": c["id"], "n": max(1, min(n, have))}
        if rv:
            for band in ("C", "A"):
                cands = [c for c in self._core_order_all(band) if c not in self.rov]
                if cands:
                    return {"action": "rov", "cell": cands[0]}
        return None

    def _core_order_all(self, band):
        w = self._cell_weight(band)
        return sorted(w, key=lambda c: -w[c])

    def next_action(self, data):
        if data:
            self.spent = data.get("cost_usd_so_far", self.spent)
            a = data.get("action")
            if a == "core":
                self.cores[data["cell"]] = data["thickness_m"]
            elif a == "verify":
                self.verified[data["cell"]] = (data["checked"], data["genuine"])
            elif a == "rov":
                self.rov[data["cell"]] = data["surface_artefacts"]
            self._update()
            if a == "rov" and data["cell"][0] == "C":
                # finish the pair before re-planning
                cands = [c for c in self._core_order_all("A") if c not in self.rov]
                if cands and self.budget - self.spent >= self.costs["rov"] and \
                        sum(1 for c in self.rov if c[0] == "A") < sum(1 for c in self.rov if c[0] == "C"):
                    return {"action": "rov", "cell": cands[0]}
        pkg = self._choose_package()
        if pkg is None:
            return None
        req = self._first_action(pkg)
        if req is None:
            return None
        est = {"core": self.costs["core"], "rov": self.costs["rov"],
               "verify": self.costs["verify_report"] * req.get("n", 0)}[req["action"]]
        if self.spent + est > self.budget:
            return None
        if req["action"] == "verify":
            self.verified.setdefault(req["cell"], (0, 0))
        return req

    def conclude(self) -> dict:
        if not self.draws:
            return {"ratio": 1.0, "ci": [0.01, 100.0], "call": "undetermined"}
        d = self.draws
        n = len(d)
        med = math.exp(d[n // 2])
        lo, hi = math.exp(d[int(0.05 * n)]), math.exp(d[min(n - 1, int(0.95 * n))])
        lo, hi = min(lo, med), max(hi, med)
        p = self.p_sparse
        call = "deep_sparse" if p > 0.8 else ("no_deficit" if p < 0.2 else "undetermined")
        return {"ratio": med, "ci": [lo, hi], "call": call}
