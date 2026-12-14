# Meta-review

## Round 1: paper (Screen-then-confirm telegraph fingerprint on a clean DC drive, with a control-cell placebo veto)

**Decision: accept**

**Standing.** On the full benchmark (48 scenarios: 24 with an effect, 24 nulls), the scored configuration reaches decisive_score 0.833. The reproduced MFMP baseline scores -2.208.
- Power rises from 0.50 to 0.83.
- False-positive rate falls from 0.54 to 0.
- Magnitude error falls from 4.58 to 0.10.
- There are no failures, at about $7,959 per scenario.

**The gain comes from the proposed design, not the equipment.**
- Giving the MFMP protocol the same DC drive and true-RMS meter leaves it at -2.25. The design therefore accounts for about +3.08 of the gain.
- Removing the core mechanism (randomized high/low dithering with the self-referenced ratio) drops the method to -0.875 (FPR 0.25, power 0.375).
- Removing the held-out confirmation drops it to 0.042, even with a single-stage threshold matched to the same nominal α of 0.0025.
- The clean drive is necessary but not sufficient: with a triac and one meter the method scores -1.04.
- These effects are many times larger than the variation across design seeds (10-seed mean 0.85, range 0.792–0.917).

**The evidence goes beyond the 24 benchmark nulls.** On 1,000 fresh null and 1,000 fresh effect scenarios, with seeds disjoint from the benchmark:
- the scored configuration has FPR 0.006 (95% CI 0.0022–0.013) and power 0.823, for a score of 0.793;
- the no-veto variant has FPR 0.007 and power 0.894, for a score of 0.859;
- a single-stage screen at α = 0.01 scores 0.633 (FPR 0.028).

The headline therefore carries over to new draws, with mild optimism from developing the design on the benchmark.

**Weaknesses, none of which overturns the main claim:**
1. **The placebo veto hurts.** The scored configuration includes it, yet dropping it improves the score in 10 of 10 seeds (mean 0.933) and raises power on fresh scenarios from 0.823 to 0.894 at essentially the same FPR. The two-state switching likelihood ratio is not clearly better than a plain mean statistic. The authors say both things openly and recommend no_veto. The scored artefact is therefore slightly below the best measured design, but the components doing the work are the claimed core.
2. **Stage 1 is anti-conservative.** It flags 9.1% of nulls against a nominal 5%. The fresh-scenario FPR of 0.006–0.007 sits above the nominal 0.0025. Weighted 5× in the score, this costs only about 0.03. Alpha-spending across the four rungs is an obvious, cheap fix that was not run.
3. **The strongest competitor is missing.** No in-situ reference-heater calibration in H2 was compared, and the tuned constants were not varied in any sensitivity analysis.
4. **External validity depends on the simulator.** The contrast relies on the effect being off at P_L = 24 W, which holds in sim.py because thresholds start at 32 W.
5. **Novelty is modest.** Randomized modulation, permutation max-statistics and screen-then-replicate are each standard. The contribution is a sound combination and a careful evaluation in one simulator.

**Decision.** These are limits on scope, and incremental improvements are available. None is a failure of the core mechanism or of the evidence for the main claim. The design is principled, robustly attributable, calibrated against large fresh samples, and its reporting is honest. It meets the bar.

Final paper: paper (accepted by the meta-reviewer).
