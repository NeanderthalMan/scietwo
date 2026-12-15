# Seeds run: A cheap, reproducible protocol to test claims of submerged ruins (Atlantica first)

Output of `scietwo new examples/submerged-claims.yaml` followed by `scietwo seeds <run>`, run on 2026-12-14 with `claude-opus-5-5` (effort high) through the Claude Code backend.
It made 18 model calls. Nothing was built or measured: this is a **seeds-only** problem (see [../../NOTES.md](../../NOTES.md)).

| File | What it holds |
|---|---|
| `problem.yaml` | the problem as the run saw it |
| `config.yaml` | budgets and models |
| `artifacts/limitations.json` | limitations the extractor found and the verifier accepted |
| `artifacts/seed_ideas.json` | each idea in full plus the novelty critic's score, closest prior work and rationale |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |

## Limitations found (13)

1. **No pre-registered criteria agreed with the claimant, so disputes never end**
2. **No measured false-positive rate for 'site-like' geometry on natural seabed**
3. **The claim cannot be geolocated: inconsistent position and depth**
4. **Free public bathymetry is too coarse for wall-scale features, and shallow water is poorly covered**
5. **Dating the stones dates natural processes, not construction**
6. **No explicit, pre-registered sea-level and subsidence test**
7. **Too few alternatives tested: 'Atlantis or natural' leaves out other human-made explanations**
8. **The raw data belongs to the claimant and is not open, so independent analysis is impossible**
9. **Interpretation is not blinded**
10. **Some tests can only confirm, never refute, and this is not declared**
11. **No staged stopping rule or cost accounting, so 'undetermined' has no structure**
12. **Sampling under heritage law is not planned, so evidence ends up out of context**
13. **The claim mixes untestable and testable parts**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work from memory, without a literature search.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 6.0 | Claimant-scored blind lineup: the claimant tests their own "walls" against matched natural and known human-made controls, with the decision table signed in advance | The closest precedent is the JREF "One Million Dollar Paranormal Challenge" protocols, together with the Betz/König dowsing tests. In those, the claim… |
| 6.0 | Look-elsewhere audit of the claimant's own 200 dives: rate the claimed "walls" against every other stretch of seabed the claimant filmed | There are three main sources. (1) Claim-testing protocols in which the claimant agrees the pass/fail criteria in advance, such as the JREF Million Dol… |
| 5.5 | Sealed out-of-sample prediction: the claimant's concentric plan must forecast wall segments nobody has seen yet, competing against a joint-set geology model on a new independent survey | The closest prior work is the paranormal-claim testing tradition, especially the James Randi Educational Foundation's Million Dollar Challenge protoco… |
| 5.0 | Use 70 years of low-tide aerial imagery as a free check that can tell whether a feature would have been visible: decide location, depth and "displaced blocks" before any diving | There is no single prior work that combines all of this. The closest are three separate strands. (a) Survey archaeology's sweep-width and detection-fu… |
| 5.0 | Two-prior convergence ledger: a pre-signed table of likelihood ratios across propositions and hypotheses, ordered by information value per dollar, with a verdict once both the claimant's and the scept… | The idea combines four known frameworks. (1) Forensic evaluative reporting with likelihood ratios and a "hierarchy of propositions" (Cook, Evett et al… |
| 4.5 | Rooted-or-placed test: check whether bedding and marker layers run continuously across the joints of the "walls", calibrated on corrales de pesca and natural outcrops, with a wave-transport threshold… | The core test was used in the Bimini Road investigations. Shinn and McKusick cored the blocks (1978–80, reported in Shinn's 2009 "The mystique of beac… |
| 4.0 | Natural-clock bracketing: fix the age of the "walls" between two dates that come from natural processes, not from building | Eugene Shinn's Bimini Road work (Shinn 1978, 2004, 2009): radiocarbon on beachrock blocks, plus cores and bedding orientation showing the blocks were… |
| 4.0 | "A block cannot sink alone": a desk test of whether the subsidence the claim needs is consistent with the region's dated vertical benchmarks and any fault that would separate Salmedina from them | Gutscher, M.-A. (2005), "Destruction of Atlantis by a great earthquake and tsunami? A geological analysis of the Spartel Bank hypothesis," Geology 33:… |
