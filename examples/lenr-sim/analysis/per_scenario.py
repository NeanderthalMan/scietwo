"""Run one solver over a scenario set and record each scenario's hidden truth beside its outcome.

Run it from the directory that holds solver.py; <sim_dir> holds sim.py and bench.py. The solver
sees only instrument data, as in bench.py. The truth is read after each run, only to label outcomes.
Used by LENR-workpackage-analysis.pdf.

usage: python per_scenario.py <set> <out.json> <sim_dir> [n]
sets: bench (the 48 benchmark scenarios), lowp (effect scenarios with trigger 10-32 W, seeds 9e6..),
      lowp_ctrl (same seeds, trigger left as drawn)"""
import json, sys, random
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, sys.argv[3])
import sim, bench

def scen(kind):
    if kind == "bench":
        return bench.scenarios(False)
    out = []
    for i in range(int(sys.argv[4]) if len(sys.argv) > 4 else 200):
        sc = sim.Scenario(9_000_000 + i, effect=True)
        if kind == "lowp":
            sc.p_star_w = random.Random(9_500_000 + i).uniform(10.0, 32.0)
        out.append(sc)
    return out

scs = scen(sys.argv[1])
def go(sc):
    r = bench.run_one(sc)
    r.update(seed=sc.seed, effect_w=sc.effect_w, p_star_w=sc.p_star_w, duty=sc.duty,
             oxide_treated_kj=sc.oxide_kj["treated"], triac_b1_A=sc.triac_b1["A"],
             triac_b1_B=sc.triac_b1["B"], gamma_A=sc.gamma["A"], gamma_B=sc.gamma["B"],
             k0_A=sc.k0["A"], k0_B=sc.k0["B"], wire_k_treated=sc.wire_k["treated"],
             wire_k_untreated=sc.wire_k["untreated"], tc_drift_A=sc.tc_drift["A"], tc_drift_B=sc.tc_drift["B"])
    return r
with ThreadPoolExecutor(8) as ex:
    rows = list(ex.map(go, scs))
json.dump(rows, open(sys.argv[2], "w"), indent=0)
eff=[r for r in rows if r["effect"]]; nul=[r for r in rows if not r["effect"]]
p = sum(r["claim"] and r["visible"] for r in eff)/max(1,len(eff)); f = sum(r["claim"] for r in nul)/max(1,len(nul))
print(sys.argv[1], "power", round(p,3), "fpr", round(f,3), "score", round(p-5*f,3), "fail", sum(not r["ok"] for r in rows))
