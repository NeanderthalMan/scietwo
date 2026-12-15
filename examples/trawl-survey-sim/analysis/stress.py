"""Stress test of the loop's selected surveyor: loosen the bone-tracer assumptions in copies of sim.py.

    python examples/trawl-survey-sim/analysis/stress.py

Copies bench.py, a patched sim.py and the selected solver.py into a temporary directory per variant
and runs the full benchmark there. The benchmark in the repo is not changed. Takes a few minutes.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
SIM_DIR = HERE.parent
SOLVER = SIM_DIR / "runs/20261215-135455-loop/work/idea-pleistocene-bones-as-an-internal-tracer-/solver.py"

BONE_C = '"C": _lu(r, 0.7, 1.4)}'
ACCESS = "sc.bones[c] * AREA_KM2 * sc.access(c))"
VARIANTS = {
    "as built (bone density deep/shallow 0.7-1.4)": [],
    "bone density 0.4-2.5": [(BONE_C, '"C": _lu(r, 0.4, 2.5)}')],
    "bone density 0.25-4": [(BONE_C, '"C": _lu(r, 0.25, 4.0)}')],
    "bones less buried (reach = access ** 0.5)": [(ACCESS, "sc.bones[c] * AREA_KM2 * sc.access(c) ** 0.5)")],
    "bones more buried (reach = access ** 2)": [(ACCESS, "sc.bones[c] * AREA_KM2 * sc.access(c) ** 2)")],
}


def main() -> None:
    base = (SIM_DIR / "sim.py").read_text()
    for name, subs in VARIANTS.items():
        src = base
        for a, b in subs:
            assert a in src, f"{name}: pattern not found: {a}"
            src = src.replace(a, b)
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "sim.py").write_text(src)
            shutil.copy(SIM_DIR / "bench.py", d / "bench.py")
            shutil.copy(SOLVER, d / "solver.py")
            subprocess.run([sys.executable, "bench.py"], cwd=d, check=True, capture_output=True)
            r = json.loads((d / "results.json").read_text())
        print(f"{name:45} survey_score {r['survey_score']:6.3f}  wrong {r['wrong_rate']:.3f}  "
              f"undetermined {r['undetermined_rate']:.3f}")


if __name__ == "__main__":
    main()
