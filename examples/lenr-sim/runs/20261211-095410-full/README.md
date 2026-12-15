# Full run: a decisive excess-heat test in a simulated calorimetry lab

This run took [`examples/lenr-sim.yaml`](../../../lenr-sim.yaml) through every stage of the pipeline, from seeds (§3.1) to meta-review (§3.6). It ran between 2026-12-11 and 2026-12-14 with `claude-opus-5-5` (effort high) on the Claude Code backend, and the total logged spend was **$18.71**.

The benchmark is a simulated MFMP-style Celani-wire lab ([../../NOTES.md](../../NOTES.md)). The experimenter has to find a small, intermittent excess-heat effect hidden among planted calorimetric artefacts, and it is scored as `decisive_score = power − 5·FPR` over 48 scenarios (24 with an effect, 24 nulls).

**Result:** the run's score rose from **−2.21** for the MFMP-practice baseline to **0.833** for the selected method, and the meta-reviewer accepted the paper.

An analysis of the whole LENR workpackage (the seeds run, this simulator and this run) is in [../../LENR-workpackage-analysis.pdf](../../LENR-workpackage-analysis.pdf); it opens with a plain-language summary. Its technical part re-scores every solver independently, and it adds two findings. First, the telegraph seed solver is clock-seeded, so its recorded 0.667 was one draw; over 20 draws it averages 0.82. Second, the evolved designs rely on the trigger range stated in `NOTES.md`.

| | decisive_score | power | FPR | magnitude error | cost / scenario | days |
|---|---|---|---|---|---|---|
| Baseline (MFMP practice: Ar calibration, 30 days in H2 at 48 W, 3σ) | −2.208 | 0.50 | 0.54 | 4.58 | $5,660 | 32 |
| Selected: screen-then-confirm on a DC drive, with placebo veto | **0.833** | 0.833 | 0 | 0.10 | $7,959 | 31 |

## Stage by stage

**3.1 Seeds.** The seeds stage found 10 limitations, and every one matched an artefact planted in `sim.py`. It produced 8 seed ideas, with novelty scores from 3.5 to 4.5.

**3.2–3.3 Evaluate and evolve.** The loop ran 2 rounds and stopped once it had 4 good ideas. Scores are on the full benchmark:

| Idea | Origin | decisive_score |
|---|---|---|
| Screen-then-confirm telegraph fingerprint on a clean DC drive, with a control-cell placebo veto | evolved | **0.833** |
| Telegraph-noise fingerprinting under randomized high/low power dithering | seed | 0.667 |
| Gas-chopped lock-in calorimetry with a held-out confirmation | seed | 0.625 |
| Isothermal power-compensation servo calorimetry | seed | 0.458 |

**3.4 Ablate.** Re-running the selected method reproduced 0.833 exactly. The critic's verdict was *attributable*: dithering, the self-referenced ratio and held-out confirmation on a clean drive do the work.

| Ablation | decisive_score |
|---|---|
| No held-out confirmation (single stage, strict α) | 0.042 |
| No placebo veto | 0.958 |
| Triac drive, single meter | −1.04 |
| No dithering (plain A−B difference) | −0.875 |
| Mean statistic instead of the telegraph LLR | 0.875 |

Two of these ablations score higher than the full method: dropping the veto, and swapping in the mean statistic. So those two components are dead weight. Ablate does not adopt a better ablation, which is tracked as a separate issue.

**3.5 Write.** The paper went through 2 review rounds plus an independent final review, scoring **5.0 → 6.0 → 6.5** out of 10. Round 1 asked for three rebuttal experiments, and the pipeline ran all of them:

| Rebuttal experiment | Result |
|---|---|
| Seed variance | The selected method averages 0.85 over 10 design seeds. The no-veto variant averages 0.933 and beats it in 10 of 10 seeds. |
| Large null calibration | On 1,000 fresh nulls the FPR is 0.006 (95% CI 0.002–0.013), above the nominal 0.0025, because the stage-1 screen flags 9.1% of nulls instead of 5%. Power on 1,000 fresh effect scenarios is 0.823 (0.894 without the veto). |
| Equipment-matched baseline | Giving MFMP practice a DC drive and true-RMS meters scores −2.25. The design, not the equipment, accounts for the gain (+3.08). |

The paper changed its claims to match these results. It recommends the no-veto variant, and it replaces "FPR = 0" with the measured rate.

**3.6 Meta-review.** The meta-reviewer accepted the paper in round 1, so no refinement ran. Its weaknesses, none of which it judged to overturn the main claim, were:
- the scored configuration keeps a veto that hurts;
- stage 1 is anti-conservative, and alpha-spending was not tried;
- no in-situ reference-heater competitor was compared, and no sensitivity analysis was done;
- external validity depends on the simulator;
- novelty is modest.

The meta-review stage came from PR #8 (`bbc7837`) before that PR was merged.

## Files

| Path | What it holds |
|---|---|
| `final/paper.md` | the accepted paper |
| `final/meta-review.md` | the meta-reviewer's decision and reasons |
| `final/reviews.md`, `final/final-review.md` | review rounds, rebuttal responses and the independent final review |
| `paper/` | the §3.5 output before meta-review (identical text) |
| `artifacts/` | each stage's saved output: `limitations`, `seed_ideas`, `baseline`, `evolution`, `selection`, `traces`, `ablation`, `paper`, `meta` |
| `work/<name>/` | each coding-agent workspace: `solver.py`, the agent's `NOTES.md`, the measured `results.json`, and the rebuttal experiments' own scripts and outputs |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |
| `problem.yaml`, `config.yaml` | the problem and budgets as the run saw them |

The workspaces leave out `sim.py` and `bench.py`. Both are protected files, byte-identical to [`../../sim.py`](../../sim.py) and [`../../bench.py`](../../bench.py). To re-score a solver, put it in a directory beside copies of them:

```sh
mkdir /tmp/rescore && cp examples/lenr-sim/{sim,bench}.py /tmp/rescore/
cp examples/lenr-sim/runs/20261211-095410-full/work/idea-screen-then-confirm-telegraph-fingerprin/solver.py /tmp/rescore/
cd /tmp/rescore && python3 bench.py    # writes results.json; decisive_score 0.833 (checked 2026-12-14)
```

Local paths in the logs were rewritten to repo-relative ones (`examples/lenr-sim/runs/20261211-095410-full/…`).
