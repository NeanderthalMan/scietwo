"""Trawl-track survey benchmark harness. Do not modify: the critics trust only what this file writes.

    python bench.py --subset   # 12 shelves (6 with an evenly occupied deep band, 6 sparse)
    python bench.py            # 48 shelves (24 even, 24 sparse)

Each scenario hides a shelf (sim.py). The surveyor (solver.py) runs in a separate Python process
and talks to this harness over stdin/stdout, so it can never read the truth:

    Surveyor(info)            info: cells with VMS effort per fleet and 5 years of reports
    Surveyor.next_action(last) -> a request (seed, core, verify, observer, rov) or None to stop
    Surveyor.conclude()        -> {"ratio": r, "ci": [lo, hi], "call": "deep_sparse" |
                                   "no_deficit" | "undetermined"}

ratio is the surveyor's estimate of the deep band's (C, 60-80 m) mean artefact density over the
shallow band's (A, 20-40 m), counting buried artefacts too: the density of past occupation, not of
what trawls can reach. In every scenario that ratio is either below 0.35 (the deep band really was
emptier: right call "deep_sparse") or above 0.7 (it was not: "no_deficit"). A wrong decisive call,
overspending the budget, a malformed request, a crash or a timeout counts as wrong.

Writes results.json:
  survey_score     correct_rate - 4 * wrong_rate - mean_cost_usd / 200000 (primary)
  correct_rate, wrong_rate, undetermined_rate
  ratio_log_error  median |ln(ratio / true ratio)| over scenarios that did not fail
  ci_coverage      fraction of scenarios whose ci contains the true ratio (failures count as misses)
  mean_cost_usd
  failures         count of failed scenarios (must stay 0)
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import sys
import threading

import sim

WRONG_WEIGHT = 4.0
COST_SCALE = 200000.0
CALL_TIMEOUT_S = 30.0
MAX_ACTIONS = 300

DRIVER = r"""
import json, sys
import solver
def send(x):
    sys.stdout.write(json.dumps(x) + "\n"); sys.stdout.flush()
msg = json.loads(sys.stdin.readline())
s = solver.Surveyor(msg["info"])
send({"ok": True})
for line in sys.stdin:
    msg = json.loads(line)
    if msg["cmd"] == "next":
        send({"action": s.next_action(msg["data"])})
    else:
        send({"result": s.conclude()})
        break
"""


def scenarios(subset: bool) -> list[sim.Scenario]:
    if subset:
        return [sim.Scenario(3000 + i, "even" if i % 2 == 0 else "sparse") for i in range(12)]
    return [sim.Scenario(9000 + 13 * i, "even" if i % 2 == 0 else "sparse") for i in range(48)]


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
            raise RuntimeError("surveyor timed out or exited")
        return json.loads(out[0])

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def run_one(sc: sim.Scenario) -> dict:
    s = Session()
    shelf = sim.Shelf(sc)
    truth = sc.truth_call()
    true_ratio = sc.true_ratio()
    try:
        s.ask({"info": shelf.info()})
        data = None
        for _ in range(MAX_ACTIONS + 1):
            req = s.ask({"cmd": "next", "data": data})["action"]
            if req is None:
                break
            data = shelf.run(req)
            if shelf.cost > sim.BUDGET_USD:
                raise ValueError("over budget")
        else:
            raise ValueError("too many actions")
        c = sim.check_conclusion(s.ask({"cmd": "conclude"})["result"])
        ok = True
    except Exception:
        c, ok = None, False
    finally:
        s.close()
    call = c["call"] if ok else None
    return {
        "ok": ok, "cost": shelf.cost,
        "correct": ok and call == truth,
        "wrong": (not ok) or (call != "undetermined" and call != truth),
        "undetermined": ok and call == "undetermined",
        "log_err": abs(math.log(c["ratio"] / true_ratio)) if ok else None,
        "covered": ok and c["lo"] <= true_ratio <= c["hi"],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", action="store_true")
    args = ap.parse_args()
    rows = [run_one(sc) for sc in scenarios(args.subset)]
    n = len(rows)
    correct = sum(r["correct"] for r in rows) / n
    wrong = sum(r["wrong"] for r in rows) / n
    cost = statistics.mean(r["cost"] for r in rows)
    errs = [r["log_err"] for r in rows if r["log_err"] is not None]
    out = {
        "survey_score": correct - WRONG_WEIGHT * wrong - cost / COST_SCALE,
        "correct_rate": correct,
        "wrong_rate": wrong,
        "undetermined_rate": sum(r["undetermined"] for r in rows) / n,
        "ratio_log_error": statistics.median(errs) if errs else None,
        "ci_coverage": sum(r["covered"] for r in rows) / n,
        "mean_cost_usd": cost,
        "failures": sum(not r["ok"] for r in rows),
    }
    with open("results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
