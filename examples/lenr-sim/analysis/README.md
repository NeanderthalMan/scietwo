# LENR workpackage analysis: sources

Everything needed to rebuild `../LENR-workpackage-analysis.pdf` lives here.

| Path | What it is |
|---|---|
| `per_scenario.py` | Runs one solver over a scenario set and records each scenario's hidden truth beside the outcome. It produced every file in `report/technical/data/`. |
| `report/plain.py` | Part 1, the plain-language summary. |
| `report/technical/charts.py`, `build.py` | Part 2, the technical report: five charts, then the HTML. |
| `report/technical/data/` | The re-scoring data, committed (see below). |
| `report/build.sh` | Builds both parts and joins them into the PDF. |

The calibration figure (Figure 3) reads `calib_results.json` straight from the run, at
`runs/20261211-095410-full/work/rebuttal-r1-large-null-calibration/`.

## Rebuild the PDF

```sh
examples/lenr-sim/analysis/report/build.sh
```

Needs python3 with matplotlib, Google Chrome or Chromium (set `CHROME=` if it is somewhere
unusual), and ghostscript or poppler's `pdfunite`. It uses the committed data and does not
rerun any solver, so it takes a few seconds. Build output goes to gitignored `out/` folders.

The text is the same on any machine, but the fonts are whatever the machine has.
Georgia and Helvetica are on macOS; a Linux box falls back to DejaVu, so lines wrap differently.

## Regenerate the data

The data are committed because they are slow to make and one set cannot be reproduced
exactly (see `tele/` below). Run every command from the directory that holds the solver;
the last argument names the directory that holds `sim.py` and `bench.py`:

```sh
L=$PWD/examples/lenr-sim; A=$L/analysis/per_scenario.py
D=$L/analysis/report/technical/data; W=$L/runs/20261211-095410-full/work
```

**`bench_<solver>.json`**: the 48 benchmark scenarios, one file for each of the ten solvers
named in the file names (each is a directory under `$W`):

```sh
for s in baseline idea-screen-then-confirm-telegraph-fingerprin \
         idea-telegraph-noise-fingerprinting-detect-th \
         idea-gas-chopped-lock-in-calorimetry-randomiz-2 \
         idea-isothermal-power-compensation-servo-calo \
         ablation-r1-mean-statistic ablation-r1-no-confirm-strict \
         ablation-r1-no-dither-ab-difference ablation-r1-no-placebo-veto \
         ablation-r1-triac-single-meter; do
  (cd $W/$s && python3 $A bench $D/bench_$s.json $L)
done
```

**`stress/`**: the low-trigger stress test (Figure 5). For each of five solvers, 200 effect
scenarios with the trigger as drawn (`lowp_ctrl`), then the same seeds with the trigger
redrawn from 10–32 W (`lowp`):

```sh
for s in baseline idea-screen-then-confirm-telegraph-fingerprin ablation-r1-no-placebo-veto \
         idea-gas-chopped-lock-in-calorimetry-randomiz-2 \
         idea-isothermal-power-compensation-servo-calo; do
  (cd $W/$s && python3 $A lowp_ctrl $D/stress/lowp_ctrl_$s.json $L 200 \
             && python3 $A lowp      $D/stress/lowp_$s.json      $L 200)
done
```

**`tele/`**: 20 independent benchmark runs of the telegraph seed solver (Figure 4):

```sh
cd $W/idea-telegraph-noise-fingerprinting-detect-th
for i in $(seq 1 20); do python3 $A bench $D/tele/run$i.json $L; done
```

That solver seeds itself from `time.time_ns()` (Finding A in the report), so a new set of
draws will differ from the committed one. That is why the data are committed.
`charts.py` derives the scores the prose quotes from these files and writes them to
`out/derived.json`.
