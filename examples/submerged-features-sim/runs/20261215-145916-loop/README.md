# Loop run: a cheap, fair protocol for verdicts on simulated claims of submerged ruins

This run took [`examples/submerged-claims-sim.yaml`](../../../submerged-claims-sim.yaml) through
seeds (§3.1), evaluate and evolve (§3.2–3.3) and ablate (§3.4). It ran on 2026-12-15 with
`claude-opus-5-5` (effort high) on the Claude Code backend, and the total logged spend was
**$13.04**. Write and meta-review were not run: the output wanted here is a protocol, not a paper.

The benchmark is 64 simulated claimed sites ([../../NOTES.md](../../NOTES.md)), each hiding its
true origin: ancient built, Roman, a fish trap, modern, bedrock, concretions or a boulder field.
The investigator buys tests and returns `ancient_built`, `recent_built`, `natural` or
`undetermined`. Score: `verdict_score = correct − 4·wrong − cost/100,000`, and a wrong refutation of
a real ancient site costs as much as a false upholding.

**Result:** the score rose from **−1.67** for the baseline (an expert look plus a crust date) to
**+0.33** for the selected method. Adding one gate after the run (below) raised it to **+0.42** with
no wrong verdicts at all.

| | verdict_score | correct | wrong | false uphold | false refute | undetermined | cost / site |
|---|---|---|---|---|---|---|---|
| Baseline (expert look + crust date) | −1.672 | 0.47 | 0.53 | 0.00 | 1.00 | 0 | $1,531 |
| Selected: leave-one-family-out verdicts | 0.330 | 0.77 | 0.03 | 0.04 | 0.00 | 0.20 | $31,066 |
| Selected + positive-dating gate (ours) | **0.425** | 0.77 | **0.00** | 0.00 | 0.00 | 0.23 | $34,097 |

**An earlier run was discarded.** The first loop on this problem (20261215-135455, not kept)
reached 0.83. Its method called every natural site from the diver survey alone, because the
simulator then never read a placed block as bonded to the floor, and its coding agent had read
`sim.py` for the model's exact probabilities. The simulator was fixed (placed blocks can be
cemented to the floor; pedestal heights carry a site-specific distortion), the problem now
forbids reading `sim.py`, and that method scores −0.80 on the fixed simulator. This run is on the
fixed simulator. Its selected solver uses hand-set likelihoods from NOTES.md, not `sim.py`'s.

## Stage by stage

**3.1 Seeds.** The seeds stage found 9 limitations of the baseline: it dates the wrong event; it
can refute but never uphold; it judges shape with one unblinded expert; it depends on the
claimant's footage; it never buys the tests that settled real cases; it has no "undetermined";
it spends the same on every site; it has no guard against "attached" blocks, stray artefacts or
boulder fields; and it takes outputs at face value (no equation-bias or detection-power check).
It produced 8 seed ideas, with novelty scores from 3.0 to 5.0.

**3.2–3.3 Evaluate and evolve.** The loop stopped once it had 4 good ideas. Scores are on the
full benchmark:

| Idea | Origin | verdict_score | wrong | cost / site |
|---|---|---|---|---|
| Leave-one-family-out verdicts: commit only when the verdict survives deleting any one family of evidence | seed | **0.330** | 0.03 | $31,066 |
| Verdict-quotient lookahead planning on the event-chronology solver | evolved | 0.320 | 0.05 | $19,558 |
| Leave-one-family-out commit rule with paired lookahead and a chronology veto | evolved | 0.288 | 0.03 | $28,988 |
| Event-chronology constraint solver | seed | −0.310 | 0.11 | $41,948 |

**The selected method.** Every test result becomes a hand-set log-likelihood vector over
(ancient, recent, natural), with calibrations applied first:
- transport thresholds count only after the local validation, divided by its measured bias;
- pedestal heights count only after the wear-rate calibration;
- archive non-detections are weighted by each image's measured detection power;
- "attached" blocks count toward natural only once the sub-bottom shows continuous rock;
- stray artefacts count for nothing.

Each result also belongs to a family: surface look, deposit context, chronometric, mechanical or
material. The method commits only when the leading verdict keeps a margin of 0.8 nats after any
one family is deleted. Otherwise it buys the test with the best expected power per dollar, and
when nothing is worth buying it answers undetermined.

**3.4 Ablate.** Re-running the method reproduced 0.330 exactly. The critic's verdict was
*not attributable*: the gain comes from generic parts (calibrated scoring, heavy buying and a
strict commitment rule), not from the physical-family idea.

| Ablation | verdict_score |
|---|---|
| No leave-one-family-out stop (plain margin) | −0.209 |
| Families assigned round-robin, not by physical channel | 0.302 |
| No "buy from a different family" rule | 0.416 |
| Naive scorer (no calibration gates) | 0.341 |
| Spending capped at $5k per site | 0.015 |

A refinement (commit only if the leader survives every named trap whose signature is in the
evidence) scored 0.278 and was not kept.

## The gate we added: uphold only on positive evidence of age

Of the method's 14 `ancient_built` verdicts, 2 were Roman sites. Tracing them showed how: many
ancient calls were reached by elimination (no historic record, present in the earliest images,
looks built). In the simulator records exist at known rates, so a missing record carries weight;
in the field it is weak evidence. [`../../analysis/gated_solver.py`](../../analysis/gated_solver.py)
keeps every other verdict but lets `ancient_built` stand only on a dating line that measures the
event claimed: prehistoric artefacts in context, a foundation bracket older than 4,500 years, or a
calibrated pedestal clock over 4,500 years. Surviving the wave forcing does not count: Roman blocks
that withstood 1755 pass that too. Without such a line, it buys one, and otherwise answers
undetermined. It upheld the same 12 ancient sites, now each with a dating line, and none of the
Roman ones.

## Stress test (ours, after the run)

Every solver was written against the numbers in NOTES.md. [`../../analysis/stress.py`](../../analysis/stress.py)
reruns them on copies of `sim.py` with those numbers changed (the benchmark itself is unchanged);
results are in [`../../analysis/stress-results.json`](../../analysis/stress-results.json).

| Variant | baseline | selected | gated | wrong (selected) | wrong (gated) | undetermined (gated) | cost / site (gated) |
|---|---|---|---|---|---|---|---|
| As built | −1.672 | 0.330 | 0.425 | 0.03 | 0.00 | 0.23 | $34,097 |
| Age windows wider (Roman, corral, storm) | −1.672 | 0.329 | 0.423 | 0.03 | 0.00 | 0.23 | $34,238 |
| Sand cover 15% (not 8%) | −1.672 | 0.355 | 0.448 | 0.03 | 0.00 | 0.22 | $33,323 |
| Lab finds concretions 75% (not 90%) | −1.672 | 0.314 | 0.409 | 0.03 | 0.00 | 0.25 | $34,097 |
| Fewer finds (0.30, not 0.45), more strays (0.40, not 0.25) | −1.672 | 0.330 | 0.425 | 0.03 | 0.00 | 0.23 | $34,097 |
| More cementing of ancient blocks (up to 0.6) | −1.672 | 0.370 | 0.461 | 0.03 | 0.00 | 0.20 | $33,612 |
| Pedestal distortion sd 0.6 (not 0.35) | −1.672 | 0.330 | 0.427 | 0.03 | 0.00 | 0.23 | $33,886 |
| All of the above | −1.672 | 0.351 | 0.451 | 0.03 | 0.00 | 0.22 | $33,073 |

**What this shows, and what it does not.** Neither method's score moves by more than 0.04 under
any variant. One site out of 64 is worth about 0.016, and a variant also shifts the random stream
for every site, so differences this small are noise, including the two that went up. The gated
solver made no wrong verdict in any variant. When the evidence is weaker, it answers undetermined
more often (up to 25%) rather than guessing. The baseline never changes because it buys none of
the perturbed tests.

The limit: these variants change the numbers inside the simulator's model, not the model
itself. A failure mode the simulator does not contain, such as a dating line that is biased in
the field, is not tested here. "Fewer finds" left both scores exactly unchanged: the methods
rarely reached an artefact search on a site where the change mattered.

## Files

- `artifacts/`: limitations, seed ideas, traces (every measurement and verdict), evolution,
  selection and ablation records.
- `work/<idea>/solver.py`: the code for each idea and ablation, with its `results.json`. The
  selected method is `work/idea-leave-one-family-out-verdicts-commit-onl/solver.py`.
- `events.jsonl`: every model call, with its cost.
