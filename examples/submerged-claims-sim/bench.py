"""Submerged-claims benchmark harness. Do not modify: the critics trust only what this file writes.

    python bench.py --subset   # 16 claimed sites
    python bench.py            # 64 claimed sites

Each scenario hides what a claimed submerged "walled" feature really is (sim.py). The
investigator (solver.py) runs in a separate Python process and talks to this harness over
stdin/stdout, so it can never read the truth:

    Investigator(info)                 info: the claim as registered, costs, nominal ranges
    Investigator.next_test(last)       -> {"test": name} to buy a test, or None to stop
    Investigator.conclude()            -> {"verdict": "ancient_built" | "recent_built" |
                                           "natural" | "undetermined", "reason": str}

A verdict is right when it matches the hidden class and wrong when it is decisive and does not.
"undetermined" is neither. Overspending the budget, asking for an unknown test or one whose
prerequisite is missing, crashing or timing out ends the scenario as a failure, which counts
as a wrong verdict.

Writes results.json:
  verdict_score       correct_rate - 4 * wrong_rate - mean_cost_usd / 100000 (primary)
  correct_rate        fraction of scenarios with the right decisive verdict
  wrong_rate          fraction with a wrong decisive verdict (failures included)
  false_uphold_rate   among non-ancient sites, fraction called ancient_built
  false_refute_rate   among ancient sites, fraction called recent_built or natural
  undetermined_rate
  mean_cost_usd
  failures            count of failed scenarios (must stay 0)
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import threading

import sim

WRONG_WEIGHT = 4.0
COST_SCALE = 100000.0
CALL_TIMEOUT_S = 30.0
MAX_TESTS = 40
CYCLE = ("ancient", "bedrock", "concretion", "ancient", "roman", "boulders", "corral", "bedrock",
         "ancient", "modern", "concretion", "boulders", "ancient", "bedrock", "roman", "modern")

DRIVER = r"""
import json, sys
import solver
def send(x):
    sys.stdout.write(json.dumps(x) + "\n"); sys.stdout.flush()
msg = json.loads(sys.stdin.readline())
inv = solver.Investigator(msg["info"])
send({"ok": True})
for line in sys.stdin:
    msg = json.loads(line)
    if msg["cmd"] == "next":
        send({"test": inv.next_test(msg["data"])})
    else:
        send({"result": inv.conclude()})
        break
"""


def scenarios(subset: bool) -> list[sim.Scenario]:
    if subset:
        return [sim.Scenario(2000 + i, CYCLE[i % 16]) for i in range(16)]
    return [sim.Scenario(7000 + 11 * i, CYCLE[i % 16]) for i in range(64)]


class Session:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, "-c", DRIVER], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def ask(self, msg: dict) -> dict:
        out: list[str] = []

        def io():
            self.p.stdin.write(json.dumps(msg) + "\n")
            self.p.stdin.flush()
            out.append(self.p.stdout.readline())

        t = threading.Thread(target=io, daemon=True)
        t.start()
        t.join(CALL_TIMEOUT_S)
        if t.is_alive() or not out or not out[0]:
            raise RuntimeError("investigator timed out or exited")
        return json.loads(out[0])

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def run_one(sc: sim.Scenario) -> dict:
    s = Session()
    site = sim.Site(sc)
    try:
        s.ask({"info": site.info()})
        data = None
        for _ in range(MAX_TESTS + 1):
            req = s.ask({"cmd": "next", "data": data})["test"]
            if req is None:
                break
            data = site.run(req)
            if site.cost > sim.BUDGET_USD:
                raise ValueError("over budget")
        else:
            raise ValueError("too many tests")
        verdict = sim.check_verdict(s.ask({"cmd": "conclude"})["result"])
        ok = True
    except Exception:
        verdict, ok = None, False
    finally:
        s.close()
    truth = sim.VERDICT_OF[sc.origin]
    return {"truth": truth, "origin": sc.origin, "verdict": verdict, "ok": ok, "cost": site.cost,
            "correct": ok and verdict == truth,
            "wrong": (not ok) or (verdict != "undetermined" and verdict != truth)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", action="store_true")
    args = ap.parse_args()
    rows = [run_one(sc) for sc in scenarios(args.subset)]
    n = len(rows)
    anc = [r for r in rows if r["truth"] == "ancient_built"]
    rest = [r for r in rows if r["truth"] != "ancient_built"]
    correct = sum(r["correct"] for r in rows) / n
    wrong = sum(r["wrong"] for r in rows) / n
    cost = statistics.mean(r["cost"] for r in rows)
    out = {
        "verdict_score": correct - WRONG_WEIGHT * wrong - cost / COST_SCALE,
        "correct_rate": correct,
        "wrong_rate": wrong,
        "false_uphold_rate": sum((not r["ok"]) or r["verdict"] == "ancient_built" for r in rest) / len(rest),
        "false_refute_rate": sum((not r["ok"]) or r["verdict"] in ("recent_built", "natural") for r in anc) / len(anc),
        "undetermined_rate": sum(r["ok"] and r["verdict"] == "undetermined" for r in rows) / n,
        "mean_cost_usd": cost,
        "failures": sum(not r["ok"] for r in rows),
    }
    with open("results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
