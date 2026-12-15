"""Tracer-anchored fusion surveyor.

Two estimators of log R = log(density_C / density_A), sharing one joint bootstrap:

  T  bone tracer: (genuine artefact reports / bone reports) in C over the same in A. Effort,
     fleets, reporting, burial and depletion act on bones and artefacts alike and cancel; the
     residual bone C/A density ratio is an uncertain factor D_bone with a vague prior.
  E  effort-corrected CPUE: a Poisson/NB log-linear model of reports per (fleet, cell, year),
         mu = q_f * E_fcy * d_band * exp(-k * cumE_c,y-1)
     fitted by damped Newton (fleets with no reports dropped), so fleet factors cancel in
     d_C/d_A; each band's rate is multiplied by its verified genuine proportion and divided by
     its core-measured exposed fraction.

Joint bootstrap (cells resampled within band, verification proportions drawn from their
Dirichlet posteriors, cores resampled, VMS effort jittered lognormally with sigma set from the
extra-Poisson variance across years) gives the covariance of (log R_T, log R_E). A chi-square
consistency gate (z^2 < 3.84) decides between the GLS combination and T alone (variance
inflated by Delta^2/4).

Spending: ~60% of an initial verification + core plan, then batches chosen by delta-method
variance reduction per dollar while the shelf is borderline (0.6 <= max(P, 1-P) <= 0.8) and the
pre-posterior value gain exceeds the batch cost. Call when P > 0.8 either way (4:1 rule).

bench.py is the harness and sim.py the simulated shelf; do not change either.
"""
from __future__ import annotations

import math
import random

LOG_HALF = math.log(0.5)
WRONG_W = 4.0
COST_SCALE = 200000.0
N_BOOT = 150
D_BONE_SD = 0.2          # vague prior on log(bone density C / bone density A)

# initial plan ("full" = 60 verifications and 6 cores per band); we run 60% of it
INIT_VERIFY_PER_BAND = 36
INIT_CORES_PER_BAND = 4
VERIFY_BATCH = 20
CORE_BATCH = 2


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i]))
        if abs(M[p][i]) < 1e-12:
            return None
        M[i], M[p] = M[p], M[i]
        for r in range(i + 1, n):
            f = M[r][i] / M[i][i]
            if f:
                for c in range(i, n + 1):
                    M[r][c] -= f * M[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][c] * x[c] for c in range(i + 1, n))) / M[i][i]
    return x


def _ev(pmax: float) -> float:
    return max(0.0, pmax - WRONG_W * (1.0 - pmax))


class Surveyor:
    def __init__(self, info: dict):
        self.info = info
        self.rng = random.Random(20261215)
        self.cells = {c["id"]: c for c in info["cells"]}
        self.band_cells = {b: [c["id"] for c in info["cells"] if c["band"] == b] for b in info["bands"]}
        self.burial = float(info.get("burial_scale_m", 0.25))
        self.budget = float(info["budget_usd"])
        self.costs = info["costs"]
        self.Y = int(info["history_years"])
        self.spent = 0.0
        self.n_actions = 0
        # artefact reports per cell (all fleets) and bones
        self.art = {cid: sum(r["artefact_reports"] for r in c["reports"].values()) for cid, c in self.cells.items()}
        self.bone = {cid: sum(r["bone_reports"] for r in c["reports"].values()) for cid, c in self.cells.items()}
        self.fleets_used = [f for f in info["fleets"]
                            if sum(c["reports"][f]["artefact_reports"] for c in info["cells"]) > 0]
        self.ver = {b: [0, 0, 0] for b in ("A", "C")}       # genuine, later, false
        self.ver_cell = {cid: 0 for cid in self.cells}
        self.cores = {"A": [], "C": []}
        self.cored = set()
        self.queue = []
        self.phase = "init"
        self.post = None
        self.done = False
        self._sigma_eff = self._effort_sigma()
        self._plan_initial()

    # ------------------------------------------------------------------ planning
    def _verify_actions(self, band: str, n: int) -> list:
        """Stratified (proportional to reports) allocation of n verifications over the band."""
        cells = self.band_cells[band]
        avail = {c: self.art[c] - self.ver_cell[c] for c in cells}
        if sum(max(0, v) for v in avail.values()) <= 0:
            avail = {c: self.art[c] for c in cells}  # pool exhausted: resample (with replacement)
        tot = sum(max(0, v) for v in avail.values())
        if tot <= 0:
            return []
        n = min(n, tot)
        alloc = {c: n * max(0, avail[c]) / tot for c in cells}
        out = {c: int(math.floor(a)) for c, a in alloc.items()}
        rem = n - sum(out.values())
        for c in sorted(cells, key=lambda c: -(alloc[c] - out[c])):
            if rem <= 0:
                break
            if out[c] < max(0, avail[c]):
                out[c] += 1
                rem -= 1
        return [{"action": "verify", "cell": c, "n": k} for c, k in out.items() if k > 0]

    def _core_actions(self, band: str, n: int) -> list:
        cells = self.band_cells[band]
        order = []
        for start in (0, 2, 1, 3):          # evenly spread over the band
            order += cells[start::4]
        todo = [c for c in order if c not in self.cored][:n]
        return [{"action": "core", "cell": c} for c in todo]

    def _plan_initial(self):
        for b in ("A", "C"):
            self.queue += self._verify_actions(b, INIT_VERIFY_PER_BAND)
            self.queue += self._core_actions(b, INIT_CORES_PER_BAND)

    def _cost(self, a: dict) -> float:
        if a["action"] == "verify":
            return self.costs["verify_report"] * a["n"]
        if a["action"] == "core":
            return self.costs["core"]
        return 0.0

    # ------------------------------------------------------------------ data
    def _absorb(self, d):
        if not d:
            return
        self.spent = float(d.get("cost_usd_so_far", self.spent))
        a = d.get("action")
        if a == "verify":
            b = d["cell"][0]
            self.ver_cell[d["cell"]] += d["checked"]
            if b in self.ver:
                self.ver[b][0] += d["genuine"]
                self.ver[b][1] += d["later_period"]
                self.ver[b][2] += d["false"]
        elif a == "core":
            b = d["cell"][0]
            self.cored.add(d["cell"])
            if b in self.cores:
                self.cores[b].append(math.exp(-max(0.0, d["thickness_m"]) / self.burial))

    def next_action(self, data):
        self._absorb(data)
        while True:
            while self.queue:
                a = self.queue.pop(0)
                c = self._cost(a)
                if self.spent + c > self.budget - 1e-6 or self.n_actions >= 280:
                    self.queue = []
                    break
                self.n_actions += 1
                self.spent += c
                return a
            if self.done:
                return None
            batch = self._choose_batch()
            if not batch:
                self.done = True
                return None
            self.queue = batch

    def _choose_batch(self):
        self.post = self._posterior()
        mu, var, P = self.post["mu"], self.post["var"], self.post["P"]
        pmax = max(P, 1 - P)
        if pmax > 0.8 or pmax < 0.6:
            return None
        sd = math.sqrt(var)
        ev0 = _ev(pmax)
        best, best_gain = None, 0.0
        comp = self.post["comp"]
        for kind in ("verify", "core"):
            for b in ("A", "C"):
                if kind == "verify":
                    acts = self._verify_actions(b, VERIFY_BATCH)
                    g, l, f = self.ver[b]
                    n = g + l + f
                    p = (g + 1) / (n + 3)
                    m = sum(x["n"] for x in acts)
                    red = (1 - p) / p * (1.0 / (n + 3) - 1.0 / (n + m + 3))
                else:
                    acts = self._core_actions(b, CORE_BATCH)
                    k = len(self.cores[b])
                    m = len(acts)
                    s2 = comp.get("core_var_" + b, 0.0) * max(k, 1)
                    red = self.post["wE"] ** 2 * s2 * (1.0 / max(k, 1) - 1.0 / (max(k, 1) + m))
                if not acts:
                    continue
                cost = sum(self._cost(x) for x in acts)
                if self.spent + cost > self.budget:
                    continue
                var1 = max(var - max(red, 0.0), 1e-6)
                gain = self._preposterior(mu, var, var1) - ev0 - cost / COST_SCALE
                if gain > best_gain:
                    best, best_gain = acts, gain
        return best

    @staticmethod
    def _preposterior(mu, var0, var1):
        """Expected value of the best decision after the variance shrinks from var0 to var1."""
        s_mu = math.sqrt(max(var0 - var1, 0.0))
        sd1 = math.sqrt(var1)
        tot, wsum = 0.0, 0.0
        for i in range(-10, 11):
            z = i * 0.3
            w = math.exp(-0.5 * z * z)
            m = mu + s_mu * z
            P = _phi((LOG_HALF - m) / sd1)
            tot += w * _ev(max(P, 1 - P))
            wsum += w
        return tot / wsum

    # ------------------------------------------------------------------ estimators
    def _effort_sigma(self) -> float:
        """Lognormal effort-noise sigma from extra-Poisson variance across years within a cell."""
        num, den = 0.0, 0
        for c in self.cells.values():
            for f in self.fleets_used:
                ys = c["reports"][f]["artefact_reports_by_year"]
                m = sum(ys) / len(ys)
                if m < 1:
                    continue
                v = sum((y - m) ** 2 for y in ys) / (len(ys) - 1)
                num += (v - m) / (m * m)
                den += 1
        if den == 0:
            return 0.1
        ex = max(0.0, num / den)
        return min(0.5, max(0.05, math.sqrt(math.log(1 + ex))))

    def _glm_rows(self, cell_list, eff_noise):
        rows = []   # (y, x-vector, log offset)
        fl = self.fleets_used
        nf = len(fl)
        for cid, noise in zip(cell_list, eff_noise):
            c = self.cells[cid]
            band = c["band"]
            tot_e = sum(c["vms_effort_h_per_yr"].values()) / 1000.0
            for j, f in enumerate(fl):
                e = c["vms_effort_h_per_yr"][f] * noise[j]
                if e <= 0:
                    continue
                le = math.log(e)
                ys = c["reports"][f]["artefact_reports_by_year"]
                for y in range(self.Y):
                    x = [0.0] * (nf + 3)
                    x[j] = 1.0
                    if band == "B":
                        x[nf] = 1.0
                    elif band == "C":
                        x[nf + 1] = 1.0
                    x[nf + 2] = -tot_e * y
                    rows.append((ys[y], x, le))
        return rows

    def _fit(self, rows, theta0=None, iters=25):
        p = len(rows[0][1])
        if theta0 is None:
            ty = sum(r[0] for r in rows) + 0.5
            te = sum(math.exp(r[2]) for r in rows)
            theta0 = [math.log(ty / te)] * (p - 3) + [0.0, 0.0, 0.0]
        th = list(theta0)

        def dev(t):
            s = 0.0
            for y, x, o in rows:
                eta = o + sum(a * b for a, b in zip(x, t))
                eta = min(eta, 30.0)
                s += math.exp(eta) - y * eta
            return s

        cur = dev(th)
        for _ in range(iters):
            g = [0.0] * p
            H = [[1e-6 * (i == j) for j in range(p)] for i in range(p)]
            for y, x, o in rows:
                eta = min(o + sum(a * b for a, b in zip(x, th)), 30.0)
                mu = math.exp(eta)
                r = y - mu
                for i in range(p):
                    if x[i]:
                        g[i] += x[i] * r
                        mx = mu * x[i]
                        Hi = H[i]
                        for j in range(p):
                            if x[j]:
                                Hi[j] += mx * x[j]
            step = _solve(H, g)
            if step is None:
                return None
            mx = max(abs(s) for s in step)
            if mx > 2.0:
                step = [s * 2.0 / mx for s in step]
            t = 1.0
            for _h in range(12):
                new = [a + t * s for a, s in zip(th, step)]
                nd = dev(new)
                if nd <= cur + 1e-9:
                    break
                t *= 0.5
            else:
                break
            th, done = new, abs(cur - nd) < 1e-7 * (1 + abs(cur))
            cur = nd
            if done:
                break
        if any(not math.isfinite(v) for v in th):
            return None
        return th

    def _posterior(self) -> dict:
        rng = self.rng
        A, C = self.band_cells["A"], self.band_cells["C"]
        B = self.band_cells.get("B", [])
        nf = len(self.fleets_used)
        sig = self._sigma_eff
        use_E = nf > 0 and len(self.cores["A"]) > 0 and len(self.cores["C"]) > 0
        theta_full = None
        if use_E:
            rows = self._glm_rows(A + B + C, [[1.0] * nf for _ in A + B + C])
            theta_full = self._fit(rows) if rows else None
            use_E = theta_full is not None
        Ts, Es = [], []
        core_ls = {"A": [], "C": []}
        for _ in range(N_BOOT):
            ra = [rng.choice(A) for _ in A]
            rc = [rng.choice(C) for _ in C]
            pa = {}
            for b in ("A", "C"):
                g, l, f = self.ver[b]
                x = rng.gammavariate(g + 1, 1.0)
                y = rng.gammavariate(l + 1, 1.0) + rng.gammavariate(f + 1, 1.0)
                pa[b] = x / (x + y)
            na = sum(self.art[c] for c in ra) + 0.5
            nc = sum(self.art[c] for c in rc) + 0.5
            ba = sum(self.bone[c] for c in ra) + 0.5
            bc = sum(self.bone[c] for c in rc) + 0.5
            lt = (math.log(nc * pa["C"] / bc) - math.log(na * pa["A"] / ba)
                  + rng.gauss(0.0, D_BONE_SD))
            Ts.append(lt)
            if use_E:
                rb = [rng.choice(B) for _ in B]
                cl = ra + rb + rc
                noise = [[math.exp(rng.gauss(0.0, sig)) for _ in range(nf)] for _ in cl]
                th = self._fit(self._glm_rows(cl, noise), theta_full, iters=4)
                if th is None:
                    Es.append(None)
                    continue
                acc = {}
                for b in ("A", "C"):
                    cs = self.cores[b]
                    rs = [rng.choice(cs) for _ in cs]
                    acc[b] = max(sum(rs) / len(rs), 1e-4)
                    core_ls[b].append(math.log(acc[b]))
                le = (th[nf + 1] + math.log(pa["C"]) - math.log(pa["A"])
                      - math.log(acc["C"]) + math.log(acc["A"]))
                Es.append(le)
        pairs = [(t, e) for t, e in zip(Ts, Es) if e is not None] if use_E else []
        if use_E and len(pairs) < N_BOOT // 2:
            use_E = False

        def mean(v):
            return sum(v) / len(v)

        def var(v):
            m = mean(v)
            return sum((x - m) ** 2 for x in v) / max(len(v) - 1, 1)

        mT, vT = mean(Ts), max(var(Ts), 1e-6)
        comp = {}
        mu, v, wE, gate, mE, z2 = mT, vT, 0.0, "T-only", None, None
        if use_E:
            tv = [p[0] for p in pairs]
            ev = [p[1] for p in pairs]
            mE, vE = mean(ev), max(var(ev), 1e-6)
            mt2 = mean(tv)
            cov = sum((a - mt2) * (b - mE) for a, b in pairs) / (len(pairs) - 1)
            vT2 = max(var(tv), 1e-6)
            dvar = max(vT2 + vE - 2 * cov, 1e-6)
            delta = mT - mE
            z2 = delta * delta / dvar
            for b in ("A", "C"):
                if core_ls[b]:
                    comp["core_var_" + b] = var(core_ls[b])
            if z2 < 3.84:
                det = vT * vE - cov * cov
                if det > 1e-12:
                    # GLS: w = S^-1 1 / (1' S^-1 1)
                    a1, a2 = vE - cov, vT - cov
                    s = a1 + a2
                    if s > 1e-12:
                        wT, wE = a1 / s, a2 / s
                        mu = wT * mT + wE * mE
                        v = det / s
                        gate = "fused"
            else:
                v = vT + delta * delta / 4.0
                gate = "T-inflated"
        v = max(v, 1e-4)
        P = _phi((LOG_HALF - mu) / math.sqrt(v))
        return {"mu": mu, "var": v, "P": P, "wE": wE, "gate": gate, "comp": comp,
                "mT": mT, "vT": vT, "mE": mE, "z2": z2}

    # ------------------------------------------------------------------ conclusion
    def conclude(self) -> dict:
        post = self.post if (self.post is not None and not self.queue and self.done) else self._posterior()
        mu, sd, P = post["mu"], math.sqrt(post["var"]), post["P"]
        z = 1.6449  # 90% interval from fused-posterior quantiles
        ratio = math.exp(mu)
        lo, hi = math.exp(mu - z * sd), math.exp(mu + z * sd)
        if P > 0.8:
            call = "deep_sparse"
        elif 1 - P > 0.8:
            call = "no_deficit"
        else:
            call = "undetermined"
        return {"ratio": ratio, "ci": [min(lo, ratio), max(hi, ratio)], "call": call}
