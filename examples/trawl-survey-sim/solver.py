"""Baseline surveyor: a find-spot map, as fishers' reports are usually read.

Count the artefact reports in each depth band over the five years of history, divide by the
band's area, and compare the deep band (C, 60-80 m) with the shallow one (A, 20-40 m). Fewer than
half as many finds per km2 in the deep band is read as a genuinely emptier deep shelf. No
correction for fishing effort, for which fleets report, for burial, or for false reports. The
interval is a Poisson interval on the two counts alone. Nothing is bought.

bench.py is the harness and sim.py the simulated shelf; do not change either.

Interface, called by bench.py in a separate process:
    Surveyor(info)              info: cells (id, band, depth_m, area_km2, vms_effort_h_per_yr by
                                fleet, reports by fleet: artefact_reports, bone_reports and their
                                *_by_year lists), fleets,
                                bands, history_years, swept_km2_per_h, burial_scale_m, budget_usd,
                                costs, calls
    .next_action(data) -> dict|None
                                data: the last action's result (None at the start). Return one of
                                {"action": "seed", "cell": id, "n": replicas}
                                {"action": "core", "cell": id}
                                {"action": "verify", "cell": id, "n": reports to check}
                                {"action": "observer", "fleet": f, "band": b, "days": d}
                                {"action": "rov", "cell": id}
                                or None to stop.
    .conclude() -> dict         {"ratio": float, "ci": [lo, hi], "call": "deep_sparse" |
                                "no_deficit" | "undetermined"}

See NOTES.md for what each action returns and costs.
"""
from __future__ import annotations

import math


class Surveyor:
    def __init__(self, info: dict):
        self.info = info

    def next_action(self, data):
        return None

    def conclude(self) -> dict:
        n = {"A": 0, "C": 0}
        for c in self.info["cells"]:
            if c["band"] in n:
                n[c["band"]] += sum(r["artefact_reports"] for r in c["reports"].values())
        a, d = max(n["A"], 0.5), max(n["C"], 0.5)
        ratio = d / a
        se = math.sqrt(1 / a + 1 / d)
        lo, hi = ratio * math.exp(-1.96 * se), ratio * math.exp(1.96 * se)
        return {"ratio": ratio, "ci": [lo, hi], "call": "deep_sparse" if ratio < 0.5 else "no_deficit"}
