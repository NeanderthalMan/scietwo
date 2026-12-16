# Trawl-track survey simulator: what it is and is not

The sunken-coastlines problem ([NeanderthalMan/sunken-coastlines](https://github.com/NeanderthalMan/sunken-coastlines/blob/main/sunken-coastlines.yaml)) is
seeds-only. Its top idea (novelty 7.0) was to use bottom trawlers as a calibrated survey: seed
the grounds with serial-marked replica artefacts, measure what fraction is caught and reported,
and turn fishers' reports of artefacts into finds per km² searched at a known detection rate.
This problem makes that idea runnable: **can a survey design tell a deep shelf that was genuinely
emptier from one that only looks empty because of who fishes it, how it is buried and who
reports?** That is the survivorship-bias argument in one question.

It is a toy model. Its numbers are rough, chosen only so that each confound is about as strong as
the signal. It says nothing about any real shelf.

## What is hidden in each scenario (sim.py)

The shelf has three depth bands (A 20–40 m, B 40–60 m, C 60–80 m), each of 16 cells of 100 km².

| Truth or confound | Model | Why it matters |
|---|---|---|
| occupation | shallow band A: 0.2–1.5 artefacts/km² (log-uniform); deep band C relative to A: 0.7–1.4 ("even") or 0.05–0.35 ("sparse"), half each; B in between. Cells scatter log-normally (sd 0.8) around their band mean, which is held exact | the quantity to estimate |
| burial | Holocene sediment thickness per cell; a trawl reaches exp(−thickness/0.25 m) of the artefacts. In half the scenarios band C lies under 0.4–1.2 m of sand | empty-looking deep band may be buried, not empty |
| fishing effort | 500–4,000 h/yr per cell, split between fleets; VMS reports it with ±10% error. In 60% of scenarios fleet C does 80% of band C's fishing | finds follow effort |
| reporting | fleet A (scheme members) reports 30–60% of what it catches, B 5–20%, C 0–2% | the deep band may be fished by people who never report |
| retention | 10–40% of artefacts on a swept path stay in the net and are noticed (scenario-wide); swept area is 0.05 km²/h | detection per hour |
| depletion | each catch removes the artefact; five years of fishing can strip a heavily trawled cell | reports decline year on year |
| false reports | 0.0001–0.0005 per hour for fleet A, half that for B, none for C. 70% are natural stones; 30% are genuine but later objects (ship losses, ballast, offerings) that say nothing about the drowned landscape | inflates shallow, keen-reporter grounds |
| misplacement | 20% of reports are logged in a neighbouring cell, possibly the next band | |
| fauna | Pleistocene bones on the same taphonomic path; their own density differs by band (0.7–1.4) | a survival/detection control, but not a perfect one |

The surveyor starts with VMS effort per fleet per cell and five years of artefact and bone reports
per cell, per fleet and per year (all unverified).

## What the surveyor can buy

| Action | US$ | Returns |
|---|---|---|
| `seed` (cell, n replicas) | 1,500 + 60 each | after one season, replicas reported by each fleet |
| `core` (cell) | 2,000 | Holocene thickness (±20%) |
| `verify` (cell, n) | 40 per report | of n sampled historic artefact reports in that cell: `genuine` (of the drowned landscape), `later_period`, `false` |
| `observer` (fleet, band, days) | 600/day | 12 h/day aboard that fleet in that band, effort-weighted over its cells: hours per cell, every artefact and bone caught (counted perfectly) |
| `rov` (cell) | 8,000 | surface artefacts seen on a 1 km² transect (buried ones are invisible; 80% detection) |

Budget: US$120,000 per shelf.

## Scoring

The conclusion is an estimate of the band C / band A density ratio *of past occupation* (buried
artefacts included), a 95% interval, and a call: `deep_sparse` (truth below 0.35), `no_deficit`
(truth above 0.7) or `undetermined`.
`survey_score = correct_rate − 4·wrong_rate − mean_cost_usd/200,000`. Doing nothing and calling
everything undetermined scores 0. Also reported: median |ln(estimate/truth)| and interval coverage.

## Sanity check

The baseline (a find-spot map: raw report counts per km², deep vs shallow, call sparse below 0.5)
scores −0.98 on the full set, wrong on 40% of shelves. A rough hand-written design scored
−0.04 on the full set at ~US$45k. It used cores, replica seeding and verification in the most
fished cells, corrected for effort, reporting, burial and false reports, and declined to call when
the deep band could not have produced enough genuine reports. It was wrong on 2% of shelves but
undetermined on 71%, so the benchmark rewards care and has headroom. That design is
deliberately not in the repo.

The literature catalogue behind the claims simulator (see
[../submerged-features-sim/NOTES.md](../submerged-features-sim/NOTES.md)) fits this design: deep
confirmed finds are lone tools or remains, not sites, so a per-km² find rate is the right currency
on a deep shelf.

## Not modelled

Spatial clustering along palaeo-rivers beyond cell scatter, gear types, seasonality, artefact size
and type, dating of finds, legal or social barriers to reporting beyond a fleet's rate, and any
change in effort caused by the survey. Ideas that rest on those can only be tested here through
the actions above.
