# Submerged Feature Assessment Protocol: Salmedina Shoal stone features

Pre-registration for Steps 0–3 and the verdict rule.

**Status: draft, for agreement with the claimant. Nothing at the site has been measured.**
This is the staged protocol from Part 3 of
[drowned-coasts-research-directions.pdf](../sunken-coastlines/drowned-coasts-research-directions.pdf).
Steps 0–1 come from the seeds run
[runs/20261214-213146-seeds/](runs/20261214-213146-seeds/) (ideas "Archive time-lapse",
6.0, and "Hydrodynamic survival filter", 6.0; full methods and risks in
`artifacts/seed_ideas.json`). Steps 2–3 and the verdict rule come from a full loop run on a
simulated benchmark of 64 claimed sites
([../submerged-features-sim/](../submerged-features-sim/), run
[20261215-145916-loop](../submerged-features-sim/runs/20261215-145916-loop/README.md)), plus one
gate we added afterwards. The simulator was calibrated on a catalogue of 53 real drowned sites
and claims. It is a toy: it shows which rules fail and why, not what the Salmedina blocks are.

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
| The power-weighted likelihood of the wall's record of detections and absences is **>20 times** higher if the wall postdates the earliest absent image than if it predates every image (see below), **or** it moves or rotates between images by more than 3× the georeferencing error | **Refutes P2** for that wall: it is younger than, or has moved since, that image. A moved wall goes to 1b and Step 3 as possibly mobile |
| The wall is **present with stable geometry** in every image with detection probability ≥0.9, back to the earliest | **Favours P2 (necessary condition met)**: the wall is older than the earliest such image. Passes on to 1b and Step 3 |
| The wall's outline overlaps a documented corral, beacon or harbour work by >70% | **P1: anthropogenic, historic**, naming the archive record. P2 refuted for that wall |
| No image reaches 0.9 detection power at the registered depth | **Undetermined: insufficient optical power at depth D.** Goes to Step 3 |

**Expected outcome, stated in advance.** At ~20 m in the turbid Gulf of Cádiz, optical
imagery will probably not reach 0.9; 1a then ends undetermined for the deep version, and its
value is in fixing the target and checking the archives. The intertidal version is where
1a has real power. Presence back to 1945 only rules out a modern origin: it cannot tell
Roman from 11 ka.

**Why not a fixed count of absences.** An earlier draft refuted a wall absent from two
images with detection power ≥0.9. On the simulated benchmark that rule refuted real ancient
sites: sand covers a feature in some years and uncovers it in others, so two absences turn up
by chance across a dozen images. The rule now weighs every image, comparing two accounts:
"the wall predates every image" and "the wall was built after image t", for each t.

- Under "predates", an image with detection probability p gives a detection the likelihood
  (1 − s)·p and an absence s + (1 − s)(1 − p). Here s is the chance of temporary sand cover:
  the share of the frame's controls that drop out between neighbouring images.
- Under "built after t", images up to t must show nothing (likelihood 1 for an absence,
  and a detection there rules this account out). Later images are scored as under
  "predates".

Twenty to one is about 3 nats. An absence between two detections never supports "built
after", so one gap in a run of sightings cannot refute a wall.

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
  looks at the Salmedina result, or the test is void;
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

### Validation, before looking at the Salmedina features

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

## Step 2 — What the blocks are and what they stand on (fieldwork; survey permit, one sample permit)

**What it tests.** P1, and whether the blocks are even candidates for P2. Every test here was
on offer in the simulator, and the rules below are the ones that kept the selected method
from being fooled there. Step 2 starts with a scaled diver survey of the listed blocks. In
the simulator it cost about US$7k, or three times that when the claimant had not fixed the
location and every published location had to be surveyed.

| Test | What it decides | Rule fixed in advance |
|---|---|---|
| Survey: block axes, contact (free, interlocked, joint-bounded), displaced blocks | The block list for every later test | A joint-bounded or "attached" block is **not** evidence of natural rock on its own. In the simulator, placed blocks cemented to the floor read the same way. It counts toward natural only once the sub-bottom profile shows the block continuous with bedrock |
| Sub-bottom profile | What the blocks rest on, and past burial | "Rests on sediment" over postglacial sediment favours placement (the test that settled Lake Constance; Perler et al. 2024). "Continuous with bedrock" favours natural. Evidence of past burial is what the 1b burial objection needs |
| Bedding: dip and strike of each block against the adjacent bedrock | Bedrock cracked in place against laid slabs and boulders | Bedrock: dip and strike both match. Laid slabs: dip often matches, strike is random. Boulders and concretions: both random. Threshold angles are set from the local outcrop before the blocks are measured |
| Refit of each "displaced" block to its gap | P3: collapse against wave transport | Near its gap and downslope: collapse. Far and along the W–SW wave approach: transport. This is the test 1b handed on |
| Lab sample: thin section, XRD, stable isotopes on one or two blocks | Concretion against worked stone | Authigenic carbonate concretions (the Zakynthos case; Andrews et al. 2016) are **natural**. Local bedrock does **not** tell built from natural, because builders used the local stone. Tool marks count only if a blind second analyst finds them |
| Blind identification parade: six raters, the claimed blocks mixed with dated local foils, built and natural | Whether "looks built" carries information at this site | Weak evidence either way. Real early stone works were first called natural (Lake Constance, the Alpena–Amberley drive lane), so a "looks natural" result cannot refute P1. Each rater's call is weighted by their hit rate on the foils |

**Stray finds count for nothing.** Artefacts lying on or between the blocks are not evidence of
P1. On real coasts they come from boats, ballast and offerings over natural rock (Khoa Reef). Only
finds sealed in context under or between the blocks count, at Step 3.

## Step 3 — When were the blocks placed? (fieldwork; excavation permit)

**What it tests.** P2. This is the step the earlier steps cannot replace: archives (1a) and wave
survival (1b) give only necessary conditions, and a Roman work that survived 1755 passes both.
The crust date is **not** a dating line. It dates the marine growth on the block, not its
placement, and in the simulator it refuted every real ancient site.

Three dating lines, bought in this order of cost:

| Line | What it measures | Rule fixed in advance |
|---|---|---|
| Pedestal clock: height of the wear pedestal under each block, divided by a local wear rate | Time the block has sat in the marine wear window | The wear rate is measured on blocks of **known date at this site and depth**. A rate from elsewhere, or an uncalibrated pedestal, is not used. Scour and burial change the clock in ways a calibration on other blocks may not see, so this line can support an age; it alone cannot refute one |
| Artefact search: test pits in sediment sealed against or under the blocks | Diagnostic finds in context, and dated organic material | Diagnostic finds of the claimed period, sealed in context, support P1 and the period. Undiagnostic or unsealed finds and loose organic dates do not (natural bone beds and driftwood carry dates too) |
| Foundation bracket: dates on material sealed directly under a block (maximum age) and on deposits built up against it (minimum age) | When the block was set down | The minimum age is the bound that counts for P2. "No datable material" is undetermined, never a refutation |

## The verdict rule

This is the rule the loop selected, with one gate we added after it. On the simulated benchmark
the combination made **no wrong verdict** on 64 sites. That held under every misspecification
in the stress test, including all of them at once. It answered undetermined on about a quarter
of sites, at about US$34k per site. The baseline it replaced (an unblinded expert look plus a
crust date) refuted every real ancient site.

1. **Every result becomes evidence for or against three accounts: built before the site drowned,
   built since, and natural.** The weights are set before signature, from the published
   performance of each test and the local controls. Calibrations come first: transport
   thresholds count only after the 1b validation and are corrected by its measured bias,
   pedestals only after the local wear-rate calibration, archive absences only by measured
   detection power.
2. **Every result belongs to one family**: surface look (parade, survey shape), deposit context
   (sub-bottom, finds in context), chronometric (archive, pedestal, bracket), mechanical (1b,
   refit) or material (lab sample, bedding).
3. **Commit only to a verdict that survives losing any one family.** The leading account must
   stay ahead by a margin fixed at signature (0.8 nats, about 2.2 to 1, in the simulator) when any
   single family is deleted. Otherwise buy the test with the most expected discrimination per
   dollar. If nothing affordable can change the verdict, it is **undetermined**. In the
   simulator, removing this rule took the score from +0.33 to −0.21: the plain margin committed
   on one strong family that happened to be wrong.
4. **The gate: uphold "built before the site drowned" only on a dating line that measures it.**
   That means a calibrated pedestal clock, diagnostic finds sealed in context, or a foundation
   bracket. Elimination is not enough: no historic record, present in the earliest image, and
   looking built can all hold for a Roman work. Without a dating line, the verdict is
   undetermined. In the simulator this gate removed the selected method's two false
   upholdings (Roman works called ancient) and cost nothing in correct verdicts.
5. **P2 needs more than "built before drowning".** The Salmedina flank at −20 m drowned around
   9–8.5 ka, before local land movement. So a site built before it drowned may still be younger
   than 11 ka. P2 is upheld only if the dating line's lower bound is older than 11 ka. A bound
   between the local drowning age and 11 ka is reported as **"built before drowning; P2
   undetermined"**. A bound younger than the drowning age refutes P2.

**Expected outcome, stated in advance.** If the walls are natural, the likely verdict is
natural from material and bedding evidence at Step 2, as at Zakynthos. If they are a historic
work, it is a records match (1a) or a bracket. If they are early and built, the protocol can
say so only through Step 3. In the simulator, 4 of the 16 truly ancient sites ended
undetermined: no dating line was affordable or none returned datable material. An undetermined
verdict is the protocol working, not failing.

## Summary of what each step can settle

| Proposition | Can be refuted | Can be supported |
|---|---|---|
| P1 made by people | By a historic-work match (1a: human-made but recent), or by material and bedding evidence of natural rock (Step 2), with no family dissenting | By finds sealed in context (Step 3), with Step 2 evidence of placement (resting on sediment, laid bedding). Not by shape alone |
| P2 older than 11 ka | Young or mobile in images (1a); broken up by forcing it must have met (1b); a dating line younger than the local drowning age (Step 3) | Only by a Step 3 dating line whose lower bound is older than 11 ka. Steps 1a and 1b give necessary conditions only |
| P3 violent displacement | By the refit (Step 2): displaced blocks lie near their gaps, downslope | Partly: 1b says which events could move the blocks, the refit says whether they did |
| P4 Atlantis | Not tested | Not tested |

Steps 0–1 cost under about US$11k with no sampling permit, plus 1–2 dive days if the
claimant's footage has no scale. Steps 2–3 need survey, sampling and excavation permits. In
the simulator, the whole protocol averaged about US$34k per site, against a cap of US$60k.

## Still to do before this can be signed

- Confirm Fototeca flights and coverage over Salmedina; list chart sheets.
- Fill the tide cutoff from the Cádiz gauge.
- Choose the local relative sea-level curve and the 1755 inundation model(s), with
  references checked.
- Transcribe the Nandasena et al. (2011) equations from the paper and find published
  density values for local calcarenite and beachrock.
- Set the verdict-rule weights for each test, the bedding angle thresholds and the
  commitment margin from published test performance and local controls, and have both
  sides sign them.
- Find blocks of known date at Salmedina's depths for the pedestal wear-rate calibration, or
  record that the pedestal line is unavailable.
- Fix the local drowning age of each registered depth from the chosen sea-level curve.
- Name the laboratory for the material analyses and the dating methods for the bracket.
- The simulator does not model the low real-world prior for architecture deeper than ~15 m.
  Decide whether the verdict rule starts from that prior or from even odds, and say so.

## References (checked against Crossref, 2026-12-14; the two added on 2026-12-15 checked that day)

- Andrews, J.E., Stamatakis, M.G., Marca-Bell, A., Stewart, C. & Millar, I.L. (2016). Exhumed
  hydrocarbon-seep authigenic carbonates from Zakynthos Island (Greece): concretions not
  archaeological remains. *Marine and Petroleum Geology* 76:16–25.
  doi:10.1016/j.marpetgeo.2016.05.022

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
- Perler, J. et al. (2024). Postglacial evolution of the Lake Constance shelf and its relation
  to a 10-km long chain of submerged Neolithic mounds. *Journal of Paleolimnology* 72:221–239.
  doi:10.1007/s10933-024-00322-2
