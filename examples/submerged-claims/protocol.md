# Atlantica: pre-registration for Steps 0 and 1

**Status: draft, for agreement with the claimant. Nothing here has been measured.**
This is the first concrete piece of the staged protocol in Part 3 of
[drowned-coasts-research-directions.pdf](../sunken-coastlines/drowned-coasts-research-directions.pdf),
assembled from the seeds run
[runs/20261214-213146-seeds/](runs/20261214-213146-seeds/) (ideas "Archive time-lapse",
6.0, and "Hydrodynamic survival filter", 6.0; full methods and risks in
`artifacts/seed_ideas.json`). Steps 2 (blind evidence) and 3 (fieldwork) are not drafted yet.

Its aim is a test the claim can win. Every row below fixes, before any data is looked at,
the result that favours the claim, the result that refutes it, and when the answer is
"undetermined". An undetermined result never counts against the claim.

## The claim, as tested

From press reports only (sources in [NOTES.md](NOTES.md)); no peer-reviewed account or
independent survey exists. Michael Donnellan, in the documentary *Atlantica* (Ingenio
Films with Merlin Burrows), reports stone "walls" in a concentric arrangement on the
Salmedina shoal off Cádiz. One wall is described as damaged, two as displaced. They are
presented as possibly over 11,000 years old and linked to Plato's Atlantis. Reports
disagree on depth (about 20 m, or exposed at low tide) and position (Salmedina, or "two
miles off Cádiz").

**Sea level, stated once so no step relies on it wrongly.** Global sea level rose about
15 m per thousand years from 11.4 to 8.2 ka (Lambeck et al. 2014). At 11 ka it stood
roughly 50–60 m below present and passed −20 m around 9–8.5 ka, before local land
movement. So a structure now at −20 m stood on dry land at 11 ka and drowned around
9–8.5 ka. An intertidal one was dry until sea level neared today's (~7–6 ka) and has sat
in the surf zone ever since. Depth neither supports nor refutes the age.

## Step 0 — Commitment (cost: nothing but time)

### 0.1 What the claimant deposits

One archive, hashed (SHA-256) and timestamped before any analysis. Either an embargoed
Zenodo/OSF deposit or an OpenTimestamps proof of the hash will do; the claimant picks.

| Item | Form |
|---|---|
| Site position | GNSS coordinates (ETRS89) of each wall's ends and corners, with the receiver and its stated accuracy |
| Footprint | A polygon per wall, traced on the current PNOA orthophoto, as GeoJSON |
| Depth | Depth of each wall's base, referred to the Cádiz tide-gauge datum, with date and time of measurement. If both the ~20 m and the intertidal versions are meant, they are registered as two separate sites |
| The structure | A list of blocks by ID: "in place", "damaged" or "displaced". Only listed blocks are tested |
| Raw archive | A hash manifest of all dive video, stills and survey files, whether or not they are released now |
| Signature | The decision tables below, signed unchanged or with amendments both sides sign |

### 0.2 The claim, split into propositions

Each proposition gets its own verdict. One failing does not fail the others.

| ID | Proposition | Decidable here? |
|---|---|---|
| P1 | The walls were made by people | Partly (Step 1 can show a historic human origin; Steps 2–3 do the rest) |
| P2 | The present arrangement was set up more than 11,000 years ago | Yes, in part: Step 1 can refute it or keep it open, not confirm it |
| P3 | The "damaged" and "displaced" blocks were moved by a violent event | Partly (1b gives which events could have moved them; Step 3 refit decides how) |
| P4 | The site is Plato's Atlantis | **No.** Recorded as outside what any physical test can decide. Not tested, not scored |

### 0.3 If the claimant declines

The protocol still runs, on every location named in the published accounts: the
Salmedina intertidal crest, the Salmedina flank at ~20 m, and a ring two miles off Cádiz.
The analysts trace candidate features themselves and deposit them the same way. The
verdict is recorded as **"undetermined: not located by claimant"**, with whatever the
candidate locations showed. It is never recorded as a refutation. A later "wrong spot"
objection cannot void the result for any location that was in the published accounts.

### 0.4 Who does what

- Two analysts for each test, blind to each other's results; agreement reported
  (Cohen's kappa for detections, intraclass correlation for measurements).
- The claimant may name one of the analysts and may observe every step.
- All data, code and the filled decision tables are published, whatever the result.

## Step 1a — Archive time-lapse (budget: US$3k cap)

**What it tests.** Whether each listed wall is visible, and unchanged, in every dated
image able to show it. A feature missing from an image proven able to show a similar
feature must be younger than that image, or must have moved since. This bears on P2
directly, and on P1 when a feature matches a documented historic work.

### Inputs

| Source | Epochs | Status |
|---|---|---|
| IGN/CNIG Fototeca: "vuelo americano" Serie A | 1945–46 | Series confirmed; coverage of Salmedina to check |
| IGN/CNIG Fototeca: "vuelo americano" Serie B | 1956–57 | Series confirmed; coverage to check |
| IGN/CNIG Fototeca: later national flights (Interministerial, Nacional) | 1970s–80s | **To confirm**: names, dates and coverage in the Fototeca catalogue |
| PNOA orthophotos | 2004 onward, every 2–3 years | Standard national product |
| Landsat 5/7/8/9 | 1984 onward | Frames within ±1 h of low water only |
| Sentinel-2 | 2015 onward | Frames within ±1 h of low water only; also used for satellite-derived bathymetry |
| Charts of the Salmedina hazard | Tofiño (1789), 19th-c. Spanish and British Admiralty surveys, current IHM charts | Chart list **to compile**; charts show the shoal and documented works, not walls |
| Archaeological and works records | IAPH underwater archaeological map of Andalusia; corral-de-pesca concessions; beacon and harbour works records | **To request** |
| Tides at image time | Puertos del Estado REDMAR, Cádiz gauge (Punta de San Felipe), and Bonanza; REDMAR runs from 1992 | For earlier flights: tidal prediction for the flight date and time, with its error stated |

Image selection is by rule, not by eye. An image is used only if (i) its date is known to the
day, (ii) the predicted tide at that time is below a level fixed here, and (iii) it can be
georeferenced to within a stated error against fixed ground control (the Salmedina beacon
base, harbour structures, rock outcrops on land). The tide cutoff is set at
**[mean low water springs, from the Cádiz gauge; value to be filled before signature]**.

### Detection power, measured not assumed

For each image, a blind analyst marks whether known structures of documented date in the
same frame are visible: corrales de pesca at Rota and Chipiona, dated breakwater segments,
the beacon base. The controls must be of similar width, relief and water depth to the
claimed walls. A logistic model gives each image a detection probability for a feature of
the claimed wall's width and depth below water at the image's tide.

### Decision table

| Result | Verdict on P2 (and P1 where stated) |
|---|---|
| A listed wall is **absent** in ≥2 independent images where its detection probability is ≥0.9, **or** moves or rotates between images by more than 3× the georeferencing error | **Refutes P2** for that wall: it is younger than, or has moved since, that image. A moved wall goes to 1b and Step 3 as possibly mobile |
| The wall is **present with stable geometry** in every image with detection probability ≥0.9, back to the earliest | **Favours P2 (necessary condition met)**: the wall is older than the earliest such image. Passes on to 1b and Step 3 |
| The wall's outline overlaps a documented corral, beacon or harbour work by >70% | **P1: anthropogenic, historic**, naming the archive record. P2 refuted for that wall |
| No image reaches 0.9 detection power at the registered depth | **Undetermined: insufficient optical power at depth D.** Goes to Step 3 |

**Expected outcome, stated in advance.** At ~20 m in the turbid Gulf of Cádiz, optical
imagery will probably not reach 0.9; 1a then ends undetermined for the deep version, and its
value is in fixing the target and checking the archives. The intertidal version is where
1a has real power. Presence back to 1945 only rules out a modern origin: it cannot tell
Roman from 11 ka.

Two non-detections are required, not one, because sand can bury a feature and uncover it
again. The controls' own visibility in the same frame checks for that.

## Step 1b — Could the arrangement have survived? (budget: US$8k cap, no sampling)

**What it tests.** For each listed block, the flow velocity needed to move it, against the
flows its claimed age forces it to have survived. A dry-laid arrangement cannot be older
than the last event strong enough to break it up. This dates the arrangement, not the stone.
It is a **necessary** condition only: passing does not confirm an 11 ka age.

### A known weakness, built into the design

The standard boulder-transport equations (Nott 2003; Nandasena et al. 2011) are disputed.
A systematic review (Cox et al. 2020) argues they are flawed and that storm-moved boulders
are often misread as tsunami-moved. Kain et al. (2012) also dispute Nandasena's revision.
So this test is used only in the direction where that weakness costs the claim nothing:

- every coefficient (drag, lift, friction, interlocking, density) is taken at the value
  **most favourable to the blocks staying put**, within the range the literature and the
  photogrammetry allow, and the claimant may pick within that range;
- the model must pass a validation on local blocks of known age (below) **before** anyone
  looks at the Atlantica result, or the test is void;
- "refutes" requires the forcing to exceed the threshold by a margin fixed here
  (a factor of **2** in velocity, about the stated uncertainty of the equations).

### Inputs

| Input | Source |
|---|---|
| Block axes a, b, c; contact type (free, interlocked, cemented, joint-bounded); setting | Scaled photogrammetry of the listed blocks: claimant footage if it carries scale bars, otherwise 1–2 dive days |
| Density | Schmidt hammer on each block, against published values for Cádiz calcarenite and beachrock (**reference values to find**) |
| Thresholds | Nandasena et al. (2011) equations for sliding, overturning and lifting, submerged and joint-bounded cases. **The exact forms must be transcribed from the paper and checked by both analysts before signature**; they are not reproduced here from memory |
| Forcing (a): breaker-zone passage during the sea-level rise | Depth-limited breaking, H ≈ 0.78 d, for water 0–5 m above the site; wave periods from the present Gulf of Cádiz climate (Puertos del Estado deep-water buoy and SIMAR hindcast; **station to name**). Timing from Lambeck et al. (2014) plus a local relative sea-level curve (**to choose**, with its tectonic correction) |
| Forcing (b): the 1755 tsunami | Flow depths and speeds at the site from published inundation models for the Bay of Cádiz. **Which model(s) is fixed at signature; candidates still to be listed and checked** |
| Forcing (c): present storms | Near-bed orbital velocity for the 1-in-50-year storm at the site depth, linear wave theory: u_b = πH / (T sinh kh) |

### Validation, before looking at Atlantica

The same pipeline runs on local blocks whose history is known: Roman harbour blocks or
stone anchors still in place, corral walls of documented date, and boulders known to have
been moved in 1755. The model is **void** if it predicts that a known survivor should have
moved, or that a known 1755 boulder should not have. A void model ends 1b as undetermined.

### Decision table (per proposition, over the listed "in place" blocks)

| Result | Verdict |
|---|---|
| >50% of "in place" blocks would move under the **1755** forcing (P > 0.95, factor-2 margin) and no burial check shows they were covered at the time | **Refutes P2**, and any age before 1755 for the present arrangement |
| As above, under the **breaker-zone** forcing | **Refutes P2** (the arrangement cannot predate the transgression at this site) |
| >80% of "in place" blocks survive all three forcings with P > 0.95 | **Consistent with P2 (necessary condition met)**: passes on to Step 3 dating |
| Anything else | **Undetermined**, stating the fraction of blocks and the largest source of uncertainty |
| Any block is joint-bounded or attached to bedrock | Not a mobile block: reported as **bedrock-attached** and passed to the Step 3 bedding test (bears on P1) |

**Burial.** A claim that the walls were buried through the transgression, and so escaped
the breaker zone, is admissible only if it is registered at Step 0 and checked by probe or
sub-bottom profile. It cannot be raised after the results are seen.

**Displaced blocks (P3).** If the "displaced" blocks are the ones below threshold, their
offsets point along the storm or tsunami approach (W–SW) and they are imbricated, that
favours natural transport. If they lie within one wall-height of their gap, fall downslope
regardless of wave direction, and the blocks still in the wall are above threshold, that
favours collapse. Step 3's digital refit decides between them; 1b only says which events
were strong enough.

**Expected power, stated in advance.** For an intertidal site, the test is strong: the
arrangement must have survived ~6–7 ka in the surf zone plus 1755. At ~20 m, present storms
and 1755 flows near the bed are weaker, and breaker-zone passage (~9–8.5 ka, if local motion
is small) carries most of the weight, so the local sea-level curve matters most.

## Summary of what Steps 0–1 can and cannot settle

| Proposition | Can be refuted at Step 1 | Can be supported at Step 1 |
|---|---|---|
| P1 made by people | Only by matching a historic work (which makes it human-made but recent) | No; goes to Step 2 (blind parade) and Step 3 (bedding) |
| P2 older than 11 ka | Yes: young or mobile in images (1a), or broken up by forcing it must have met (1b) | Only as "necessary condition met" |
| P3 violent displacement | No | Partly: which events could have moved the blocks |
| P4 Atlantis | Not tested | Not tested |

Total for Steps 0–1: under about US$11k and no sampling permit, plus 1–2 dive days only
if the claimant's footage has no scale.

## Still to do before this can be signed

- Confirm Fototeca flights and coverage over Salmedina; list chart sheets.
- Fill the tide cutoff from the Cádiz gauge.
- Choose the local relative sea-level curve and the 1755 inundation model(s), with
  references checked.
- Transcribe the Nandasena et al. (2011) equations from the paper and find published
  density values for local calcarenite and beachrock.
- Draft Step 2 (identification parade; sealed rival forecasts) and Step 3 (pedestal clock,
  bedding, refit, foundation bracketing).

## References (checked against Crossref, 2026-12-14)

- Cox, R. et al. (2020). Systematic review shows that work done by storm waves can be
  misinterpreted as tsunami-related because commonly used hydrodynamic equations are flawed.
  *Frontiers in Marine Science* 7. doi:10.3389/fmars.2020.00004
- Engel, M. & May, S.M. (2012). Bonaire's boulder fields revisited: evidence for Holocene
  tsunami impact on the Leeward Antilles. *Quaternary Science Reviews* 54:126–141.
  doi:10.1016/j.quascirev.2011.12.011
- Gutscher, M.-A. (2005). Destruction of Atlantis by a great earthquake and tsunami? A
  geological analysis of the Spartel Bank hypothesis. *Geology* 33(8):685–688.
  doi:10.1130/G21597AR.1
- Kain, Gomez & Moghaddam (2012). Comment on Nandasena et al. (2011).
  *Marine Geology* 319–322:75–76. doi:10.1016/j.margeo.2011.08.008
- Kekecs, Z. et al. (2023). Raising the value of research studies in psychological science
  by increasing the credibility of research reports: the Transparent Psi Project. *Royal
  Society Open Science* 10. doi:10.1098/rsos.191375 (see its correction,
  doi:10.1098/rsos.231080). The model for a protocol agreed by proponents and sceptics.
- Lambeck, K. et al. (2014). Sea level and global ice volumes from the Last Glacial Maximum
  to the Holocene. *PNAS* 111(43):15296–15303. doi:10.1073/pnas.1411762111
- Nandasena, N.A.K., Paris, R. & Tanaka, N. (2011). Reassessment of hydrodynamic
  equations: minimum flow velocity to initiate boulder transport by high energy events
  (storms, tsunamis). *Marine Geology* 281:70–84. doi:10.1016/j.margeo.2011.02.005
- Nott, J. (2003). Waves, coastal boulder deposits and the importance of the pre-transport
  setting. *Earth and Planetary Science Letters* 210:269–276.
  doi:10.1016/S0012-821X(03)00104-3
