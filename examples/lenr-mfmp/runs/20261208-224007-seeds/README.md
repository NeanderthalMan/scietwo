# Seeds run: Toward harnessing LENR in MFMP-style nickel-hydrogen and wire systems

Output of `scietwo new examples/lenr-mfmp.yaml` followed by `scietwo seeds <run>`, run on 2026-12-08 with `claude-opus-5-5` (effort high) through the Claude Code backend.
It made 18 model calls. Nothing was built or measured: this is a **seeds-only** problem. Its "baseline" is a body of physical experiments, not code, so stages from 3.2 on cannot run on it (see [../../NOTES.md](../../NOTES.md)).

A readable write-up of this run, with the sources checked and linked by hand afterwards, is [../../LENR-research-directions-MFMP.pdf](../../LENR-research-directions-MFMP.pdf).

| File | What it holds |
|---|---|
| `problem.yaml` | the problem as the run saw it |
| `config.yaml` | budgets and models |
| `artifacts/limitations.json` | limitations of the current state of the field that the extractor found and the verifier accepted |
| `artifacts/seed_ideas.json` | each idea in full (hypothesis, method, limitations addressed, risks) plus the novelty critic's score, closest prior work and rationale |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |

## Limitations found (15)

1. **Celani-wire excess is too small to separate from calorimetric error**
2. **The 'inactive control' is not truly matched, and gas properties change between cells**
3. **Input-power measurement is fragile with changing-resistance wires and triac/PWM drives**
4. **High-temperature reactors use surface temperature and emissivity, not closed energy accounting**
5. **Chemical energy and storage terms are not bounded against the integrated excess**
6. **No identified trigger: the effect is intermittent and runs are selected after the fact**
7. **Hydrogen loading and material state are not measured in situ**
8. **The material supply chain blocks independent replication**
9. **Radiation and heat correlations are weak, unreproduced and open to detector artefacts**
10. **Elemental and isotopic change claims lack contamination control and paired sampling**
11. **No pre-registered analysis, so live-published data still allow flexible choices**
12. **Long-run drift is not handled with in-situ recalibration**
13. **The EVO / 'strange radiation' line has no quantitative, blindable observable**
14. **COP and power density are far too low to be useful, and the high-COP claims are unverified**
15. **Safety and sealing limits restrict instrumentation of the high-temperature reactors**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work from memory, without a literature search. Scores of 3.5–6 mean it saw each idea as a new combination of established methods, not a new mechanism. Several ideas say a clean null with a tight bound is a likely outcome; the problem's rules require each to name the measurement that would expose an artefact.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 6.0 | Chip-scale combinatorial LENR screen: foundry-made Cu–Ni film libraries on MEMS microcalorimeter arrays, with per-pixel chemical-budget closure, built-in sealed controls and pre-registered statistics… | McCluskey & Vlassak (2010) combinatorial nanocalorimetry: composition-spread thin-film libraries on parallel MEMS microhotplate calorimeter arrays. Gr… |
| 5.0 | Closed-cycle micro-randomized trigger trials: commit-reveal randomized trigger vs. energy-matched sham epochs, with every epoch a closed thermodynamic cycle and anytime-valid e-value statistics | The closest work is the Google-funded rigorous LENR re-examination (Berlinguette et al., "Revisiting the cold case of cold fusion," Nature 2019). It a… |
| 4.5 | Hydride-hysteresis test: does the heat follow the hydrogen loading or the drive current? An electrochemically loaded β-NiH foil in a closed-cell Seebeck calorimeter, with loading tracked in situ | McKubre et al. (SRI, 1990s): closed-cell Pd-D electrolysis with in-situ resistance-ratio loading and the loading-threshold result. Berlinguette et al.… |
| 4.0 | Twin-wire, shared-gas null-balance calorimetry: two identical constantan wires in one cell held at the same temperature, with blinded activation of one, H2/He gas interleaving, and AC tracking of ther… | Celani's same-cell design (ICCF-17, 2012): an active constantan wire plus an inert NiCr reference wire sharing one H2/Ar gas fill, compared by switchi… |
| 4.0 | Permeation-flux lock-in calorimetry: a hydrogen-permeated constantan/Ni tube in vacuum, with flux as the modulated trigger and chemical enthalpy bounded per atom | Cited from memory, not checked: gas-permeation LENR experiments on Pd tubes, namely Fralick et al. (NASA Lewis, 1989, H/D permeation through Pd and Pd… |
| 4.0 | Nuclear-ash ledger calorimetry: deuterium-depleted hydrogen in a closed, bakeable all-metal cell, with every possible product channel (D/H, ³He, ⁴He, T, Cu isotopes) counted against integrated heat | Helium-4 ash-versus-heat correlation studies in palladium-deuterium cells: Miles, Bush et al. at China Lake (1991–1994), with blind mass spectrometry… |
| 3.5 | Emissivity-independent test of the Parkhomov reactor: a welded molybdenum capsule radiating into a water-cooled black cavity calorimeter, with a heat thermometer inside the fuel, a Cu-for-Ni chemical… | Berlinguette et al., "Revisiting the cold case of cold fusion," Nature 570 (2019) (Google-funded programme). It built purpose-made calorimeters for hy… |
| 3.5 | Blinded round-robin of sealed wire cartridges: coded active, sham-annealed, untreated and helium cartridges are swapped between several labs, each measured by a Seebeck-envelope calorimeter that is re… | Berlinguette et al., 'Revisiting the cold case of cold fusion', Nature 2019 (Google-funded multi-lab LENR re-examination with careful calorimetry, in-… |
