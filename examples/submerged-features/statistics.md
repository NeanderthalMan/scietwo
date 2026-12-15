# What statistics can do for the Submerged Feature Assessment Protocol (Salmedina Shoal)

**Short answer: yes, a statistical analysis helps, but only on the design.** No data has been
collected at Salmedina, so there is no result to analyse. What can be analysed now are the
protocol's own rules, which are set before any data is seen. How often would each rule
give the wrong answer if the walls were really old, or really natural? How much evidence
does each rule need before it says anything? The analysis below works this out in two
ways:

1. **By simulation.** The protocol is run on thousands of simulated sites whose true
   nature we know. This is the same method the rules were built with
   ([../submerged-features-sim/](../submerged-features-sim/)).
2. **By plain sample-size arithmetic** for the places where the protocol states a
   threshold but not how much evidence is needed to trust it.

Everything here is about the toy simulator and textbook formulas. None of it says anything about
what the Salmedina blocks are. The numbers come from two scripts, and rerunning them reproduces
the numbers:

- [analysis/design_stats.py](analysis/design_stats.py) → [analysis/design-stats.json](analysis/design-stats.json)
- [../submerged-features-sim/analysis/error_bounds.py](../submerged-features-sim/analysis/error_bounds.py)
  → [../submerged-features-sim/analysis/error-bounds.json](../submerged-features-sim/analysis/error-bounds.json)

Nothing in [protocol.md](protocol.md) has been changed. The proposed amendments are at the end, for
both sides to accept or reject before signature.

## What we found, in plain words

- **The protocol is good, but not error-free.** protocol.md says the verdict rule made "no wrong
  verdict on 64 sites". Those 64 sites are the ones the rule was tuned on. On 1,600 fresh
  simulated sites it was wrong on **2.0%** (95% interval 1.4–2.8%). It wrongly refuted
  **2.0%** of truly ancient sites (8 of 400) and called **0.7%** of non-ancient sites ancient
  (8 of 1,200). Most of those false "ancient" calls were natural concretions, the
  Zakynthos type: 5 of 200. The rule was still right on 76% of sites and answered
  undetermined on 22%, so it remains far better than the usual way of arguing (−1.67).
  The sentence in protocol.md overstates it and should be corrected.
- **A verdict of "ancient" is only as good as the starting odds.** In the simulator, a quarter of
  sites are truly ancient. Real claims of architecture deeper than about 15 m are far rarer.
  If 1 claim in 100 is real, an "ancient" verdict from this protocol would be right only
  about **half** the time (54%). At 1 in 1,000, about **one time in ten**. This is the
  decision already put to Adam as stw-cb9.15. Statistics cannot settle that choice, but
  this is what it costs.
- **The archive rule (Step 1a) can still refute a real wall by bad luck: about 3–4% of the time.**
  The risk grows to 6–12% if sand cover persists across neighbouring images, as real
  sand does, rather than coming and going at random. The fix is cheap: estimate how
  persistent the sand cover is from the control features, and raise the bar from 20-to-1
  to 100-to-1.
- **"Detection probability ≥ 0.9" needs about 29 control features per image to mean anything.**
  With 10 controls, all of them seen, the honest statement is only "at least 0.74".
- **The wave-survival rule (Step 1b) treats the blocks as independent witnesses. They are not.**
  Every block in a wall is judged with the same disputed equations, so one bias in those
  equations moves every block's verdict together. In one illustration, that raised the
  chance of a "more than half the blocks would move" result from 2% to 25%. The
  uncertainty has to be simulated with one equation error per site, not one per block.
- **More walls mean more chances to refute one by accident.** With 5 walls and two ways to refute
  each, a 1% error per test becomes a 10% chance that some wall is wrongly refuted.
  Verdicts should stay per wall, and any summary sentence needs a stricter bar.
- **Agreement and parade numbers need minimum sizes.** About 25 jointly scored detections
  give a usable kappa, and about 13 jointly measured blocks a usable intraclass
  correlation. Each parade rater needs about 24 built and 24 natural foils before their
  hit rate is worth weighting.

## Rule by rule

### 1. The verdict rule's error rates (all steps)

`error_bounds.py` reruns the gated solver unchanged on 100 cycles of 16 fresh scenarios (seeds
900000–901599, never seen while the rule or the gate was designed).

| | Rate | 95% interval (Clopper–Pearson) |
|---|---|---|
| Wrong verdict, any site | 2.0% (32/1600) | 1.4–2.8% |
| Ancient site refuted (called recent) | 2.0% (8/400) | 0.9–3.9% |
| Non-ancient site upheld as ancient | 0.67% (8/1200) | 0.29–1.31% |
| Ancient site upheld | 76.8% (307/400) | 72.3–80.8% |
| Undetermined | 21.7% | 19.7–23.8% |
| Mean cost per site | US$33.7k | |

By hidden origin, false "ancient" verdicts came from concretions (5/200) and bedrock (2/300), with
one from a Roman work (1/200). The other wrong verdicts confused "recent" with "natural", which
does not bear on P2. With zero errors in 64 tuning sites the most one could have claimed was an
error rate below about 3/64 ≈ 5%, and below 3/16 ≈ 19% for wrongly refuting an ancient site.
The fresh run is the real estimate.

**Proposal:** replace "no wrong verdict on 64 sites" with the fresh-sample rates and intervals
above. Also add a pre-registered rule: the error rates both sides sign are those measured on
sites the rule was not tuned on.

### 2. Starting odds (the verdict rule; stw-cb9.15)

The chance that an "ancient" verdict is right, P(ancient | verdict), using the fresh-sample
sensitivity of 0.77 and false-uphold rate of 0.0067 (and, in the last column, the false-uphold
rate's upper bound of 0.013):

| Share of such claims that are real | P(ancient \| verdict) | At the upper bound |
|---|---|---|
| 25% (the simulator) | 0.97 | 0.95 |
| 5% | 0.86 | 0.76 |
| 1% | 0.54 | 0.37 |
| 0.1% | 0.10 | 0.06 |

So if the parties expect real deep architecture to be rare, the protocol's false-uphold rate has
to fall well below 1% before an "ancient" verdict means much. The concretion sites are where to
look first, since they account for 5 of the 8 false upholds. That is a matter for the simulator
work, not for this note.

### 3. Step 1a: detection power from controls

The protocol fits a detection probability from control features but does not say how many
controls are needed. Treating "≥ 0.9" as a one-sided 95% lower bound (Clopper–Pearson):

| Controls missed in the image | Controls needed for the lower bound to reach 0.9 |
|---|---|
| 0 | 29 |
| 1 | 46 |
| 2 | 61 |
| 3 | 76 |

With 10 controls all seen, the lower bound is 0.74; with 9 of 10, it is 0.61. Few single frames
over the Gulf of Cádiz will hold 29 suitable controls. Two remedies, both fine:

- **Pool controls across images of the same flight or season**, through the logistic model the
  protocol already specifies (detection against width, depth and tide). Then require the
  model's **lower 95% bound** at the wall's width and depth to be ≥ 0.9, not its point
  estimate.
- Or keep the point estimate but **say** that it is one, and accept that "favours P2" then
  rests on a weaker power claim.

**Proposal:** the first, written into the Step 1a decision table as "detection probability ≥ 0.9
(lower 95% bound from the control model)".

### 4. Step 1a: the 20-to-1 likelihood rule

A wall that predates every image was simulated, with 12 images in the years the simulator uses,
detection power drawn per image, and sand cover either independent from image to image (as the
protocol's likelihood assumes) or persistent (a two-state chain with the same overall rate, and
runs that last 2 or 3 images on average). Each cell below is the chance that the protocol's rule
refutes a wall that is really old (200,000 simulated walls each):

| Sand cover rate s | Independent | Runs of ~2 images | Runs of ~3 images |
|---|---|---|---|
| Intertidal, s = 0.08 | 2.7% | 5.1% | 6.3% |
| Intertidal, s = 0.15 | 2.4% | 6.0% | 8.6% |
| Intertidal, s = 0.25 | 3.4% | 7.7% | 12.1% |
| 8 m, s = 0.15 | 4.0% | 5.2% | 6.5% |

If the analyst uses s = 0.08 when the truth is 0.15 with runs of ~2, the intertidal rate rises
to 8.8%. With the right s and a 100-to-1 bar it falls to 2.9% (intertidal) and 1.1% (8 m).

The risk is concentrated in the oldest images. An old wall missing from the 1946 and 1957 flights
is refuted, because "built after 1957" then explains everything. Those flights are also the ones
whose tides are predicted rather than measured.

**Proposals:**
- Estimate s **and its persistence** from the controls, using how often a control that drops out
  of one image is also missing from the next. Then score the absences under that Markov model,
  not as independent images.
- Raise the refutation bar to **100 to 1** (about 4.6 nats). That costs little power against a
  genuinely young wall, which is absent from *every* image before it was built.
- Add the tide-prediction error of the pre-1992 flights to their detection probability. A
  predicted low tide that was really 0.5 m higher lowers p.

### 5. Step 1b: block fractions and the shared equation error

The decision table counts the share of blocks that would move ("> 50%", "> 80%"), each with
"P > 0.95". It also takes every coefficient at its most favourable value. These are two
different things, and the second makes the first ill-defined: once the coefficients are fixed at
worst case, what is still uncertain?

The table treats blocks as independent, and that is wrong. The dominant uncertainty (Cox et al.
2020) is a **bias** in the equations, and it is shared by every block at the site. In an
illustration, 12 blocks sit 30% above the 1755 forcing, with a log-scale equation error of sd 0.4:

| How the equation error is drawn | P(> 50% of blocks move) | sd of the moved fraction |
|---|---|---|
| Independently per block | 2.2% | 0.13 |
| Once per site (shared) | 24.6% | 0.37 |

**Proposal:** define 1b's uncertainty as a Monte Carlo with three layers:

1. **Systematic.** The coefficients are fixed at the most favourable values and are not
   sampled; this is the claimant's protection, as now. The equation bias is drawn **once
   per iteration**, from the range measured in the 1b validation on local blocks of known
   history.
2. **Per block.** Measurement noise in the axes, density and contact type.
3. **Per forcing.** The spread of the published 1755 models and of the wave climate.

The rule then reads: "refutes" if, in at least 95% of iterations, more than 50% of blocks
move with the factor-2 margin. With a validated bias range, the factor-2 margin may then be
dropped, or kept as an extra safeguard; both sides should say which.

### 6. Several walls, several routes

Each wall can be refuted by 1a or 1b, and the reports describe a concentric arrangement of
several walls. With a per-test false-refutation rate α, the chance that at least one wall is
wrongly refuted is 1 − (1 − α)^(2k):

| α per wall per route | 1 wall | 3 walls | 5 walls |
|---|---|---|---|
| 0.5% | 1.0% | 3.0% | 4.9% |
| 1% | 2.0% | 5.9% | 9.6% |
| 2% | 4.0% | 11.4% | 18.3% |

**Proposal:** keep every verdict per wall, as now, and add: "a summary such as 'the walls are
younger than X' requires a majority of registered walls to be refuted. A single wall refuted is
reported as that wall only." No correction is needed for per-wall verdicts.

### 7. Analyst agreement (Step 0.4)

The protocol asks for Cohen's kappa and an intraclass correlation (ICC) but sets no bar. Here
is what bars at the conventional "substantial" (kappa 0.6) and "good" (ICC 0.75; Koo & Li
2016) levels need, as one-sided 95% lower bounds:

- **Kappa ≥ 0.6 as a lower bound** needs about **25** jointly scored detections if the analysts
  agree 90% of the time on a balanced task, and about 140 if they agree 85%.
- **ICC ≥ 0.75 as a lower bound** needs about **13** blocks measured by both analysts if the
  observed ICC is 0.9.

**Proposal:** both bars as lower bounds. If a bar is missed, a third analyst re-scores. If it
is still missed, that measurement line is undetermined, and never counted against the claim.

### 8. Step 2 identification parade

Each rater's call is weighted by their hit rate on dated foils. With d′ = 1 (a rater who is
right about 69% of the time), the standard error of one rater's d′ is:

| Foils per side | SE of one rater's d′ | SE of the six-rater mean |
|---|---|---|
| 6 | 0.76 | 0.31 |
| 12 | 0.54 | 0.22 |
| 24 | 0.38 | 0.15 |
| 48 | 0.27 | 0.11 |

With fewer than about 24 foils per side, individual weights are mostly noise.

**Proposals:**
- At least **24 built and 24 natural** foils, in random order with the claimed blocks.
- Test chance level by permuting the foils' labels.
- Weight raters by a **shrunk** d′, pulled toward the panel mean, rather than their raw rate.

### Not covered

- **P4 (Atlantis) is untestable, and no statistic is proposed for it.**
- **The sealed-forecast contest** from the research-directions PDF is not in this draft of
  Steps 2–3, and not in the simulator. If it returns, score the forecasts with the
  logarithmic score. That is a proper scoring rule, and it rewards honest probabilities.
  Fix the forecast categories before any quadrat is excavated.
- **"Undetermined" stays neutral throughout.** Every proposal above either keeps a rule's
  "undetermined" outcome or adds a route to it. None turns it into evidence against the
  claim.

## Proposed amendments to protocol.md, for signature

| # | Where | Change |
|---|---|---|
| A1 | Verdict rule, intro paragraph | Replace "no wrong verdict on 64 sites" with the fresh-sample rates: 2.0% wrong (1.4–2.8%), 2.0% of ancient sites refuted, 0.7% of non-ancient upheld |
| A2 | Verdict rule | Error rates are those measured on simulated sites the rule was not tuned on |
| A3 | Step 1a, detection power | "≥ 0.9" means the lower 95% bound of the control model, with controls pooled by flight or season |
| A4 | Step 1a, refutation | Sand cover modelled as persistent (rate and run length from the controls); bar raised from 20 to 100 to 1; tide-prediction error included for pre-1992 flights |
| A5 | Step 1b | Three-layer Monte Carlo with one shared equation bias per iteration; "P > 0.95" defined over those iterations |
| A6 | Steps 1a/1b, summaries | Per-wall verdicts; a site-wide statement needs a majority of walls |
| A7 | Step 0.4 | Kappa ≥ 0.6 and ICC ≥ 0.75 as one-sided 95% lower bounds; minimum 25 detections and 13 blocks scored jointly |
| A8 | Step 2, parade | At least 24 + 24 foils, a permutation test for chance level, and shrunk rater weights |
| A9 | Verdict rule, starting odds | Report P(ancient \| verdict) at the prior both sides choose (stw-cb9.15), using the fresh-sample rates |

## Reference added

- Koo, T.K. & Li, M.Y. (2016). A guideline of selecting and reporting intraclass correlation
  coefficients for reliability research. *Journal of Chiropractic Medicine* 15(2):155–163.
  doi:10.1016/j.jcm.2016.02.012
