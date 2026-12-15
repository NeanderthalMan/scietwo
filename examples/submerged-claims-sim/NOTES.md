# Submerged-claims simulator: what it is and is not

The submerged-claims problem ([../submerged-claims.yaml](../submerged-claims.yaml)) is seeds-only:
its baseline is the way real disputes are argued, so nothing past the seeds stage can run on it.
This problem makes the part that *can* be computed runnable: **does a protocol reach the right
verdict on a claimed submerged structure, cheaply, without being unfair to the claimant?**
The tests on offer are the ones the seeds run proposed and
[../submerged-claims/protocol.md](../submerged-claims/protocol.md) pre-registers.

It is a toy model. Its numbers are rough and chosen only so that each test has the strengths and
blind spots the seeds run argued it has. It says nothing about Atlantica or any real site.

## What is hidden in each scenario (sim.py)

| Origin | Share | What it is | Verdict that is right |
|---|---|---|---|
| ancient | 1/4 | placed by people before the site drowned | `ancient_built` |
| roman | 1/8 | Roman-era work or ballast pile, ~1.7–2.2 ka | `recent_built` |
| corral | 1/8 | stone tidal fish trap, intertidal, last rebuilt 60–450 yr ago | `recent_built` |
| modern | 1/8 | 20th-century debris or works, 30–80 yr | `recent_built` |
| bedrock | 1/4 | jointed tabular outcrop or beachrock cracked in place | `natural` |
| boulders | 1/8 | storm (15–120 yr, still mobile), 1755-tsunami, or older (2–3 ka) boulder field | `natural` |

Depth is intertidal, 8 m or 20 m (corrals are always intertidal). The site drowned (entered the
marine wear window) 6,500, 8,000 or 9,000 years ago respectively.

Nuisances, drawn per scenario:

| Nuisance | Model | Limitation it stands for (seeds run) |
|---|---|---|
| claimant withholds location | 25%: depth unknown, no footage, field tests cost 3x (every candidate location) | site not pinned down; refusal not recorded |
| unscaled footage | half of cooperating claimants: no `footage_geometry` | evidence unscaled and hand-picked |
| equation bias | boulder-transport thresholds read off by a scenario-wide factor exp(N(−0.2, 0.4)) | Cox et al. 2020: the equations are flawed |
| burial during the sea-level rise | 35% of deep/shallow ancient sites: they did not have to survive breaker-zone passage | burial can shield a site |
| wear rate | local pedestal wear rate log-uniform in the nominal range for the depth | pedestal clock needs calibration |
| sand cover | each image misses an existing feature 8% of the time | non-detection is not absence |

## The tests (cost; what they return)

| Test | US$ | Returns |
|---|---|---|
| `expert_look` | 500 | `looks_built`: one unblinded expert's call (natural bedrock looks built 60% of the time) |
| `encrust_c14` | 1,500 | `crust_age_years`: radiocarbon on the crust. Dates marine growth, not placement (wrong event) |
| `records` | 800 | `match` (`corral_concession`, `roman_inventory`, `works_record` or None) and `overlap`. 4% false matches |
| `archive` | 2,500 (×3) | 12 dated images 1946–2023: `control_detect_rate` (share of 10 dated controls visible: the image's detection power), `seen`, `offset_m` vs today, `georef_error_m` |
| `footage_geometry` | 500 | block axes from scaled claimant footage (20% noise); enables `hydro` |
| `survey` | 7,000 (×3) | block axes (5% noise), `contact` (free / interlocked / joint_bounded), `displaced_ids`; enables the field tests |
| `subbottom` | 3,000 (×3) | `past_burial_evidence` (80% sensitive, 10% false alarms) |
| `hydro` | 3,000 | per-block threshold flow `u_crit_est_m_s` (biased by the scenario's equation bias), and estimated forcing: 50-yr storm, 1755 tsunami, breaker-zone passage |
| `hydro_validate` | 4,000 | `bias_estimate`: the equation bias measured on 12 local blocks of known history (±15%) |
| `pedestal` | 4,000 | `pedestal_mm` per block (None if joint-bounded) = wear rate × years in the wear window ± 10 mm |
| `pedestal_cal` | 5,000 | `wear_rate_mm_per_yr` measured on local blocks of known date (±15%) |
| `bedding` | 2,500 | per block `dip_diff_deg`, `strike_diff_deg` vs adjacent bedrock. Bedrock: both small. Laid slabs: dip often small, strike random. Boulders: both random |
| `refit` | 3,000 | per displaced block: `matched`, `distance_m` to its gap, `angle_to_wave_approach_deg`, `downslope`. Collapse: near, downslope. Waves: far, along the approach. In place: ~0 |
| `parade` | 6,000 | needs footage. `called_built_rate` from 6 blind raters, the same raters' rates on natural and built local foils, `type_votes`, `claimant_d_prime` |
| `bracket` | 12,000 (×3) | foundation bracketing: `earliest_years`/`latest_years` around emplacement (±15%), or `no_datable_material` (20–40%); bedrock usually `no_foundation_contact` |

`subbottom`, `pedestal`, `bedding`, `refit` and `bracket` need a `survey` first; `hydro` needs a
`survey` or `footage_geometry`. A test whose prerequisite is missing ends the scenario as a failure.
Budget: US$60,000 per site. `info()` gives the nominal ranges for wear rate and equation bias.

## Scoring

`verdict_score = correct_rate − 4·wrong_rate − mean_cost_usd/100,000`. "Undetermined" scores zero.
A wrong refutation of a real ancient site counts exactly as much as a false upholding of a natural
one: the protocol has to be fair both ways. Doing nothing (always undetermined) scores 0.

## Sanity check

The baseline (one unblinded expert look plus a crust date) scores −1.52 on the full set. It never
upholds a non-ancient site, but it refutes every real ancient one, because the crust is young
whatever the age of the structure. A rough hand-written staged protocol (records, archive, survey,
bedding, refit, validated hydro, calibrated pedestal) scored about +0.05 on the full set at
~US$29k per site. It still wrongly refuted about a third of the ancient sites, mostly intertidal
ones where sand hid the feature in two images that should have shown it. So the benchmark
rewards care and has headroom. That design is deliberately not in the repo.

## Not modelled

Tool marks, petrography, permits and their delays, the sealed-forecast contest on random quadrats
(the parade covers the blind-assessment part), more than one structure per claim, and anything
about Atlantis. Ideas that rest on those can only be tested here through the tests above.
