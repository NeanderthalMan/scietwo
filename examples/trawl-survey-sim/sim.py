"""Synthetic drowned shelf fished by trawlers. Do not modify: bench.py trusts it.

A toy model for grading a survey design that uses fishers' bycatch reports of artefacts as an
effort-corrected survey of a drowned landscape. It is not a model of any real shelf. Each scenario
hides how densely each depth band of the shelf was occupied, and every reason the reports might
not show it: uneven fishing effort, fleets that do or do not report, burial under Holocene sand,
false reports of natural stones, and reports placed in the wrong cell. See NOTES.md.

Truth, per scenario (never sent to the surveyor):
  kind         "even"  the deep band was about as densely occupied as the shallow one
                       (deep/shallow artefact ratio 0.7-1.4)
               "sparse" the deep band really was emptier (ratio 0.05-0.35)
  density      artefacts per km2 in each cell, buried or not
  thickness    Holocene sediment over the old land surface, per cell; the fraction of artefacts
               a trawl can reach is exp(-thickness / 0.25 m)
  fleets       A (reporting-scheme members), B (occasional), C (never reports); their reporting
               probabilities, effort per cell, and false-report rates
  retention    the share of artefacts on a swept path that stay in the net and are noticed
"""
from __future__ import annotations

import math
import random

BANDS = ("A", "B", "C")  # 20-40 m, 40-60 m, 60-80 m
BAND_DEPTH = {"A": 30.0, "B": 50.0, "C": 70.0}
CELLS_PER_BAND = 16
AREA_KM2 = 100.0
SWEPT_KM2_PER_H = 0.05
BURIAL_SCALE_M = 0.25
FLEETS = ("A", "B", "C")
HISTORY_YEARS = 5
BUDGET_USD = 120000.0
COSTS = {
    "seed_cell": 1500.0,     # deploying replicas in one cell (boat day)
    "seed_replica": 60.0,    # each serial-marked replica
    "core": 2000.0,          # one sediment core: Holocene thickness in a cell
    "verify_report": 40.0,   # expert check of one historic artefact report (photo / object)
    "observer_day": 600.0,   # one observer-day aboard a vessel of one fleet in one band
    "rov": 8000.0,           # ROV transect of 1 km2 in one cell (surface artefacts only)
}
CALLS = ("deep_sparse", "no_deficit", "undetermined")


def _lu(r: random.Random, lo: float, hi: float) -> float:
    return math.exp(r.uniform(math.log(lo), math.log(hi)))


def _pois(r: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam > 50:
        return max(0, round(r.gauss(lam, math.sqrt(lam))))
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= r.random()
        if p <= L:
            return k
        k += 1


def _binom(r: random.Random, n: int, p: float) -> int:
    if n > 200:
        return max(0, min(n, round(r.gauss(n * p, math.sqrt(max(n * p * (1 - p), 1e-9))))))
    return sum(r.random() < p for _ in range(n))


def cell_ids() -> list[str]:
    return [f"{b}{i:02d}" for b in BANDS for i in range(CELLS_PER_BAND)]


class Scenario:
    def __init__(self, seed: int, kind: str):
        r = random.Random(seed)
        self.seed, self.kind = seed, kind
        ratio_c = _lu(r, 0.7, 1.4) if kind == "even" else _lu(r, 0.05, 0.35)
        self.band_ratio = {"A": 1.0, "B": math.sqrt(ratio_c) * _lu(r, 0.8, 1.25), "C": ratio_c}
        mu_a = _lu(r, 0.2, 1.5)  # artefacts per km2, shallow band
        self.density, self.thickness = {}, {}
        sand_deep = r.random() < 0.5
        base = {"A": r.uniform(0.05, 0.3), "B": r.uniform(0.05, 0.5),
                "C": r.uniform(0.4, 1.2) if sand_deep else r.uniform(0.05, 0.3)}
        bone_mu = _lu(r, 0.3, 2.0)
        bone_band = {"A": 1.0, "B": _lu(r, 0.75, 1.3), "C": _lu(r, 0.7, 1.4)}
        self.bones = {}
        for c in cell_ids():
            b = c[0]
            self.density[c] = mu_a * self.band_ratio[b] * math.exp(r.gauss(-0.32, 0.8))
            self.thickness[c] = base[b] * math.exp(r.gauss(0, 0.3))
            self.bones[c] = bone_mu * bone_band[b] * math.exp(r.gauss(-0.125, 0.5))
        for b in BANDS:  # each band's mean density is exactly mu_a * band_ratio
            cells = [c for c in cell_ids() if c[0] == b]
            k = mu_a * self.band_ratio[b] * len(cells) / sum(self.density[c] for c in cells)
            for c in cells:
                self.density[c] *= k
        self.p_report = {"A": r.uniform(0.3, 0.6), "B": r.uniform(0.05, 0.2), "C": r.uniform(0.0, 0.02)}
        fp = r.uniform(0.0001, 0.0005)
        self.fp_rate = {"A": fp, "B": fp * 0.5, "C": 0.0}  # false artefact reports per hour
        self.retention = r.uniform(0.1, 0.4)
        deep_c = r.random() < 0.6
        self.effort = {}
        for c in cell_ids():
            b = c[0]
            tot = _lu(r, 500, 4000)
            if deep_c:
                w = {"A": {"A": 0.7, "B": 0.25, "C": 0.05}, "B": {"A": 0.3, "B": 0.4, "C": 0.3},
                     "C": {"A": 0.05, "B": 0.15, "C": 0.8}}[b]
            else:
                w = {f: r.uniform(0.2, 1.0) for f in FLEETS}
            s = sum(w.values())
            self.effort[c] = {f: tot * w[f] / s for f in FLEETS}
        self.noise_seed = r.randrange(1 << 30)

    def access(self, c: str) -> float:
        return math.exp(-self.thickness[c] / BURIAL_SCALE_M)

    def true_ratio(self) -> float:
        def band_mean(b):
            return sum(self.density[c] for c in cell_ids() if c[0] == b) / CELLS_PER_BAND
        return band_mean("C") / band_mean("A")

    def truth_call(self) -> str:
        return "deep_sparse" if self.kind == "sparse" else "no_deficit"


def _neighbour(r: random.Random, c: str) -> str:
    bi, i = BANDS.index(c[0]), int(c[1:])
    if r.random() < 0.5:
        i = min(CELLS_PER_BAND - 1, max(0, i + r.choice((-1, 1))))
    else:
        bi = min(2, max(0, bi + r.choice((-1, 1))))
    return f"{BANDS[bi]}{i:02d}"


class Shelf:
    """Runs the shelf's fishing history and answers one surveyor's requests."""

    def __init__(self, sc: Scenario):
        self.sc = sc
        self.r = random.Random(sc.noise_seed)
        self.cost = 0.0
        # accessible stock left on the seabed surface layer, per cell
        self.stock = {c: _pois(self.r, sc.density[c] * AREA_KM2 * sc.access(c)) for c in cell_ids()}
        self.bone_stock = {c: _pois(self.r, sc.bones[c] * AREA_KM2 * sc.access(c)) for c in cell_ids()}
        self.history = self._history()

    def _catch(self, c: str, hours: float) -> tuple[int, int]:
        p = 1 - math.exp(-SWEPT_KM2_PER_H * hours * self.sc.retention / AREA_KM2)
        a = _binom(self.r, self.stock[c], p)
        b = _binom(self.r, self.bone_stock[c], p)
        self.stock[c] -= a
        self.bone_stock[c] -= b
        return a, b

    def _history(self) -> dict:
        sc, r = self.sc, self.r
        Y = HISTORY_YEARS
        rep = {c: {f: {"artefact_reports_by_year": [0] * Y, "bone_reports_by_year": [0] * Y}
                   for f in FLEETS} for c in cell_ids()}
        self.truth_reports = {c: {"true": 0, "false": 0, "later": 0} for c in cell_ids()}
        for y in range(Y):
            for c in cell_ids():
                for f in FLEETS:
                    h = sc.effort[c][f]
                    a, b = self._catch(c, h)
                    ra, rb = _binom(r, a, sc.p_report[f]), _binom(r, b, sc.p_report[f])
                    fa = _pois(r, h * sc.fp_rate[f])
                    la = _binom(r, fa, 0.3)  # genuine but later: ship losses, offerings, ballast
                    for kind, n in (("true", ra), ("bone", rb), ("false", fa - la), ("later", la)):
                        for _ in range(n):
                            where = _neighbour(r, c) if r.random() < 0.2 else c
                            key = "bone_reports_by_year" if kind == "bone" else "artefact_reports_by_year"
                            rep[where][f][key][y] += 1
                            if kind != "bone":
                                self.truth_reports[where][kind] += 1
        for c in cell_ids():
            for f in FLEETS:
                d = rep[c][f]
                d["artefact_reports"] = sum(d["artefact_reports_by_year"])
                d["bone_reports"] = sum(d["bone_reports_by_year"])
        return rep

    def info(self) -> dict:
        sc, r = self.sc, self.r
        cells = []
        for c in cell_ids():
            cells.append({
                "id": c, "band": c[0], "depth_m": BAND_DEPTH[c[0]], "area_km2": AREA_KM2,
                "vms_effort_h_per_yr": {f: round(sc.effort[c][f] * math.exp(r.gauss(0, 0.1)), 1)
                                        for f in FLEETS},
                "reports": self.history[c],
            })
        return {"cells": cells, "fleets": list(FLEETS), "bands": list(BANDS),
                "history_years": HISTORY_YEARS, "swept_km2_per_h": SWEPT_KM2_PER_H,
                "burial_scale_m": BURIAL_SCALE_M, "budget_usd": BUDGET_USD, "costs": dict(COSTS),
                "calls": list(CALLS)}

    def run(self, req: dict) -> dict:
        if not isinstance(req, dict):
            raise ValueError("request must be a dict")
        a = req.get("action")
        ids = set(cell_ids())
        if a == "seed":
            c, n = req["cell"], int(req["n"])
            if c not in ids or not 1 <= n <= 500:
                raise ValueError("bad seed request")
            self.cost += COSTS["seed_cell"] + COSTS["seed_replica"] * n
            out = {f: 0 for f in FLEETS}
            for f in FLEETS:
                p = 1 - math.exp(-SWEPT_KM2_PER_H * self.sc.effort[c][f] * self.sc.retention / AREA_KM2)
                caught = _binom(self.r, n, p)
                n -= caught
                out[f] = _binom(self.r, caught, self.sc.p_report[f])
            res = {"action": a, "cell": c, "placed": int(req["n"]), "reported_by_fleet": out,
                   "season_years": 1}
        elif a == "core":
            c = req["cell"]
            if c not in ids:
                raise ValueError("bad cell")
            self.cost += COSTS["core"]
            res = {"action": a, "cell": c,
                   "thickness_m": round(self.sc.thickness[c] * math.exp(self.r.gauss(0, 0.2)), 3)}
        elif a == "verify":
            c, n = req["cell"], int(req["n"])
            if c not in ids or n < 1:
                raise ValueError("bad verify request")
            t = self.truth_reports[c]
            pool = ["t"] * t["true"] + ["f"] * t["false"] + ["l"] * t["later"]
            self.r.shuffle(pool)
            pick = pool[:n]
            self.cost += COSTS["verify_report"] * len(pick)
            res = {"action": a, "cell": c, "checked": len(pick), "genuine": pick.count("t"),
                   "later_period": pick.count("l"),
                   "false": pick.count("f")}
        elif a == "observer":
            f, b, days = req["fleet"], req["band"], int(req["days"])
            if f not in FLEETS or b not in BANDS or not 1 <= days <= 200:
                raise ValueError("bad observer request")
            self.cost += COSTS["observer_day"] * days
            cells = [c for c in cell_ids() if c[0] == b]
            tot = sum(self.sc.effort[c][f] for c in cells)
            hours, arte, bones = {}, 0, 0
            for c in cells:
                h = 12.0 * days * self.sc.effort[c][f] / tot
                x, y = self._catch(c, h)
                hours[c] = round(h, 2)
                arte, bones = arte + x, bones + y
            res = {"action": a, "fleet": f, "band": b, "hours_by_cell": hours,
                   "artefacts": arte, "bones": bones}
        elif a == "rov":
            c = req["cell"]
            if c not in ids:
                raise ValueError("bad cell")
            self.cost += COSTS["rov"]
            lam = self.sc.density[c] * self.sc.access(c) * 0.8
            res = {"action": a, "cell": c, "km2": 1.0, "surface_artefacts": _pois(self.r, lam)}
        else:
            raise ValueError("unknown action")
        res["cost_usd_so_far"] = round(self.cost, 2)
        return res


def check_conclusion(res) -> dict:
    if not isinstance(res, dict) or res.get("call") not in CALLS:
        raise ValueError("call must be one of " + ", ".join(CALLS))
    ratio = float(res["ratio"])
    lo, hi = (float(x) for x in res["ci"])
    if not (ratio > 0 and 0 <= lo <= ratio <= hi):
        raise ValueError("need 0 <= ci[0] <= ratio <= ci[1] and ratio > 0")
    return {"call": res["call"], "ratio": ratio, "lo": lo, "hi": hi}
