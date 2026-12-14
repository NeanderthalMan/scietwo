"""Baseline experimenter: MFMP's Celani-wire practice, as summarised in NOTES.md.

Two isoperibolic cells on triac drives with one power meter each: the treated wire in cell A,
an untreated wire in cell B as the "inactive control". Both cells are calibrated for two days
in argon at 48 W, then run in hydrogen at 48 W for 30 days. Each cell's power out is its
temperature rise times the conductance from the argon calibration. The excess is A's
(out - in) minus B's, and the analysis reports the best 5-day window, with a standard error
from the scatter of hourly means inside it. It claims an effect at 3 sigma.

bench.py is the harness and sim.py the simulated lab; do not change either.

Interface, called by bench.py in a separate process:
    Experimenter(info)               info: limits, costs, gases, wires (see sim.info())
    .setup() -> dict                 calorimeter: isoperibolic|seebeck, drive: triac|dc,
                                     second_meter: bool, ref_heater: bool
    .next_epoch(data) -> dict|None   data: what the instruments showed in the last epoch
                                     (None at the start). Return the next epoch:
                                     {"hours": h, "A": {"gas", "wire", "power_w", "cal_w"},
                                     "B": {...}}, or None to stop.
    .conclude() -> dict              {"claim": bool, "excess_w": float, "sigma_w": float}

Instrument data per epoch: t_h, room_c, and per cell: signal (temperature rise in K for
isoperibolic, heat flow in W for Seebeck), p1_w (meter 1), p2_w (meter 2 or None), each one
value per 10-minute sample; plus cost_usd_so_far.
"""
from __future__ import annotations

import statistics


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
        return {"calorimeter": "isoperibolic", "drive": "triac", "second_meter": False,
                "ref_heater": False}

    def next_epoch(self, data):
        if data is not None:
            self.seen.append(data)
        i = len(self.seen)
        return self.plan[i] if i < len(self.plan) else None

    def conclude(self) -> dict:
        cal, run = self.seen
        k = {}
        for c in "AB":
            n = len(cal[c]["signal"])
            tail = slice(n // 2, n)  # skip the settling half
            k[c] = statistics.mean(cal[c]["p1_w"][tail]) / statistics.mean(cal[c]["signal"][tail])
        diff = [
            (run["A"]["signal"][i] * k["A"] - run["A"]["p1_w"][i])
            - (run["B"]["signal"][i] * k["B"] - run["B"]["p1_w"][i])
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
