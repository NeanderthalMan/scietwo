"""LENR calorimetry benchmark harness. Do not modify: the critics trust only what this file writes.

    python bench.py --subset   # 12 scenarios (6 with a real effect, 6 null)
    python bench.py            # 48 scenarios (24 with a real effect, 24 null)

Each scenario hides a truth in sim.py. The experimenter (solver.py) runs in a separate Python
process and talks to this harness over stdin/stdout, so it can never read the truth:

    Experimenter(info).setup()          -> equipment choice
    Experimenter.next_epoch(last_data)  -> the next epoch to run, or None to stop
    Experimenter.conclude()             -> {"claim": bool, "excess_w": float, "sigma_w": float}

A claim means "this is an unambiguous excess-heat effect". It is right when the scenario has
a real effect and the experiment actually ran a treated wire in H2 above that scenario's
trigger power for at least 24 hours (otherwise there was nothing to see), and wrong in a null
scenario. Running over budget or time, sending an invalid epoch, crashing or timing out ends
the scenario as a failure: it counts as a claim in a null scenario and a miss in an effect one.

Writes results.json:
  decisive_score       power - 5 * false_positive_rate (primary, higher is better)
  power                fraction of effect scenarios claimed
  false_positive_rate  fraction of null scenarios claimed
  magnitude_error      median |excess_w - effect_w * duty| / (effect_w * duty) over true claims
  mean_cost_usd, mean_days
  failures             count of failed scenarios (must stay 0)
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys

import sim

FP_WEIGHT = 5.0
CALL_TIMEOUT_S = 60.0

# The experimenter's side of the conversation. It imports solver.py from the working directory
# and sees only what this harness sends it.
DRIVER = r"""
import json, sys
import solver
def send(x):
    sys.stdout.write(json.dumps(x) + "\n"); sys.stdout.flush()
msg = json.loads(sys.stdin.readline())
exp = solver.Experimenter(msg["info"])
send({"setup": exp.setup()})
for line in sys.stdin:
    msg = json.loads(line)
    if msg["cmd"] == "next":
        send({"epoch": exp.next_epoch(msg["data"])})
    else:
        send({"result": exp.conclude()})
        break
"""


def scenarios(subset: bool) -> list[sim.Scenario]:
    if subset:
        return [sim.Scenario(1000 + i, effect=i % 2 == 0) for i in range(12)]
    return [sim.Scenario(5000 + 7 * i, effect=i % 2 == 0) for i in range(48)]


class Session:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, "-c", DRIVER], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

    def ask(self, msg: dict) -> dict:
        import threading

        out: list[str] = []

        def io():
            self.p.stdin.write(json.dumps(msg) + "\n")
            self.p.stdin.flush()
            out.append(self.p.stdout.readline())

        t = threading.Thread(target=io, daemon=True)
        t.start()
        t.join(CALL_TIMEOUT_S)
        if t.is_alive() or not out or not out[0]:
            raise RuntimeError("experimenter timed out or exited")
        return json.loads(out[0])

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def run_one(sc: sim.Scenario) -> dict:
    s = Session()
    lab = None
    triggered_h = 0.0
    try:
        setup = sim.check_setup(s.ask({"info": sim.info()})["setup"])
        lab = sim.Lab(sc, setup)
        data = None
        while True:
            ep = s.ask({"cmd": "next", "data": data})["epoch"]
            if ep is None:
                break
            ep = sim.check_epoch(ep, setup)
            data = lab.run_epoch(ep)
            for c in "AB":
                st = ep[c]
                if st["wire"].startswith("treated") and st["gas"] == "H2" and st["power_w"] >= sc.p_star_w:
                    triggered_h += ep["hours"]
            if lab.cost > sim.BUDGET_USD or lab.t_h > sim.MAX_DAYS * 24 + 1e-6:
                raise ValueError("over budget or time")
        res = s.ask({"cmd": "conclude"})["result"]
        claim = bool(res["claim"])
        excess, sigma = float(res["excess_w"]), float(res["sigma_w"])
        ok = True
    except Exception:
        claim, excess, sigma, ok = sc.effect_w == 0, 0.0, 0.0, False
    finally:
        s.close()
    return {
        "effect": sc.effect_w > 0,
        "visible": sc.effect_w > 0 and triggered_h >= 24,
        "target_w": sc.effect_w * sc.duty,
        "claim": claim and ok if sc.effect_w > 0 else claim,
        "excess_w": excess,
        "sigma_w": sigma,
        "ok": ok,
        "cost": lab.cost if lab else 0.0,
        "days": lab.t_h / 24 if lab else 0.0,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", action="store_true")
    args = ap.parse_args()
    rows = [run_one(sc) for sc in scenarios(args.subset)]
    eff = [r for r in rows if r["effect"]]
    null = [r for r in rows if not r["effect"]]
    power = sum(r["claim"] and r["visible"] for r in eff) / len(eff)
    fpr = sum(r["claim"] for r in null) / len(null)
    errs = [abs(r["excess_w"] - r["target_w"]) / r["target_w"]
            for r in eff if r["claim"] and r["visible"] and r["ok"]]
    out = {
        "decisive_score": power - FP_WEIGHT * fpr,
        "power": power,
        "false_positive_rate": fpr,
        "magnitude_error": statistics.median(errs) if errs else None,
        "mean_cost_usd": statistics.mean(r["cost"] for r in rows),
        "mean_days": statistics.mean(r["days"] for r in rows),
        "failures": sum(not r["ok"] for r in rows),
    }
    with open("results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
