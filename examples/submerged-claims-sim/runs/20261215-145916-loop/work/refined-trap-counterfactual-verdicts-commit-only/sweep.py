"""Helper: run bench.py under solver env settings (MODE, TAU, CAP) and print a table."""
import json, os, subprocess, sys
def run(mode, tau, cap, subset):
    env = dict(os.environ, SOLVER_MODE=mode, SOLVER_TAU=str(tau), SOLVER_CAP=str(cap))
    cmd = [sys.executable, "bench.py"] + (["--subset"] if subset else [])
    subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
    return json.load(open("results.json"))
if __name__ == "__main__":
    modes = sys.argv[1].split(","); taus = [float(x) for x in sys.argv[2].split(",")]
    caps = [float(x) for x in sys.argv[3].split(",")]; subset = len(sys.argv) > 4 and sys.argv[4] == "sub"
    for mode in modes:
        for cap in caps:
            for tau in taus:
                r = run(mode, tau, cap, subset)
                print(f"{mode:13s} cap={cap:6.0f} tau={tau:.2f} score={r['verdict_score']:+.3f} "
                      f"corr={r['correct_rate']:.3f} wrong={r['wrong_rate']:.3f} fR={r['false_refute_rate']:.3f} "
                      f"fU={r['false_uphold_rate']:.3f} und={r['undetermined_rate']:.3f} "
                      f"cost={r['mean_cost_usd']:.0f} fail={r['failures']}", flush=True)
