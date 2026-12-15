# Loop run: an effort-corrected trawl bycatch survey of a simulated drowned shelf

This run took [`examples/trawl-survey-sim.yaml`](../../../trawl-survey-sim.yaml) through seeds
(§3.1), evaluate and evolve (§3.2–3.3) and ablate (§3.4). It ran on 2026-12-15 with
`claude-opus-5-5` (effort high) on the Claude Code backend, and the total logged spend was
**$8.02**. Write and meta-review were not run: the output wanted here is a protocol, not a paper.

The benchmark is a simulated drowned shelf in three depth bands, fished by three fleets
([../../NOTES.md](../../NOTES.md)). The surveyor has to call whether the deep band (60–80 m) was
really emptier than the shallow band (20–40 m), or say it cannot tell. Uneven effort, a fleet that
never reports, sand burial, depletion, and false, later or misplaced reports all stand in the way.
Score: `survey_score = correct − 4·wrong − cost/200,000` over 48 shelves.

**Result:** the score rose from **−0.98** for the find-spot-map baseline to **+0.45** for the
selected method, a bone-tracer estimator that costs about $800 per shelf.

| | survey_score | correct | wrong | undetermined | median \|log error\| | interval coverage | cost / shelf |
|---|---|---|---|---|---|---|---|
| Baseline (find-spot map: raw reports per km², deep vs shallow, call at 0.5) | −0.979 | 0.60 | 0.40 | 0 | 0.80 | 0.31 | $0 |
| Selected: Pleistocene bones as an internal tracer | **0.454** | 0.63 | 0.04 | 0.33 | 0.49 | 0.94 | $815 |

## Stage by stage

**3.1 Seeds.** The seeds stage found 10 limitations, and each matched a confound planted in
`sim.py`: no effort correction, fleets that report differently, burial, depletion, false reports,
misplacement, a fixed cutoff that never abstains, badly calibrated intervals, an unused budget, and
one rule for every shelf. It produced 8 seed ideas, with novelty scores from 3.5 to 4.5.

**3.2–3.3 Evaluate and evolve.** The loop stopped once it had 4 good ideas. Scores are on the
full benchmark:

| Idea | Origin | survey_score |
|---|---|---|
| Pleistocene bones as an internal tracer: an artefact-to-bone ratio-of-ratios estimator | seed | **0.454** |
| Covariance-intersection fusion of the bone tracer and an effort-corrected catch-per-effort ratio | evolved | 0.409 |
| Tracer-anchored fusion, gated by a consistency check | evolved | 0.346 |
| Fleet-as-own-control depletion contrast with value-of-information purchases | seed | 0.266 |

**The selected method.** Bones of Pleistocene animals come up in the same nets as the artefacts,
so they share fishing effort, fleet reporting, depletion and burial. Their ratio cancels all four:

  R = (genuine artefacts in C / bones in C) ÷ (genuine artefacts in A / bones in A)

The share of artefact reports that are genuine comes from verifying samples of reports, bought
in batches of about 20 (two-thirds from the deep band), stopping when the posterior is decisive or
another batch is not worth its cost. The unknown ratio of bone densities between the bands is
carried as a prior (log-sd 0.25). The method calls only when the posterior odds clear the 4:1
penalty for a wrong call.

**3.4 Ablate.** Re-running the method reproduced 0.454 exactly. The critic's verdict was
*attributable*: the bone tracer and the verification do the work.

| Ablation | survey_score |
|---|---|
| Bones replaced by area (no tracer) | −0.796 |
| Bones replaced by VMS effort | −0.879 |
| No verification of reports | −0.313 |
| Always call, never abstain | 0.371 |
| No prior on the bone density ratio | 0.454 |

## Stress test (ours, after the run)

The method rests on bones being a fair tracer: about as dense in the deep band as in the shallow
one, and buried and recovered the same way as artefacts. The simulator builds both in. We reran the
selected solver on copies of `sim.py` with each assumption loosened ([`../../analysis/stress.py`](../../analysis/stress.py) reproduces this; the benchmark itself is
unchanged):

| Variant of the simulator | survey_score | wrong |
|---|---|---|
| As built (deep/shallow bone density 0.7–1.4) | 0.454 | 0.04 |
| Bone density ratio 0.4–2.5 | 0.371 | 0.06 |
| Bone density ratio 0.25–4 | 0.246 | 0.10 |
| Bones less affected by burial than artefacts (reach ∝ √access) | 0.641 | 0.02 |
| Bones more affected by burial than artefacts (reach ∝ access²) | 0.016 | 0.13 |

So the method tolerates not knowing how dense the bones are. It fails when bones and artefacts
are not buried alike: then the tracer stops cancelling burial, and the deep band's artefacts are
under- or over-counted. A field protocol built on it must first test that bones and artefacts are
buried and recovered alike (see
[../../../sunken-coastlines/trawl-survey-protocol.md](../../../sunken-coastlines/trawl-survey-protocol.md)).

## Files

- `artifacts/`: limitations, seed ideas, traces (every measurement and verdict), evolution,
  selection and ablation records.
- `work/<idea>/solver.py`: the code for each idea and ablation, with its `results.json`.
  The selected method is `work/idea-pleistocene-bones-as-an-internal-tracer-/solver.py`.
- `events.jsonl`: every model call, with its cost.
