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

1. **No pre-agreed decision rule, so disputes never end**
2. **The claimed site is not pinned down, so nothing can be tested**
3. **Dating methods measure the wrong event**
4. **No measured false-positive rate for 'site-like' natural seabed**
5. **Public bathymetry is too coarse, and has gaps, where it matters**
6. **The claimant's evidence is unscaled, unlocated and selectively chosen**
7. **'Damaged' and 'displaced' blocks cannot be told apart from storm or tsunami movement**
8. **Sea-level reasoning ignores local vertical motion**
9. **Only two answers are tested, and local human-made alternatives are left out**
10. **Analysts are not independent or blinded, and their agreement is not measured**
11. **Absent tool marks cannot refute the claim**
12. **Permit friction for sampling, and no stopping rules, raise cost and stall cases**
13. **No way to record a claimant who refuses to take part**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work from memory, without a literature search.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 6.0 | Pedestal clock: dating when the "walls" were placed from the rock they shielded beneath them, calibrated on nearby structures of known age | Karst erratic-pedestal denudation dating: limestone pedestals under glacial erratics, such as the Norber erratics in Yorkshire and pedestals in the Bu… |
| 6.0 | Hydrodynamic survival filter: testing whether the "walls" could have kept their arrangement through every wave event their claimed age requires them to have survived | Coastal-boulder transport inversion work: Nott (2003), Nandasena et al. (2011), and Engel & May (2012), which back-calculate the flow needed to move a… |
| 6.0 | Archive time-lapse with power-calibrated non-detection: dating the latest possible emergence of the Atlantica "walls" from 70 years of low-tide imagery and 230 years of charts | There is no direct precedent. The idea combines four existing pieces: (1) Banning-style archaeological survey detection functions and sweep-width / im… |
| 5.5 | Claimant-in-the-lineup: a pre-registered blind identification parade that measures the local false-positive rate and the claimant's own ability to tell built from natural | There are three strands of prior work, and none of them combines everything here. (1) Blind tests with known controls, used to measure analyst accurac… |
| 5.5 | Digital refit kinematics: reassemble the claimant's "displaced" and "damaged" blocks to find where they came from and how they moved, then test that against collapse, wave transport and in-place break… | There are three strands of closely related work. (1) Coastal boulder deposit (CBD) studies match transported boulders back to their source sockets to… |
| 5.0 | Sealed rival forecasts on randomly drawn, unseen quadrats: a pre-registered prediction contest between the Atlantica hypothesis and its natural and historic alternatives | The Transparent Psi Project (Kekecs et al. 2023, Royal Society Open Science). It used a consensus design agreed by proponents and skeptics, pre-regist… |
| 4.0 | Bedding-vector fingerprint: a pre-registered structural-geology test of whether the "concentric walls" are eroded bedrock rings or placed blocks | McKusick & Shinn (1980, Nature, "Bahamian Atlantis reconsidered") and Shinn (2004/2009, Skeptical Inquirer / beachrock work) on the Bimini Road. They… |
| 3.5 | Foundation-contact bracketing: date the "walls" from the layer they stand on and the layer that buries them, using the shelf's transgressive ravinement surface and the substrate's own sea-level age | Stratigraphic bracketing (earliest and latest possible date, Harris matrix) as used to date submerged sites such as Atlit Yam, Pavlopetri and Bouldnor… |
