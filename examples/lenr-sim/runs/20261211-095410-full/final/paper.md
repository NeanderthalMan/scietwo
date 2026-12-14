# Self-Referenced Power Dithering with Held-Out Confirmation: A Decisive Excess-Heat Test in a Simulated Celani-Wire Calorimetry Lab

**Abstract.** We build an experimenter for a simulated MFMP-style Celani-wire lab. It has to tell a small, intermittent excess-heat effect from a set of calorimetric artefacts. The effect appears only on a treated wire, in H2, above an unknown input-power threshold. The artefacts are gas conduction, mismatched cells, triac misreading that drifts with hydrogen loading, ambient leakage, thermocouple drift, chemistry transients and settling.

The benchmark has 48 scenarios: 24 contain an effect and 24 are nulls. The MFMP-style baseline calibrates in argon, runs 30 days in H2 at 48 W and claims at 3σ on the best 5-day window. It scores decisive_score -2.21, with power 0.50 and false-positive rate 0.54.

Our design uses each cell as its own reference. Within each 24 h block, the cell is driven at a high and a low power in random order. The contrast is z = P_H(y_H/y_L - 1). A max-over-rungs permutation screen runs across a {40, 48, 54, 59} W ladder. Any flagged rung must then pass a fresh, independently randomized held-out confirmation. Drives are DC and power is read by a true-RMS meter.

The configuration as originally specified also includes a control-cell placebo veto. It scores 0.833 on the benchmark (power 0.833, no claims on the 24 nulls). Averaged over 10 design-randomization seeds it scores 0.85 (range 0.792-0.917). On 1,000 fresh null scenarios its false-positive rate is 0.006 (95% CI 0.0022-0.013). The nominal α₁α₂ is about 0.0025, so the measured rate is higher, because the stage-1 screen flags 9.1% of nulls rather than 5%. Power on 1,000 fresh effect scenarios is 0.823.

The ablations and an equipment-matched baseline attribute the gain to the design. Giving the baseline the same DC drive and meter leaves it at -2.25. Removing dithering drops the method to -0.875, and removing the confirmation drops it to 0.042. The clean drive is necessary for our design (with a triac and one meter it scores -1.04), but it does not help the baseline.

The placebo veto hurts. Dropping it improves the score in 10 of 10 seeds (mean 0.933) and raises power on fresh scenarios to 0.894, with a false-positive rate of 0.007. A single-seed ablation had suggested that a plain mean statistic beats the switching likelihood ratio, but this did not hold across seeds. We recommend the design without the veto.

# Introduction

Claims of excess heat from hydrogen-loaded wires depend on calorimetry, and calorimetry is exposed to many systematic artefacts. The Martin Fleischmann Memorial Project (MFMP) studied Celani-type treated constantan wires in isoperibolic cells. Critics raised these possible confounds against those measurements:

- hydrogen conducts heat much better than argon, so a calibration made in argon is biased in H2;
- the "inactive control" cell is not identical to the active cell;
- triac-chopped drive is misread by a single meter, and the error drifts as the wire loads with hydrogen;
- room temperature leaks into the readings;
- thermocouples drift in H2;
- hydrogen uptake and oxide reduction release chemical heat;
- every change of conditions is followed by thermal settling.

We study the problem in a simulated lab (sim.py). Each scenario either contains a real effect or contains none. A real effect is small and intermittent. It switches on only on the treated wire, in H2, above an unknown input-power threshold. The experimenter (solver.py) buys equipment within a budget, runs epochs one at a time, sees only instrument readings, and at the end either claims an effect or does not. A good experimenter claims the real effects and never claims a null.

The baseline reproduces MFMP practice and claims in 54% of the benchmark's null scenarios. We want a design whose decision stays valid under these artefacts without modelling each one, and that still has power against an effect whose threshold is unknown.

Our contributions:

1. **A self-referenced, randomized power-dithering contrast.** Each cell is compared with itself at a high and a low power within a block, in random order. Multiplicative artefacts, such as cell mismatch and calibration-gas bias, cancel. Power-independent additive heat, such as chemistry, shows up as a deficit.
2. **A screen-then-confirm decision rule.** A loose, look-elsewhere-corrected screen across a power ladder is followed by an independent confirmation block with fresh random labels.
3. **An evaluation that narrows the claim.** This includes ablations, a 10-seed design-randomization study, a calibration on 1,000 fresh null and 1,000 fresh effect scenarios, and an equipment-matched baseline. Together they show the following. The dithered contrast and the held-out confirmation carry the gain. The clean drive is a precondition for them. The placebo veto we originally proposed reduces power. The false-positive rate is small but above its nominal level.

# Limitations of the state of the art

The baseline runs two isoperibolic cells on triac drives with one meter each. The treated wire is in cell A and an untreated wire in cell B. Both cells are calibrated for 2 days in argon at 48 W and then run for 30 days in H2 at 48 W. The analysis takes the best 5-day window of A's (out − in) minus B's (out − in) and claims at 3σ. On the full benchmark it scores decisive_score -2.21, with power 0.50 and false-positive rate 0.54, at about $5,700 and 32 days per scenario. Its failure modes are:

- **Post-hoc window selection.** The test picks the best of about 26 overlapping windows but uses a naive 3σ threshold. It also treats autocorrelated epochs as independent.
- **Argon calibration applied in H2.** The heat-loss coefficient differs between the gases, and the difference is specific to each cell.
- **Fixed, unswapped control.** A constant asymmetry between the cells cannot be told apart from treatment.
- **Triac drive with a single meter.** The misreading drifts with hydrogen loading.
- **A single power of 48 W.** Effects with a threshold above 48 W are never switched on.
- **No on/off manipulation.** Nothing shows that the excess follows the factors that should cause it.
- **Chemistry and settling transients.** Best-window selection is drawn to them.
- **No correction for thermocouple drift or ambient temperature.**
- **Winner's-curse magnitude estimates.** These also absorb calibration bias.
- **Fixed horizon.** There is no sequential stopping.

The equipment-matched experiment below shows that the baseline's failures are not mainly an equipment problem. Giving the baseline the same DC drive and true-RMS meter as our method leaves its score at -2.25.

# Related work

**In-situ calibration in the working gas.** Fleischmann and Pons fired calibration heater pulses during the active run. They re-identified the heat-transfer coefficient and the cell time constant in the working gas, so excess enthalpy was judged against a transfer function identified under the actual operating conditions. McKubre and co-workers at SRI, and Miles, also used in-situ calibration steps, redundant temperature and power channels, and required the excess to track input power on and off. Berlinguette et al. (2019) revisited cold fusion with in-gas calibration and controls. Critiques of the MFMP and Celani experiments have recommended calibrating in H2, swapping cells, and using a DC drive with true-RMS measurement.

**How our design differs.** Self-referenced dithering differs from calibration pulses in what it estimates and what it assumes.

- A calibration pulse estimates the heat-transfer coefficient explicitly. It then attributes any remaining additive power to the source. This removes calibration-gas bias, but it depends on the cell model being right, and a power-independent chemical heat source still looks like excess.
- Our ratio contrast never estimates the coefficient. Any factor that scales the per-watt response of a cell cancels in y_H/y_L. A power-independent additive heat inflates y_L more than y_H and so appears as a deficit.
- The price is that a cell whose per-watt response rises with power, without any effect, would look like excess. We test this on simulated nulls below.
- Neither approach protects against a power-meter error that drifts with loading. Our triac ablation shows the ratio does not cancel it, so we adopt the DC drive with a true-RMS meter, following the MFMP critiques.
- We replace cell swapping with within-cell self-reference.

**Statistical lineage.** Dithering is a randomized form of modulated (AC) calorimetry (Sullivan & Seidel 1968). The test is a Fisher-style randomization test that permutes the treatment schedule. To correct for the search across rungs we take the maximum statistic over rungs, in the spirit of Westfall–Young max-statistic testing and of the look-elsewhere literature (Gross & Vitells 2010). The two-state switching likelihood ratio draws on hidden-Markov detection of two-level signals in noise, as in ion-channel analysis (Chung et al. 1990). The placebo veto borrows from placebo-based inference (Bertrand, Duflo & Mullainathan 2004). We are not aware of this combination being used in calorimetry, but we have not searched the literature systematically.

# Method

We first describe the core design, which is what the evaluation supports. We then describe the placebo veto, which is part of the configuration scored in the main results table but which we recommend removing.

## Equipment

Both cells are isoperibolic and each has a DC (linear) drive. Power is read from the independent true-RMS second meter whenever it reports a value. The setup returns `{"calorimeter": "isoperibolic", "drive": "dc", "second_meter": True, "ref_heater": False}`.

Cell A holds the treated wire and cell B the untreated wire. Both stay in H2 throughout and follow the same power schedule. No wire is moved. All powers are clipped to ≤ 59.5 W.

## Per-epoch reduction

Each epoch lasts 12 h and is sampled every 10 minutes. The first 5.5 h of every epoch are discarded as settling. For each cell c, an ambient coefficient a_c is fitted from the within-epoch covariance of the signal with room temperature (room − 21 °C), pooled over epochs. The normalized response of an epoch is

y = mean(signal − a_c·(room − 21)) / mean(measured power),

computed on the retained samples only.

## Loading gate

Both cells start at P_L = 24 W in 12 h epochs. The gate lasts at least 4 epochs and at most 8. It ends early once both cells satisfy |y_n / y_{n−2} − 1| ≤ 0.002.

## Randomized high/low dithering and the block contrast

The screen climbs a ladder of high powers P_H ∈ {40, 48, 54, 59} W, with 8 blocks per rung. A block is one epoch at P_H and one at P_L, in an order chosen by a coin flip. For each block the self-referenced excess is

z = P_H · (y_H / y_L − 1),

and its label-swapped counterpart is z' = P_H · (y_L / y_H − 1). The ratio removes the following:

- Multiplicative cell and calibration-gas factors cancel.
- Power-independent additive heat appears as a deficit.
- Slow drift is mostly cancelled within the 24 h block. Randomizing the order turns what remains into noise rather than bias.

## Noise scale

The noise scale must not depend on the labels, so we build it from label-symmetric quantities:

1. Take first differences of consecutive block means m = (y_H + y_L)/2 within each rung.
2. Rescale each difference by √((1/P_H² + 1/P_L²)/2).
3. Set σ_s to the median absolute difference divided by 0.6745, floored at 0.05. If fewer than 3 differences are available, use 0.5.

Each z is then standardized by σ_z = (P_H / y_L) · σ_s · √(1/P_H² + 1/P_L²). The standardized values are t, and their swapped counterparts t'.

## Test statistic and permutation null

The statistic is a two-state switching log-likelihood ratio. Each block is either off, with t ~ N(0, 1), or on, with t ~ N(g, 1) where g > 0. The on-fraction is π.

LLR = max over g ∈ {0.5, 1, 1.5, 2, 3, 4, 6} and π ∈ {0.25, 0.5, 0.75, 1} of Σ log(1 − π + π·exp(g·t − g²/2)), floored at 0.

The null distribution comes from permuting labels within blocks: each block independently keeps t or takes t'. The screening p-value uses the maximum LLR over all rungs run so far. We use 2,000 permutations in the screen and 4,000 in confirmation, and compute p = (1 + #{null ≥ observed}) / (1 + N_perm).

In the seed study we also evaluated a one-sided mean statistic, Σt/√n, in place of the LLR.

## Stage 1: screen

After each rung, p₁ is computed over the rungs that have not been vetoed. If p₁ < α₁ = 0.05 and the mean z at the arg-max rung is positive, that rung is flagged. If no rung flags after the whole ladder, the experimenter declares no effect.

This gives up to four sequential looks with no alpha-spending. Our null calibration suggests this inflates the stage-1 null flag rate (see below).

**Conditional-power stop.** On every rung except the top one, the experimenter checks conditional power after at least 5 blocks. It uses a one-sided z-test on the sum of standardized excesses, with critical value 1.645·√(planned blocks). If conditional power is below 0.05, the rung is abandoned.

**Budget.** A rung is shrunk, to no fewer than 4 blocks, if the rung plus a minimum confirmation of 5 blocks cannot be funded.

## Stage 2: held-out confirmation

At the flagged power P* the experimenter runs 8 fresh blocks (16 epochs) with new random labels. If budget and days allow, it adds 8 more blocks at min(P* + 5, 59) W. The confirmation can be shrunk to a floor of 5 blocks; if even that cannot be funded, there is no claim.

The same statistic is computed on the confirmation blocks alone, with its own permutation null and no search across rungs. We claim only if all of the following hold:

- p₂ < α₂ = 0.05;
- the mean confirmation z is positive;
- the fitted on-jump is positive and within a factor of 3 of the stage-1 fitted jump.

The nominal null claim rate is about α₁·α₂ ≈ 0.0025. This bound is approximate for two reasons: σ_s is pooled over both stages, and stage 1 involves repeated looks. The measured rate is reported below.

## Magnitude

The reported excess is the mean z over the confirmation blocks. It is averaged with the stage-1 mean, using inverse-variance weights, only if the two agree within √(se₁² + se₂²).

## Placebo veto (in the scored configuration; not recommended)

Before confirming a flagged rung, the scored configuration runs the same statistic on two placebos:

- (a) the control cell B's own ratio contrasts on the same blocks;
- (b) cell A's low-power epochs only, paired into pseudo-blocks.

If either placebo gives p < 0.10, the rung is vetoed and the screen continues on the rungs not yet run. The evaluation shows that this step reduces power substantially and barely affects false positives, so we recommend dropping it.

## Budget and safety

Before every epoch the experimenter checks the day and money limits, with margins. Only the Python standard library is used. Design labels and permutation draws come from private random generators that are unrelated to the benchmark's scenarios.

# Experimental setup

**Benchmark.** We evaluate with the unmodified harness (bench.py). The full benchmark has 48 scenarios: 24 contain an effect and 24 are nulls. Power is the fraction of the 24 effect scenarios that are claimed, and the false-positive rate (FPR) is the fraction of the 24 nulls that are claimed. Both rates therefore move in steps of 1/24.

**Metrics.** In every result reported here, decisive_score equals power − 5·FPR, so one false positive costs as much as five missed effects. magnitude_error, mean_cost_usd and failures are computed by the harness. We report magnitude_error as the harness computes it and use it only for relative comparisons; we do not restate its exact definition here.

**Comparisons.** We compare against the reproduced baseline and three designs developed in the same loop:

- the single-stage telegraph-fingerprint solver from which our method evolved (no confirmation, no veto, no DC-drive upgrade);
- gas-chopped lock-in calorimetry;
- an isothermal power-compensation servo.

The pipeline is deterministic for fixed solver seeds.

**Additional experiments run in response to review.**

1. **Design-seed study.** Four variants are each run under 10 private design and permutation seeds on the full benchmark:
   - *selected*: the switching LLR with the veto;
   - *no_veto*: the switching LLR without the veto;
   - *mean_stat*: the mean statistic with the veto;
   - *simplified*: the mean statistic without the veto.
2. **Fresh-scenario calibration.** 1,000 null scenarios (seeds from 7,000,000) and 1,000 effect scenarios (seeds from 8,000,000) are drawn from sim.py's scenario generator. These seeds are disjoint from the benchmark. The solver sees only instrument data; hidden parameters are read afterwards, only for the power breakdowns. Three configurations were run:
   - *selected*;
   - *no_veto*;
   - *screen_only*: the single-stage telegraph test at α = 0.01, with no veto and no confirmation.
   
   The simplified (mean statistic, no veto) configuration was not included in this run.
3. **Equipment-matched baseline.** The MFMP protocol is run unchanged except for DC drives with true-RMS second meters.

# Results

**Table: full-benchmark results, measured by the pipeline** (decisive_score: higher is better, power: higher is better, false_positive_rate: lower is better, magnitude_error: lower is better, mean_cost_usd: lower is better, failures: lower is better).

| Method | decisive_score | power | false_positive_rate | magnitude_error | mean_cost_usd | failures |
|---|---|---|---|---|---|---|
| Baseline (reproduced) | -2.2083 | 0.5000 | 0.5417 | 4.5771 | 5660.0000 | 0 |
| Screen-then-confirm telegraph fingerprint on a clean DC drive, with a control-cell placebo veto (selected) | 0.8333 | 0.8333 | 0.0000 | 0.1019 | 7959.1667 | 0 |
| Telegraph-noise fingerprinting: detect the intermittent effect by its on/off switching statistics, not by a mean shift, under randomized high/low power dithering | 0.6667 | 0.8750 | 0.0417 | 0.1655 | 4909.6875 | 0 |
| Gas-chopped lock-in calorimetry: randomized H2/Ar modulation across a power ladder, with a low-power internal blank and a claim only after a held-out confirmation | 0.6250 | 0.6250 | 0.0000 | 0.0997 | 13275.0694 | 0 |
| Isothermal power-compensation servo calorimetry: detecting the threshold source as a step and a bistable limit-cycle in the electrical power needed to hold a temperature setpoint | 0.4583 | 0.4583 | 0.0000 | 0.3752 | 7832.3090 | 0 |


On the benchmark the scored configuration reaches decisive_score 0.833, against -2.208 for the baseline. Power rises from 0.50 to 0.83 and FPR falls from 0.54 to 0, meaning none of the 24 nulls were claimed. Magnitude error falls from 4.58 to 0.10. There are no failures, and the mean duration is about 30.8 days.

Compared with its parent, the single-stage telegraph solver, the confirmation removes the parent's one false positive on the benchmark (FPR 0.042 → 0). It loses one effect scenario (power 0.875 → 0.833). The gas-chopped lock-in design also reaches FPR 0, but with lower power (0.625) and at $13,275 per scenario.

## Equipment-matched baseline

| Variant (48 scenarios) | decisive_score | power | FPR | magnitude_error | mean cost |
|---|---|---|---|---|---|
| MFMP baseline (triac, one meter) | -2.21 | 0.50 | 0.54 | 4.58 | $5,660 |
| MFMP protocol, DC drive + true-RMS meter (reads true-RMS meter) | -2.25 | 0.46 | 0.54 | 2.98 | $8,160 |
| Same equipment, reads the DC drive's own meter | -2.42 | 0.50 | 0.58 | 2.77 | $8,160 |
| Our method (scored configuration) | 0.833 | 0.833 | 0 | 0.10 | $7,959 |

Giving the baseline clean equipment does not help it: decisive_score goes from -2.21 to -2.25. It still claims in 54% of the nulls. Clean metering roughly halves its magnitude error but does not fix its decision rule.

Against the equipment-matched baseline, the change in decisive_score from equipment is -0.042 and the change from design is +3.083. On matched equipment our method is $201 cheaper per scenario than the baseline, because it runs slightly fewer days.

The ablations show that equipment and design interact. The clean drive does nothing for the baseline, but our design needs it: with a triac and one meter it scores -1.04.

## Variation across design seeds

The headline 0.833 comes from one draw of the private design labels and permutations. Over 10 seeds on the 48-scenario benchmark:

| Variant | decisive_score mean (range) | power mean | FPR mean | mean cost |
|---|---|---|---|---|
| selected (LLR + veto) | 0.85 (0.792–0.917) | 0.85 | 0 (every seed) | $8,018 |
| no_veto (LLR) | 0.933 (0.875–1.0) | 0.933 | 0 (every seed) | $8,008 |
| mean_stat (mean + veto) | 0.854 (0.708–0.917) | 0.875 | 0.004 | $8,043 |
| simplified (mean, no veto) | 0.896 (0.75–0.958) | 0.917 | 0.004 | $8,003 |

**Dropping the veto.** In paired comparisons against selected, no_veto is better in 10 of 10 seeds, by a mean of +0.083 (range 0.042–0.167).

**Mean statistic with the veto.** mean_stat is better than selected in 5 seeds, worse in 2 and tied in 3, with a mean difference of +0.004. The switching LLR and the mean statistic are therefore indistinguishable when the veto is present.

**Mean statistic without the veto.** simplified averages 0.896, below no_veto's 0.933. Across the per-seed results it matched or trailed no_veto in all but one seed (seed 5). Both mean-statistic variants also claimed one null each, both under seed 6, while neither LLR variant claimed any null under any seed.

**Correction to the single-seed ablation.** That ablation had suggested the mean statistic is at least as good as the LLR. This was a property of one draw. With the default seed, simplified scores 0.958, the same as no_veto, but across seeds the LLR is equal or modestly better.

**Sensitivity of individual decisions.** Design randomization changes whether a scenario is claimed in 14 of 48 scenarios for selected and in 6 for no_veto and simplified. Single-run differences of one to three scenarios should therefore not be over-read.

## Calibration on fresh scenarios

| Configuration | FPR (k/1000, 95% CI) | power (95% CI) | decisive_score | mean cost |
|---|---|---|---|---|
| selected | 6/1000 = 0.006 (0.0022–0.013) | 0.823 (0.798–0.846) | 0.793 | $7,997 |
| no_veto | 7/1000 = 0.007 (0.0028–0.014) | 0.894 (0.873–0.912) | 0.859 | $8,003.5 |
| screen_only (single stage, α = 0.01) | 28/1000 = 0.028 (0.019–0.040) | 0.773 | 0.633 | $7,348 |

**False positives are rare but above nominal.** The FPR of the scored configuration is 0.006. That is about a hundredth of the baseline's rate, but higher than the nominal α₁α₂ ≈ 0.0025, which lies just inside the 95% CI. The "FPR = 0" on the benchmark reflects the fact that it has only 24 nulls. The large-sample rate is of order 0.5%, not zero.

**Where the excess comes from.** It comes from stage 1. On nulls, 91 of 1,000 (0.091, CI 0.074–0.111) were flagged at the nominal α₁ = 0.05. The single-stage screen at α = 0.01 also exceeds its nominal level, with FPR 0.028. Stage 2 is closer to calibrated: of the 80 nulls that reached confirmation, 6 (0.075, CI 0.028–0.156) gave p₂ < 0.05. The p₂ distribution is far from uniform because most nulls put a large mass at p = 1 (median p₂ 1.0), which happens when the LLR is zero.

The most likely cause of the stage-1 inflation is the up-to-four sequential looks without alpha-spending. A second possible cause is slight overdispersion of the standardized block excess on nulls (sd 1.046). We have not separated the two.

**Exchangeability check.** On nulls, the block excess z is centred slightly below zero: the pooled mean is -0.0055 W (t = -7.1), and the scenario-mean average is -0.0045 W (t = -5.2). This agrees with the expected direction, in which non-linear loss and power-independent heat push z toward a deficit. In sim.py we found no tendency for the per-watt response to rise with power on nulls. The calibration problem is therefore in the tails and the sequential looks, not in the mean.

**Where power is lost.** We report results for the scored configuration first, with no_veto in parentheses.

- *By threshold:*
  - 0.883 (0.942) for thresholds in [32, 40) W;
  - 0.875 (0.932) in [40, 48) W;
  - 0.818 (0.874) in [48, 54) W;
  - 0.624 (0.764) in [54, 59) W.

  None of the 1,000 generated effect scenarios had a threshold in [59, 60) W, so the 59 W top rung did not cause any misses here. High thresholds are the weakest region.
- *By on-fraction (duty):*
  - 0.671 (0.728) for duty in [0.4, 0.55);
  - 0.847 (0.925) for [0.55, 0.7);
  - 0.899 (0.960) for [0.7, 0.85);
  - 0.874 (0.962) for [0.85, 1].

  Strongly intermittent effects are the other weak region.
- *By effect amplitude:* power is roughly flat, between 0.81 and 0.85 for the scored configuration.
- *Outcomes of the 1,000 effect scenarios under the scored configuration:*
  - 823 claimed;
  - 77 lost because the veto removed the only flagged rung;
  - 56 never flagged in stage 1;
  - 17 failed p₂;
  - 15 had an effect that never triggered;
  - 10 failed the sign or consistency check.

**Why the veto hurts.** It fired on 121 of 1,000 effect scenarios (12.1%) but on only 12 of 1,000 nulls (1.2%). On nulls, the control-cell placebo gave p < 0.10 in 9 cases and the low-power-only placebo in 3. We did not record which placebo fired on effect scenarios, so the mechanism is not isolated. One untested possibility is that the real effect, or a correlate of it such as a shared ambient or thermal path, leaks into one of the placebos. Whatever the cause, dropping the veto raises power from 0.823 to 0.894 and changes FPR only from 0.006 to 0.007, so the veto is not worth its cost.

**Generalization.** On fresh scenarios, decisive_score is 0.793 for the scored configuration and 0.859 for no_veto. These are somewhat below the benchmark seed means (0.85 and 0.933), which is consistent with mild optimism from developing the design on the benchmark. The ordering is preserved: no_veto has higher power, with non-overlapping 95% CIs, and a statistically indistinguishable FPR. Both two-stage designs clearly beat the single-stage screen (0.633).

# Ablations

**Table: ablations of Screen-then-confirm telegraph fingerprint on a clean DC drive, with a control-cell placebo veto** (decisive_score on the full benchmark, pipeline-measured).

| Variant | Removes | decisive_score |
|---|---|---|
| full method | – | 0.8333 |
| full method, re-run | – | 0.8333 |
| no-confirm-strict | Stage-2 held-out confirmation (screen-then-confirm replication) | 0.0417 |
| no-placebo-veto | Placebo veto on control cell and low-power-only epochs | 0.9583 |
| triac-single-meter | Generic equipment: DC drive + true-RMS second meter | -1.0417 |
| no-dither-AB-difference | Randomised high/low dithering with self-referenced ratio contrast | -0.8750 |
| mean-statistic | Two-state switching LLR (telegraph fingerprint statistic) | 0.8750 |

Ablation critic: attributable.


Each variant removes one component and keeps the rest. Every row uses the default design seed.

**The dithered self-referenced ratio contrast is essential.** In this variant the DC drive, ladder, screen/confirm and veto are kept, but the dithered ratio is replaced by a constant-power A − B contrast between cells. The score collapses to -0.875: FPR rises to 0.25, power falls to 0.375, and magnitude error rises to 10.9.

**Held-out confirmation is essential.** A single-stage claim at the matched nominal α of 0.0025 keeps FPR at 0 but cuts power to 0.04, giving 0.042. Replication, not a stricter threshold, is what allows the loose screen. On fresh scenarios, the single-stage screen at α = 0.01 has FPR 0.028.

**Clean metering is necessary but not sufficient.** With triac drives and a single meter the score is -1.04 (FPR 0.25, power 0.21). The equipment-matched baseline shows that the same equipment adds nothing to the MFMP design.

**The placebo veto hurts.** Removing it gives 0.958 with the default seed and a mean of 0.933 over 10 seeds; it is better than the scored configuration in every seed. On fresh scenarios it raises power from 0.823 to 0.894.

**Switching LLR versus mean statistic: inconclusive, slightly favouring the LLR.** With the default seed, the mean statistic scored 0.875 against 0.833 for the LLR. Over 10 seeds the two are tied when the veto is present (0.854 vs 0.85). Without the veto, the LLR is ahead (0.933 vs 0.896), and only the mean-statistic variants produced a null claim.

# Limitations

- **Simulation only.** All results come from sim.py's artefact models. Real Celani-wire cells may have artefacts the simulator does not include.
- **The false-positive guarantee is approximate.** The measured null claim rate is 0.006 for the scored configuration and 0.007 without the veto, against a nominal 0.0025. Stage 1 flags 9.1% of nulls against a nominal 5%. An alpha-spending rule across rungs, or a lower α₁, would probably bring stage 1 into line. We have not tested this.
- **Tuned thresholds and no sensitivity analysis.** Several constants were set during development on the benchmark and were not varied: the 5.5 h settling discard, the 0.002 plateau gate, the σ_s floor (0.05) and default (0.5), the factor-of-3 consistency rule, the conditional-power cutoff and the rung powers. The fresh-scenario results come from the same generator, so they test generalization to new draws but not to a different artefact model. Performance on fresh draws was modestly lower than on the benchmark.
- **The recommended configuration is only partly measured.** no_veto, our recommendation, was measured under 10 seeds and on 2,000 fresh scenarios. simplified was measured under 10 seeds but not in the fresh-scenario calibration.
- **Weak regions.** Power is lowest for thresholds in [54, 59) W and for duty below 0.55. The ladder is fixed and has only two rungs above 48 W. We have not tested whether a denser top of the ladder or longer confirmation blocks would help.
- **Cost.** The method costs about $8,000 per scenario, against $5,660 for the original baseline and $8,160 for the equipment-matched baseline. Under a tighter budget the confirmation may not fit.
- **Partial independence of the stages.** σ_s is pooled across the two stages.

# Conclusion

We replaced MFMP-style best-window differencing between two cells with three changes:

- a self-referenced, randomized high/low power-dithering contrast;
- a look-elsewhere-corrected screen across a power ladder;
- an independent held-out confirmation with fresh random labels, run on a clean DC drive.

On the 48-scenario simulated benchmark this raises decisive_score from -2.21 to 0.833 for the configuration as originally specified (mean 0.85 over 10 design seeds), with no claims on the 24 nulls.

On 2,000 fresh scenarios the false-positive rate is small but not zero: 0.006 (95% CI 0.0022–0.013), above the nominal 0.0025 because the stage-1 screen is anti-conservative. Power is 0.823.

The gain is attributable to the design. The equipment-matched baseline scores -2.25, while removing dithering or confirmation collapses the method. The clean drive is a necessary precondition for the design, not a source of gain on its own.

Two parts of the original proposal are not supported. The control-cell placebo veto reduces power and barely changes false positives. The two-state switching statistic is not clearly better than a plain mean, although it is no worse and may be slightly better without the veto.

We recommend the design without the veto: dither each cell against itself at high and low power in random order, screen across powers with a max-statistic permutation test, and claim only after a fresh, independently randomized confirmation block. On fresh scenarios this design scores 0.859, with power 0.894 and a false-positive rate of 0.007. Correcting the stage-1 sequential looks is the obvious next step.
