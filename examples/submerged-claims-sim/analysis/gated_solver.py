"""The loop's selected investigator plus one gate (ours, after the run): uphold the claim only on
positive evidence of age.

The selected method (leave-one-family-out verdicts) often reached `ancient_built` by elimination:
no historic record found, present in the earliest images, looks built. In the simulator that
works because records exist at known rates; in the field a missing record is weak evidence, and
the same reasoning upheld 2 of 8 Roman sites as ancient. This wrapper keeps every other verdict
and only checks an `ancient_built`: it must rest on at least one dating line that measures the
event the claim is about:

  * prehistoric diagnostic artefacts in context (artefact_search), or
  * a foundation bracket whose younger bound is older than 4,500 years (bracket), or
  * a calibrated pedestal clock giving more than 4,500 years in the wear window (pedestal +
    pedestal_cal).

Surviving the wave forcing (hydro) is not on the list: it is a necessary condition only (Roman
blocks that withstood 1755 also pass it). If no line supports the claim yet, the wrapper buys the
next affordable one, in the order above by cost, and otherwise answers undetermined.

Usage: copy the selected solver.py next to this file as winner_solver.py and this file as
solver.py into a copy of the benchmark (analysis/stress.py does this).
"""
from __future__ import annotations

import winner_solver as w

MIN_AGE_YEARS = 4500
DATING = [["pedestal_cal", "pedestal"], ["artefact_search"], ["bracket"]]
FIELD = ("survey", "artefact_search", "bracket")


class Investigator(w.Investigator):
    def __init__(self, info):
        super().__init__(info)
        self._info = info
        self._seen = {}
        self._queue = []
        self._tried = 0
        self._spent = 0.0

    def _positive_age(self) -> bool:
        s = self._seen
        a = s.get("artefact_search")
        if a and a.get("period") == "prehistoric" and a.get("diagnostic_artefacts", 0) >= 1:
            return True
        b = s.get("bracket")
        if b and b.get("result") == "bracket" and b["latest_years"] > MIN_AGE_YEARS:
            return True
        if "pedestal" in s and "pedestal_cal" in s:
            ped = sorted(p for p in s["pedestal"]["pedestal_mm"] if p is not None)
            if ped:
                yrs = ped[len(ped) // 2] / max(s["pedestal_cal"]["wear_rate_mm_per_yr"], 1e-9)
                if yrs > MIN_AGE_YEARS:
                    return True
        return False

    def next_test(self, data):
        if data is not None:
            self._seen[data["test"]] = data
            self._spent = data.get("cost_usd_so_far", self._spent)
        if self._queue:
            return {"test": self._queue.pop(0)}
        t = super().next_test(data) if not self._tried else None
        if t is not None:
            return t
        if super().conclude()["verdict"] != "ancient_built" or self._positive_age():
            return None
        mult = 1.0 if self._info.get("located") else 3.0
        costs = self._info["costs"]
        for group in DATING[self._tried:]:
            self._tried += 1
            need = [g for g in group if g not in self._seen]
            if not need:
                continue
            if "survey" not in self._seen:
                need = ["survey"] + need
            c = sum(costs[g] * (mult if g in FIELD else 1) for g in need)
            if self._spent + c <= self._info["budget_usd"]:
                self._queue = need[1:]
                return {"test": need[0]}
        return None

    def conclude(self):
        out = super().conclude()
        if out["verdict"] == "ancient_built" and not self._positive_age():
            return {"verdict": "undetermined", "reason": "leans ancient, but no dating line supports it"}
        return out
