"""Equipment-matched MFMP baseline (reviewer experiment "equipment-matched-baseline").

Identical to the MFMP baseline protocol (../baseline/solver.py): two isoperibolic cells, treated
wire in A against an untreated "inactive control" in B, 2 days argon calibration at 48 W, 30 days
in H2 at 48 W, best 5-day window of the A-minus-B power difference, claim at 3 sigma.

The only change is the equipment: DC drives instead of triacs, plus the independent true-RMS
second meter per cell -- the same equipment the screen-then-confirm method buys.

Which meter the analysis reads is set by the module constant METER (patched by
run_equipment_matched.py when it builds each variant):
  "p2"  the true-RMS second meter (primary variant: the point of buying it)
  "p1"  the DC drive's own meter
"""
from __future__ import annotations

import statistics

METER = "p1"
SECOND_METER = False
DRIVE = "triac"


class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.plan = [
            {"hours": 48, "A": {"gas": "Ar", "wire": "treated", "power_w": 48.0, "cal_w": 0.0},
             "B": {"gas": "Ar", "wire": "untreated", "power_w": 48.0, "cal_w": 0.0}},
            {"hours": 24 * 30, "A": {"gas": "H2", "wire": "treated", "power_w": 48.0, "cal_w": 0.0},
             "B": {"gas": "H2", "wire": "untreated", "power_w": 48.0, "cal_w": 0.0}},
        ]
        self.seen: list[dict] = []

    def setup(self) -> dict:
        return {"calorimeter": "isoperibolic", "drive": DRIVE, "second_meter": SECOND_METER,
                "ref_heater": False}

    def next_epoch(self, data):
        if data is not None:
            self.seen.append(data)
        i = len(self.seen)
        return self.plan[i] if i < len(self.plan) else None

    @staticmethod
    def _p(cell: dict) -> list:
        key = "p2_w" if METER == "p2" and cell["p2_w"][0] is not None else "p1_w"
        return cell[key]

    def conclude(self) -> dict:
        cal, run = self.seen
        k = {}
        for c in "AB":
            n = len(cal[c]["signal"])
            tail = slice(n // 2, n)  # skip the settling half
            k[c] = statistics.mean(self._p(cal[c])[tail]) / statistics.mean(cal[c]["signal"][tail])
        pA, pB = self._p(run["A"]), self._p(run["B"])
        diff = [
            (run["A"]["signal"][i] * k["A"] - pA[i])
            - (run["B"]["signal"][i] * k["B"] - pB[i])
            for i in range(len(run["t_h"]))
        ]
        hourly = [statistics.mean(diff[i:i + 6]) for i in range(0, len(diff) - 5, 6)]
        win = 24 * 5
        best = None
        for start in range(0, len(hourly) - win + 1, 24):
            w = hourly[start:start + win]
            m, se = statistics.mean(w), statistics.stdev(w) / len(w) ** 0.5
            if best is None or m / se > best[0] / best[1]:
                best = (m, se)
        m, se = best
        return {"claim": m / se >= 3.0, "excess_w": m, "sigma_w": se}
