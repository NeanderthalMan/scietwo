"""Build LENR-workpackage-analysis.html from the run artifacts, the re-scoring and the charts."""
import json, os, statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")              # charts.py writes fig/ and derived.json here
F = os.path.join(OUT, "fig")
D = json.load(open(os.path.join(OUT, "derived.json")))
tele = D["tele"]
tm, tlo, thi = st.mean(tele), min(tele), max(tele)
stress = D["stress"]

def svg(name):
    s = open(os.path.join(F, name + ".svg")).read()
    return s[s.index("<svg"):]

def pct(x): return f"{x:.2f}"

sel0, sel1 = stress["Selected"]
nv0, nv1 = stress["Selected, no veto"]
gc0, gc1 = stress["Gas-chopped lock-in"]
sv0, sv1 = stress["Isothermal servo"]
b0, b1 = stress["MFMP baseline"]

HTML = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>The LENR workpackage: a full analysis</title>
<style>
@page {{ size: letter; margin: 0.8in 0.85in 0.85in 0.85in;
  @bottom-right {{ content: counter(page) " / " counter(pages); font: 8pt 'Helvetica Neue', Arial; color: #666; }} }}
:root {{ --ink:#191919; --ink2:#666; --rule:#e6e6e6; --blue:#257de0; --orange:#f47230; --tint:#f5f8fc; }}
body {{ font: 10pt/1.5 'Helvetica Neue', Helvetica, Arial, sans-serif; color: var(--ink); margin: 0; }}
h1 {{ font-size: 21pt; line-height: 1.2; margin: 0 0 6pt; font-weight: 600; letter-spacing: -0.01em; }}
h2 {{ font-size: 13.5pt; margin: 22pt 0 6pt; font-weight: 600; break-after: avoid; }}
h3 {{ font-size: 10.5pt; margin: 14pt 0 4pt; font-weight: 600; break-after: avoid; }}
p {{ margin: 0 0 7pt; }}
.byline {{ color: var(--ink2); font-size: 9pt; margin-bottom: 14pt; }}
.lede {{ font-size: 11pt; }}
.box {{ background: var(--tint); border-left: 3px solid var(--blue); padding: 9pt 12pt 3pt; margin: 10pt 0 12pt; break-inside: avoid; }}
.box.warn {{ border-left-color: var(--orange); background: #fdf6f2; }}
.box h3 {{ margin-top: 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.8pt; break-inside: avoid; }}
th {{ text-align: left; font-weight: 600; color: var(--ink2); border-bottom: 1px solid #bbb; padding: 3pt 6pt 3pt 0; }}
td {{ border-bottom: 1px solid var(--rule); padding: 3pt 6pt 3pt 0; vertical-align: top; }}
td.n, th.n {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
tr.hl td {{ font-weight: 600; }}
figure {{ margin: 8pt 0 12pt; break-inside: avoid; }}
figure svg {{ width: 100%; height: auto; display: block; }}
h2 {{ break-after: avoid; }} .box + figure {{ break-before: avoid; }}
figcaption {{ font-size: 8.5pt; color: var(--ink2); margin-top: 3pt; }}
figcaption b {{ color: var(--ink); }}
ul, ol {{ margin: 0 0 8pt; padding-left: 16pt; }}
li {{ margin-bottom: 3pt; }}
code {{ font: 8.5pt Menlo, monospace; background: #f3f3f3; padding: 0 2pt; border-radius: 2px; }}
pre {{ font: 8pt/1.45 Menlo, monospace; background: #f6f6f6; padding: 7pt 9pt; white-space: pre-wrap; break-inside: avoid; }}
.small {{ font-size: 8.5pt; color: var(--ink2); }}
.pb {{ break-before: page; }}
.kpis {{ display: flex; gap: 10pt; margin: 10pt 0 14pt; }}
.kpi {{ flex: 1; border-top: 2px solid var(--rule); padding-top: 5pt; }}
.kpi .v {{ font-size: 17pt; font-weight: 600; font-variant-numeric: tabular-nums; }}
.kpi .l {{ font-size: 8pt; color: var(--ink2); line-height: 1.3; }}
a {{ color: var(--blue); text-decoration: none; }}
</style></head><body>

<h1>The LENR workpackage: from MFMP's open questions to a decisive simulated test</h1>
<div class="byline">Full analysis · 14 December 2026 · scietwo (open rebuild of ScientistTwo, arXiv:2609.19644) · runs with <code>claude-opus-5-5</code></div>

<p class="lede">The workpackage has three parts. A <b>seeds-only run</b> mapped what holds back the Martin Fleischmann Memorial Project's (MFMP) excess-heat work. A <b>simulated calorimetry lab</b> made the computable part of that problem runnable. A <b>full pipeline run</b> on that lab then designed, tested, ablated, wrote up and peer-reviewed an experimenter. That experimenter separates a small, intermittent simulated effect from planted artefacts far better than MFMP's own practice. This report puts the three together, checks the published numbers independently, and adds two findings that change how the main result should be read.</p>

<div class="kpis">
 <div class="kpi"><div class="v">−2.21 → 0.83</div><div class="l">decisive_score, MFMP practice → selected design (48 scenarios)</div></div>
 <div class="kpi"><div class="v">54% → 0%</div><div class="l">false claims on null scenarios</div></div>
 <div class="kpi"><div class="v">0.006</div><div class="l">false-positive rate on 1,000 fresh nulls (95% CI 0.002–0.013)</div></div>
 <div class="kpi"><div class="v">$20.81</div><div class="l">total model spend: $2.10 seeds run + $18.71 full run</div></div>
</div>

<div class="box">
<h3>Key findings</h3>
<ol>
<li><b>The headline result holds up.</b> Re-scoring every published solver against the unmodified harness reproduced all nine deterministic scores exactly, including the selected method's 0.833 (power 0.833, no false positives) and the baseline's −2.208.</li>
<li><b>MFMP practice cannot tell an effect from no effect in this lab.</b> The baseline claims an effect in 75% of effect scenarios and in 54% of nulls. Six of its 18 "detections" are in scenarios where the effect was never switched on. Its reported magnitudes have a median relative error of 4.6, against 0.10 for the selected method.</li>
<li><b>The design, not the equipment, accounts for the gain</b> (+3.08 of score). Randomized self-referenced power dithering and a held-out confirmation do the work. A clean DC drive is necessary but does not help on its own.</li>
<li><b>The scored configuration is not the best measured one.</b> Dropping the placebo veto improves the score in 10 of 10 design seeds (0.933 vs 0.85). The paper says so and recommends the no-veto variant.</li>
<li><b>New: the margin over the seed idea is smaller than reported.</b> The telegraph seed solver seeds its RNG from the clock. Its recorded 0.667 was one draw. Over 20 draws it averages {tm:.2f} (range {tlo:.2f}–{thi:.2f}), close to the selected method's 10-seed mean of 0.85. What evolution bought is mainly the zero false-positive rate.</li>
<li><b>New: every evolved design leans on a documented prior.</b> The problem's context notes state that the trigger lies at 32–58 W, and the designs use low-power rungs (24 W, or 10 and 32 W) as effect-free references. With triggers drawn from 10–32 W instead, the selected method's power falls from {sel0:.2f} to {sel1:.2f}, and the gas-chopped design's from {gc0:.2f} to {gc1:.2f}. No false positives result, but the "decisive test" is only decisive for effects that respect that prior.</li>
</ol>
</div>

<h2>1. The workpackage at a glance</h2>
<table>
<tr><th>Part</th><th>What it is</th><th>Where</th><th class="n">Spend</th></tr>
<tr><td>Seeds-only run (8 Dec)</td><td>The real MFMP problem. 15 limitations and 8 research directions, each naming the measurement that would confirm it and the one that would expose an artefact. Nothing past §3.1 can run, because the "baseline" is physical experiments.</td><td><code>examples/lenr-mfmp/</code>, with its own PDF</td><td class="n">$2.10</td></tr>
<tr><td>Simulator (<code>lenr-sim</code>)</td><td>The computable part of the problem: does an experiment's design and analysis tell a real effect from the artefacts raised against MFMP? A toy two-cell Celani-wire lab with hidden truth, 242 lines, standard library only.</td><td><code>examples/lenr-sim/</code></td><td class="n">—</td></tr>
<tr><td>Full run (11–14 Dec)</td><td>Seeds → evaluate → evolve → ablate → write and review → meta-review on the simulator. 13 coding-agent sessions, 36 model calls.</td><td><code>examples/lenr-sim/runs/20261211-095410-full/</code></td><td class="n">$18.71</td></tr>
</table>

<h3>How the simulator encodes MFMP's limitations</h3>
<p>Every scenario hides a truth (an effect of 0.3–3 W, or none) and every artefact at a randomly drawn strength. The experimenter sees only instrument readings. It chooses equipment within $25,000 and 120 days, runs epochs one at a time, and ends with a claim or no claim. The score is <b>decisive_score = power − 5 × false-positive rate</b>, so one false claim costs as much as five missed effects. That weighting is the point of the problem: a field whose central difficulty is unconvincing positives.</p>
<table>
<tr><th>Hidden in each scenario</th><th>Model</th><th>MFMP limitation it stands for</th></tr>
<tr><td>Real effect</td><td>0.3–3 W on a treated wire, only in H2, only above a trigger of 32–58 W, on/off with 40–100% duty</td><td>L6, no identified trigger</td></tr>
<tr><td>Gas conduction, wire mismatch</td><td>Conductance +10–20% from vacuum to H2, different per cell; ~2% per wire</td><td>L2, control not matched</td></tr>
<tr><td>Triac drive</td><td>Meter error ~3%, power-dependent, plus ~4% per unit H loading</td><td>L3, input power fragile</td></tr>
<tr><td>Ambient, thermocouples</td><td>Diurnal and random-walk room temperature; thermocouple gain drift in H2</td><td>L12, long-run drift</td></tr>
<tr><td>Chemistry</td><td>H uptake/release 3–12 kJ per wire; one-off oxide reduction 5–40 kJ over 12–72 h</td><td>L5, chemical energy unbounded</td></tr>
<tr><td>Settling</td><td>0.75 h (isoperibolic) or 0.3 h (Seebeck) lag after any change</td><td>—</td></tr>
</table>
<p class="small">Not modelled: replication across labs, deuterium, radiation and nuclear products, high-temperature reactors and emissivity, or any physics of a real effect. The simulator says nothing about whether LENR is real. It grades experimental design and analysis.</p>

<h2>2. Why MFMP practice fails here</h2>
<p>The baseline reproduces MFMP's Celani-wire protocol. It uses isoperibolic cells on triac drives with one meter each, and compares the treated wire against an untreated "inactive control". It calibrates for two days in argon, runs 30 days in H2 at 48 W, takes the best 5-day window of the power difference, and claims at 3σ. Scenario by scenario, it behaves almost like a biased coin:</p>
<table>
<tr><th></th><th class="n">Effect scenarios (24)</th><th class="n">Null scenarios (24)</th></tr>
<tr><td>Claimed an effect</td><td class="n">18 (75%)</td><td class="n">13 (54%)</td></tr>
<tr><td>…of which the effect was actually on for ≥24 h</td><td class="n">12</td><td class="n">—</td></tr>
<tr><td>Effect never switched on (trigger above 48 W)</td><td class="n">9</td><td class="n">—</td></tr>
</table>
<p>Across the 24 nulls, the baseline's reported excess correlates with the hidden triac loading bias of the active cell (r = −0.63) and with its thermocouple drift in H2 (r = +0.51). It does not correlate with the oxide-reduction heat (r ≈ 0). The false positives therefore come from the input-power and thermometry artefacts, amplified by choosing the best of about 26 windows, rather than from chemistry. The run's own limitation extractor named all ten failure modes (best window, argon calibration, unswapped control, triac meter, single power, no on/off manipulation, chemistry transients, drift, inflated magnitude, fixed horizon). Each matches an artefact planted in <code>sim.py</code>.</p>
<figure>{svg("fig2_truth")}
<figcaption><b>Figure 1. Reported excess against the truth, per benchmark scenario.</b> Filled dots are claims, open dots are not. Nulls sit at x = 0. The baseline's estimates spread over ±7 W regardless of the truth (two values clipped at ±8 W). The selected method's claims lie close to the diagonal, and it makes no claims on nulls. Re-scored for this report from the published solvers.</figcaption></figure>

<h2>3. What the pipeline did</h2>
<h3>Seeds (§3.1)</h3>
<p>The extractor found 10 limitations of the baseline, and the verifier accepted them in one round. The generator proposed 8 ideas, scored for novelty 3.5–4.5 out of 10. The novelty critic saw each as a new combination of standard methods (modulated calorimetry, randomization tests, crossover designs, e-values), not a new principle.</p>
<h3>Evaluate and evolve (§3.2–3.3)</h3>
<p>The loop ran 2 rounds and stopped at 4 good ideas. Three seeds were built by the coding agent; gas-chopped lock-in needed a second attempt. One evolved idea, combining the telegraph test with the servo's DC drive and a held-out confirmation, became the best method. Five seeds were never built: wire-swap crossover with e-values, the 2×2×2 factorial triple-difference, pseudo-random system identification, artefact-orthogonal triangulation, and the Bayesian adaptive design.</p>
<figure>{svg("fig1_ladder")}
<figcaption><b>Figure 2. Every scored design on the full benchmark.</b> Blue: the selected method. Dark gray: the MFMP baseline and its equipment-matched variant. Light gray: seed ideas and single-component ablations of the selected method. All values re-scored for this report and identical to the run's records. The telegraph seed is shown at its recorded draw; see §5.</figcaption></figure>

<h3>The selected method in one paragraph</h3>
<p>Both cells run isoperibolic, on DC drives, with power read from an independent true-RMS meter. The treated wire is in A and the untreated wire in B, both in H2 throughout. After a loading gate at P<sub>L</sub> = 24 W, the method climbs a ladder of high powers (40, 48, 54, 59 W) in 24-hour blocks. Each block is one 12-hour epoch at P<sub>H</sub> and one at P<sub>L</sub>, in a coin-flip order. The block contrast z = P<sub>H</sub>(y<sub>H</sub>/y<sub>L</sub> − 1) compares the cell with itself. That cancels any multiplicative bias (gas conduction, cell mismatch, calibration gas), and power-independent chemical heat shows up as a deficit, not an excess. A two-state switching likelihood ratio is tested against a within-block label-permutation null, maximized over rungs. A rung flagged at α<sub>1</sub> = 0.05 must then pass a fresh, independently randomized confirmation at α<sub>2</sub> = 0.05, with a consistent jump size. A placebo veto on the control cell sits between the two stages.</p>

<h3>Ablate (§3.4)</h3>
<table>
<tr><th>Remove or change</th><th class="n">Score</th><th class="n">Power</th><th class="n">FPR</th><th>Reading</th></tr>
<tr class="hl"><td>Nothing (selected)</td><td class="n">0.833</td><td class="n">0.833</td><td class="n">0</td><td></td></tr>
<tr><td>Dithering → plain A−B difference</td><td class="n">−0.875</td><td class="n">0.375</td><td class="n">0.25</td><td>Core mechanism</td></tr>
<tr><td>DC drive → triac, single meter</td><td class="n">−1.042</td><td class="n">0.208</td><td class="n">0.25</td><td>Ratio does not cancel loading-drift meter error</td></tr>
<tr><td>Confirmation → single stage at matched α</td><td class="n">0.042</td><td class="n">0.042</td><td class="n">0</td><td>Replication, not a stricter α, preserves power</td></tr>
<tr><td>Placebo veto → none</td><td class="n">0.958</td><td class="n">0.958</td><td class="n">0</td><td>Veto rejects real effects</td></tr>
<tr><td>Switching LLR → mean statistic</td><td class="n">0.875</td><td class="n">0.875</td><td class="n">0</td><td>Within seed noise (see below)</td></tr>
</table>
<p>The ablation critic judged the gain <i>attributable</i>. Two ablations beat the full method. Ablate does not adopt a better variant; that is tracked as a separate pipeline issue.</p>

<h3>Write, review and meta-review (§3.5–3.6)</h3>
<p>The paper scored 5.0 in round 1, 6.0 in round 2, and 6.5 from the independent final reviewer, out of 10. Round 1 asked for three experiments, and the pipeline ran all three. The paper then changed its claims to match the results. It replaced "FPR = 0" with a measured rate and recommended the no-veto variant. The meta-reviewer accepted in round 1. It listed five weaknesses and judged that none of them overturned the main claim.</p>
<table>
<tr><th>Rebuttal experiment</th><th>Result</th></tr>
<tr><td>Design-seed variance (10 seeds)</td><td>Selected 0.85 (0.79–0.92); no-veto 0.933 (0.875–1.0), better in 10 of 10 seeds; mean statistic 0.854; FPR 0 in every seed</td></tr>
<tr><td>1,000 fresh nulls + 1,000 fresh effects</td><td>Selected: FPR 0.006 (0.002–0.013), power 0.823, score 0.793. No-veto: FPR 0.007, power 0.894, score 0.859. Screen only at α = 0.01: FPR 0.028, score 0.633</td></tr>
<tr><td>Equipment-matched baseline</td><td>MFMP protocol with DC drive + true-RMS meter: −2.25 (power 0.46, FPR 0.54). Design accounts for +3.08</td></tr>
</table>

<h2>4. How robust is the result on the simulator's own terms?</h2>
<p>The fresh-scenario calibration is the strongest evidence in the run. It used seeds disjoint from the benchmark and read the hidden parameters only afterwards, to break power down:</p>
<figure>{svg("fig3_breakdown")}
<figcaption><b>Figure 3. Power on 1,000 fresh effect scenarios, by hidden trigger threshold and duty cycle.</b> Points are rates, bars are 95% intervals. Power falls for triggers above 54 W, where only the top rung (59 W) is above threshold, and for low duty cycles. Removing the veto raises power in every bin. Data: the run's <code>calib_results.json</code>.</figcaption></figure>
<p>Two calibration details matter for a test that calls itself decisive.</p>
<ul>
<li><b>Stage 1 is anti-conservative.</b> It flags 9.1% of nulls against a nominal 5%, probably because of four sequential looks with no alpha-spending. The end-to-end FPR (0.006) is above the nominal α<sub>1</sub>α<sub>2</sub> ≈ 0.0025. Under the 5× weight this costs only about 0.03 of score, but the interval excludes the nominal rate.</li>
<li><b>The null contrast is centred slightly below zero</b> (pooled block z −0.005 W, t = −7). That is the sign the design predicts, since power-independent chemistry appears as a deficit. It means the test is mildly conservative against chemistry artefacts, not inflated by them.</li>
</ul>
<p>On the benchmark itself, the four effect scenarios the selected method misses all had the effect visible (≥24 h above threshold). Three of the four are rescued by dropping the veto. The fourth, 5028, has a large effect (2.5 W) but the lowest duty cycle of any effect scenario (0.44); no other design claims it. Only the baseline does, with an estimate twice the truth.</p>

<h2>5. Independent checks made for this report</h2>
<h3>Reproduction</h3>
<p>All ten published solvers were re-run per scenario against byte-identical copies of <code>sim.py</code> and <code>bench.py</code>, recording each scenario's hidden truth alongside the outcome. Nine reproduce their recorded metrics exactly. The tenth, the telegraph seed solver, does not, and cannot.</p>

<div class="box warn">
<h3>Finding A: the seed telegraph solver is non-deterministic</h3>
<p>Its constructor seeds its RNG with <code>time.time_ns()</code>, so each benchmark run draws new dither labels and permutations. The recorded 0.667 (one false positive) was one draw. Twenty fresh draws:</p>
</div>
<figure>{svg("fig4_tele")}
<figcaption><b>Figure 4. The telegraph seed solver's score over 20 draws.</b> Mean {tm:.3f}, median {st.median(tele):.3f}, range {tlo:.3f}–{thi:.3f}. 7 of 20 draws make at least one false claim. 13 of 20 score at least the selected method's 0.833.</figcaption></figure>
<p>Two consequences follow. First, the full critic's statement that the selected method "beats the telegraph solver's 0.667" compares one deterministic run with one random draw. On expectation, the seed scores {tm:.2f} against the selected method's 0.85 across 10 design seeds, so the gain from evolution is about {0.85 - tm:+.2f}, not +0.17. Second, what evolution clearly did buy is reliability. The telegraph seed makes a false claim on about 1.7% of null scenario-draws (8 in 480). The selected method made none on the benchmark in any seed, and 0.6% on fresh nulls. Under a 5× penalty that difference is most of the value.</p>
<p class="small">Pipeline implication: <code>stages.evaluate.measure</code> treats one benchmark run as the score. A solver that is not seeded deterministically should either be rejected or be measured over several runs. This is worth an issue in the <code>stw-</code> tracker.</p>

<div class="box warn">
<h3>Finding B: the designs exploit the documented trigger range</h3>
<p>The problem's context file (<code>lenr-sim/NOTES.md</code>, given to every agent) states that the trigger lies at 32–58 W. Every design that did well uses power below 32 W as an effect-free reference. The selected method uses P<sub>L</sub> = 24 W. The gas-chopped design fits its null trend on "blank rungs" at 10 and 32 W, "so that they stay below any plausible trigger". The meta-reviewer flagged this as an external-validity limit but did not measure it.</p>
</div>
<p>To measure it, this report ran 200 effect scenarios (seeds 9,000,000+) twice. The first pass kept the triggers as drawn (32–58 W). The second redrew each trigger uniformly from 10–32 W, leaving every other parameter unchanged. Nulls are unaffected by the trigger, so false-positive rates do not move.</p>
<figure>{svg("fig5_stress")}
<figcaption><b>Figure 5. Power when the trigger falls below the documented range.</b> 200 effect scenarios, same seeds in both bars. Self-referenced and blank-rung designs lose most or all of their power, because the effect is also on in their reference epochs and cancels. The baseline's "power" counts claims made for any reason (§2), so its bar does not indicate a sound test.</figcaption></figure>
<p>This does not mean the designs are wrong. They used information the problem handed them, and they fail safe: a lower trigger produces misses, not false claims. But it narrows what the run shows. Its result is a decisive test <i>for an effect that is off below about 30 W</i>. A real Celani-type effect with an unknown or temperature-driven trigger would need a reference that does not depend on that prior. Candidates are the in-situ reference heater (the competitor the final reviewer asked for and the simulator offers), a gas reference that includes argon or helium, or a wire swap. The benchmark could test this directly by widening the trigger range, or by not stating it in the context file.</p>

<h2>6. Assessment</h2>
<h3>What the workpackage establishes</h3>
<ul>
<li>In a lab that contains the artefacts raised against MFMP, MFMP's analysis practice produces claims about as often without an effect as with one. Better equipment alone does not fix that (−2.21 → −2.25).</li>
<li>A design with randomized self-reference and held-out replication, on clean drive electronics, separates a 0.3–3 W intermittent effect from those artefacts. It reaches about 0.82–0.89 power at a false-positive rate below 1%, verified on 1,000 fresh nulls, for about $8,000 and 31 days per experiment.</li>
<li>The pipeline can carry an open-ended scientific framing (the seeds run) into a scored, ablated and reviewed result in about three days and $21 of model spend. Its own reviewers then narrowed the claims honestly.</li>
</ul>
<h3>What it does not establish</h3>
<ul>
<li>Anything about whether LENR is real. The effect is a parameter in <code>sim.py</code>.</li>
<li>That the design works when the trigger range is unknown (Finding B), or against a model mismatch between simulator and real cells. Fresh scenarios come from the same generator.</li>
<li>That it beats a competent conventional protocol. No in-situ reference-heater design was compared, and the tuned constants (5.5 h settling discard, 0.002 plateau gate, σ floor, factor-3 consistency rule) were never varied.</li>
<li>A firm ranking among the top designs. Differences of one to three scenarios are within seed noise, and the seed solver's single recorded draw understated it (Finding A).</li>
</ul>
<h3>Bookkeeping issues noted by reviewers and confirmed here</h3>
<ul>
<li>The round-1 reviewer described a "24-scenario benchmark". The benchmark has 48 scenarios (24 effect, 24 null); the paper was corrected in round 2.</li>
<li>The fresh-effect outcome categories sum to 998 of 1,000, and null accounting (91 flagged − 12 vetoed vs 80 confirmed) implies re-flagging after a veto that is not explained.</li>
<li>The scored artefact keeps the veto that the paper recommends removing.</li>
</ul>

<h2>7. Recommended next steps</h2>
<table>
<tr><th>#</th><th>Step</th><th>Why</th></tr>
<tr><td>1</td><td>Score the no-veto variant with alpha-spending across rungs as the reference design</td><td>Best measured configuration; fixes stage-1 anti-conservatism at little cost</td></tr>
<tr><td>2</td><td>Add an in-situ reference-heater competitor, with H2 calibration and pre-registered windows</td><td>The strongest conventional alternative, still missing</td></tr>
<tr><td>3</td><td>Widen the hidden trigger range (e.g. 10–58 W) or remove it from <code>NOTES.md</code>, and re-run</td><td>Tests designs without the prior they currently lean on (Finding B)</td></tr>
<tr><td>4</td><td>Make <code>evaluate.measure</code> detect or average over non-deterministic solvers</td><td>Scores should not depend on the clock (Finding A)</td></tr>
<tr><td>5</td><td>Let ablate adopt a better ablation as the method</td><td>Two ablations beat the scored method here</td></tr>
<tr><td>6</td><td>Carry the design back to the real MFMP problem: DC drives, true-RMS metering, randomized self-referenced power dithering with a pre-registered held-out confirmation, plus a reference that does not assume a trigger floor</td><td>The design is cheap (about $2,500 over MFMP's equipment) and directly addresses L1, L2, L3, L6, L11 and L12 of the seeds run</td></tr>
</table>

<h2>Appendix A. Spend by role (full run)</h2>
<table>
<tr><th>Role</th><th class="n">Calls</th><th class="n">USD</th></tr>
<tr><td>Coding agent, building ideas (subset + full)</td><td class="n">5</td><td class="n">9.28</td></tr>
<tr><td>Coding agent, ablations</td><td class="n">5</td><td class="n">2.57</td></tr>
<tr><td>Coding agent, rebuttal experiments</td><td class="n">3</td><td class="n">2.29</td></tr>
<tr><td>Idea generator + novelty checker</td><td class="n">16</td><td class="n">1.34</td></tr>
<tr><td>Drafter, reviser, reviewers, meta-reviewer</td><td class="n">6</td><td class="n">2.09</td></tr>
<tr><td>Critics, evolver, ablation planner, limitation extractor and verifier</td><td class="n">14</td><td class="n">1.13</td></tr>
<tr class="hl"><td>Total</td><td class="n">49</td><td class="n">18.71</td></tr>
</table>
<p class="small">The coding agent took 76% of spend. Wall-clock: seeds to ablation on 11 Dec (about 3 hours); write and meta-review on 14 Dec (about half an hour).</p>

<h2>Appendix B. Reproducing this report's numbers</h2>
<p>The per-scenario re-scoring and the stress test use <code>examples/lenr-sim/analysis/per_scenario.py</code>. Run it from a directory holding a solver, pointing it at the directory that holds <code>sim.py</code> and <code>bench.py</code>:</p>
<pre>L=$PWD/examples/lenr-sim; A=$L/analysis/per_scenario.py
cd $L/runs/20261211-095410-full/work/idea-screen-then-confirm-telegraph-fingerprin
python3 $A bench     /tmp/sel.json  $L        # the 48 benchmark scenarios
python3 $A lowp_ctrl /tmp/ctrl.json $L 200    # 200 effect scenarios, trigger as drawn
python3 $A lowp      /tmp/low.json  $L 200    # same seeds, trigger redrawn from 10–32 W</pre>
<p class="small">The script reads hidden scenario parameters only after each run, to label outcomes. The solver never sees them. Sources: run README, <code>final/paper.md</code>, <code>final/reviews.md</code>, <code>final/meta-review.md</code>, <code>artifacts/*.json</code>, <code>events.jsonl</code>, and the rebuttal workspaces under <code>work/</code>. The companion document for the seeds run is <code>examples/lenr-mfmp/LENR-research-directions-MFMP.pdf</code>.</p>
</body></html>
"""
open(os.path.join(OUT, "LENR-workpackage-analysis.html"), "w").write(HTML)
print("ok")
