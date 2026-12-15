# Submerged-claims simulator: what it is and is not

The submerged-features problem ([../submerged-features.yaml](../submerged-features.yaml)) is seeds-only:
its baseline is the way real disputes are argued, so nothing past the seeds stage can run on it.
This problem makes the part that *can* be computed runnable: **does a protocol reach the right
verdict on a claimed submerged structure, cheaply, without being unfair to the claimant?**
The tests on offer are the ones the seeds run proposed and
[../submerged-features/protocol.md](../submerged-features/protocol.md) pre-registers, plus the two
that actually settled real cases (lab sampling and finds in context).

It is a toy model. Its numbers are rough and chosen only so that each test has the strengths and
blind spots the seeds run and the literature say it has. It says nothing about the Salmedina Shoal features or any
real site.

## Calibration from the literature

A catalogue of 53 drowned sites and claims (36 confirmed, 2 shown natural, 13 contested or
untested, 2 split; compiled 2026-12-15, kept outside the repo) set these choices:

- **What settled real cases.** Every confirmed site rests on artefacts in context plus a date.
  The one robust "shown natural" verdict, Zakynthos, came from petrography, XRD and isotopes on
  samples: the "paving and column bases" were Pliocene methane-seep concretions (Andrews et al.
  2016, *Mar. Petrol. Geol.* 76:16–25, doi:10.1016/j.marpetgeo.2016.05.022). Hence the
  `artefact_search` and `lab_sample` tests, and the `concretion` origin.
- **Real early stone work is low and ambiguous in shape.** The Lake Constance mounds,
  the Alpena–Amberley drive lane and probably the Blinkerwall were all first suspected to be
  natural. The Lake Constance question was settled when radar showed the mounds *resting on*
  postglacial sediment (Perler et al. 2024, doi:10.1007/s10933-024-00322-2). Hence ancient sites
  look built less often than recent works here, and `subbottom` reports what the blocks stand on.
- **Confounders.** Artefacts can lie over natural rock without being a settlement (offerings
  dropped from boats at Khoa Reef; shipping losses), and natural bone beds and driftwood carry
  dates that are not human. `artefact_search` returns such stray finds and stray dates.
- **Not modelled from it:** the low real-world prior for architecture deeper than ~15 m.
  Scenarios here are balanced so that both kinds of error can be measured. A real protocol
  should start from that low prior.

## What is hidden in each scenario (sim.py)

Each block of 16 sites holds 4 ancient, 3 bedrock, 2 each of concretion, boulders, roman and
modern, and 1 corral.

| Origin | What it is | Verdict that is right |
|---|---|---|
| ancient | placed by people before the site drowned | `ancient_built` |
| roman | Roman-era work or ballast pile, ~1.7–2.2 ka | `recent_built` |
| corral | stone tidal fish trap, intertidal, last rebuilt 60–450 yr ago | `recent_built` |
| modern | 20th-century debris or works, 30–80 yr | `recent_built` |
| bedrock | jointed tabular outcrop or beachrock cracked in place | `natural` |
| concretion | authigenic concretions exhumed from their host rock, at 0 or 8 m (Zakynthos type) | `natural` |
| boulders | storm (15–120 yr, still mobile), 1755-tsunami, or older (2–3 ka) boulder field | `natural` |

Depth is intertidal, 8 m or 20 m. The site drowned (entered the marine wear window) 6,500, 8,000
or 9,000 years ago respectively.

Nuisances, drawn per scenario:

| Nuisance | Model | Limitation it stands for (seeds run) |
|---|---|---|
| claimant withholds location | 25%: depth unknown, no footage, field tests cost 3× (every candidate location) | site not pinned down; refusal not recorded |
| unscaled footage | half of cooperating claimants: no `footage_geometry` | evidence unscaled and hand-picked |
| equation bias | boulder-transport thresholds read off by a scenario-wide factor exp(N(−0.2, 0.4)) | Cox et al. 2020: the equations are flawed |
| burial during the sea-level rise | 35% of deep/shallow ancient sites: they did not have to survive breaker-zone passage | burial can shield a site |
| wear rate | local pedestal wear rate log-uniform in the nominal range for the depth | pedestal clock needs calibration |
| sand cover | each image misses an existing feature 8% of the time | non-detection is not absence |
| attached or placed? | the share of blocks a diver reads as bonded to the floor: bedrock 0.3–0.8 (joint-bounded), concretion 0.1–0.6, ancient 0.05–0.4 (cemented by beachrock or carbonate), Roman 0–0.15 | the classic dispute (Yonaguni): attachment alone does not settle it |
| scour and burial history | pedestal heights at the site are scaled by exp(N(0, 0.35)), which local calibration on known-age blocks does not see | the pedestal clock is site-specific |

## The tests (cost; what they return)

| Test | US$ | Returns |
|---|---|---|
| `expert_look` | 500 | `looks_built`: one unblinded expert's call |
| `encrust_c14` | 1,500 | `crust_age_years`: radiocarbon on the crust. Dates marine growth, not placement (wrong event) |
| `records` | 800 | `match` (`corral_concession`, `roman_inventory`, `works_record` or None) and `overlap`. 4% false matches |
| `archive` | 2,500 (×3) | 12 dated images 1946–2023: `control_detect_rate` (share of 10 dated controls visible: the image's detection power), `seen`, `offset_m` vs today, `georef_error_m` |
| `footage_geometry` | 500 | block axes from scaled claimant footage (20% noise); enables `hydro` |
| `survey` | 7,000 (×3) | block axes (5% noise), `contact` (free / interlocked / joint_bounded), `displaced_ids`; enables the field tests |
| `subbottom` | 3,000 (×3) | `past_burial_evidence` (80% sensitive, 10% false alarms); `contact`: `rests_on_sediment` or `continuous_with_bedrock` |
| `hydro` | 3,000 | per-block threshold flow `u_crit_est_m_s` (biased by the scenario's equation bias), and estimated forcing: 50-yr storm, 1755 tsunami, breaker-zone passage |
| `hydro_validate` | 4,000 | `bias_estimate`: the equation bias measured on 12 local blocks of known history (±15%) |
| `pedestal` | 4,000 | `pedestal_mm` per block (None if joint-bounded) = wear rate × years in the wear window ± 10 mm |
| `pedestal_cal` | 5,000 | `wear_rate_mm_per_yr` measured on local blocks of known date (±15%) |
| `bedding` | 2,500 | per block `dip_diff_deg`, `strike_diff_deg` vs adjacent bedrock. Bedrock: both small. Laid slabs: dip often small, strike random. Boulders and concretions: both random |
| `refit` | 3,000 | per displaced block: `matched`, `distance_m` to its gap, `angle_to_wave_approach_deg`, `downslope`. Collapse: near, downslope. Waves: far, along the approach. In place: ~0 |
| `parade` | 6,000 | needs footage. `called_built_rate` from 6 blind raters, the same raters' rates on natural and built local foils, `type_votes`, `claimant_d_prime` |
| `lab_sample` | 5,000 | `mineralogy` (`local_bedrock`, `authigenic_concretion`, `exotic_stone`) and `tool_marks`. Builders used the local stone, so `local_bedrock` does not tell built from natural |
| `artefact_search` | 10,000 (×3) | `diagnostic_artefacts`, `period`, `dated_organic_years`. Found at 45% of ancient sites; stray finds over 25% of natural ones; 10% stray dates |
| `bracket` | 12,000 (×3) | foundation bracketing: `earliest_years`/`latest_years` around emplacement (±15%), or `no_datable_material` (20–40%); bedrock and concretions usually `no_foundation_contact` |

`subbottom`, `pedestal`, `bedding`, `refit`, `lab_sample`, `artefact_search` and `bracket` need a
`survey` first; `hydro` needs a `survey` or `footage_geometry`. A test whose prerequisite is
missing ends the scenario as a failure. Budget: US$60,000 per site. `info()` gives the nominal
ranges for wear rate and equation bias.

## Scoring

`verdict_score = correct_rate − 4·wrong_rate − mean_cost_usd/100,000`. "Undetermined" scores zero.
A wrong refutation of a real ancient site counts exactly as much as a false upholding of a natural
one: the protocol has to be fair both ways. Doing nothing (always undetermined) scores 0.

## Sanity check

The baseline (one unblinded expert look plus a crust date) scores −1.67 on the full set. It never
upholds a non-ancient site, but it refutes every real ancient one, because the crust is young
whatever the age of the structure. A rough hand-written staged protocol scored −0.43 on the full
set at ~US$32k per site. It used records, archive, survey, lab sample, contact, bedding, refit,
validated hydro and calibrated pedestal. It was wrong on 22% of sites, mostly ancient sites wrongly
refuted: sand hid them in two images that should have shown them, or scour made their pedestals
look young. So the benchmark rewards care and has headroom. That design is deliberately not in
the repo.

**A first loop run was discarded.** Before the "attached or placed?" and "scour and burial"
nuisances were added, a diver survey alone separated natural rock from placed blocks perfectly,
because no placed block was ever read as bonded to the floor. The run's winner (0.83) relied on
that and fell to −0.80 once it was fixed. Its coding agent had also read `sim.py` to copy the
model's exact probabilities. The problem now forbids that explicitly.

## Not modelled

Permits and their delays, the sealed-forecast contest on random quadrats (the parade covers the
blind-assessment part), more than one structure per claim, and anything about Atlantis. Ideas
that rest on those can only be tested here through the tests above.

Renamed from `submerged-claims` on 2026-12-15 (the protocol is now the Submerged Feature Assessment
Protocol, applied first to the Salmedina Shoal stone features). Run records under `runs/` are left as
written and still name the old paths and "Atlantica".
