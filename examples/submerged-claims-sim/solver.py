"""Baseline investigator: how contested submerged-ruin claims are usually argued.

One expert looks at the claimant's images, unblinded, and says whether the feature looks built.
If it does, a radiocarbon date on the encrustation of a block settles its age: a crust older
than 3,000 years is read as an ancient structure, a younger one as a recent work. If it does not
look built, it is called natural. (This dates the wrong event: a crust records when marine
growth started on the surface, not when anyone placed the block.)

bench.py is the harness and sim.py the simulated sites; do not change either.

Interface, called by bench.py in a separate process:
    Investigator(info)            info: located, depth_m (None if not located), candidate_depths_m,
                                  footage, footage_scaled, n_blocks, n_displaced, budget_usd,
                                  costs, tests, verdicts, image_years, now, nominal
    .next_test(data) -> dict|None data: the last test's result (None at the start). Return
                                  {"test": name} for the next test, or None to stop.
    .conclude() -> dict           {"verdict": "ancient_built" | "recent_built" | "natural" |
                                  "undetermined", "reason": str}

See NOTES.md for what each test returns and costs.
"""
from __future__ import annotations


class Investigator:
    def __init__(self, info: dict):
        self.info = info
        self.plan = ["expert_look", "encrust_c14"]
        self.seen: list[dict] = []

    def next_test(self, data):
        if data is not None:
            self.seen.append(data)
            if data["test"] == "expert_look" and not data["looks_built"]:
                return None
        i = len(self.seen)
        return {"test": self.plan[i]} if i < len(self.plan) else None

    def conclude(self) -> dict:
        look = self.seen[0]
        if not look["looks_built"]:
            return {"verdict": "natural", "reason": "expert: does not look built"}
        crust = self.seen[1]["crust_age_years"]
        if crust >= 3000:
            return {"verdict": "ancient_built", "reason": f"looks built; crust {crust} yr"}
        return {"verdict": "recent_built", "reason": f"looks built; crust only {crust} yr"}
