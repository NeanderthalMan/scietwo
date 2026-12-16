# Submerged Feature Assessment Protocol: Salmedina Shoal stone features

Pre-registration for Steps 0–3 and the verdict rule.

**Status: draft 2, for agreement with the claimant. Nothing at the site has been measured.**
Draft 2 follows a review of draft 1 and folds in the statistics amendments A1–A9 from
[statistics.md](statistics.md). What changed, and why, is listed
[at the end](#changes-from-draft-1). Two choices in it are still the author's to confirm and are
marked **[author decision]**.

This is the staged protocol from Part 3 of
[drowned-coasts-research-directions.pdf](https://github.com/NeanderthalMan/sunken-coastlines/blob/main/sunken-coastlines/drowned-coasts-research-directions.pdf).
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
the result that favours the claim, the result that counts against it, and when the answer is
"undetermined". An undetermined result never counts against the claim.

## The claim, as tested

From press reports only (sources in [NOTES.md](NOTES.md)); no peer-reviewed account or
independent survey exists. Michael Donnellan, in the documentary *Atlantica* (Ingenio
Films with Merlin Burrows), reports stone "walls" in a concentric arrangement on the
Salmedina shoal off Cádiz. One wall is described as damaged, two as displaced. They are
presented as possibly over 11,000 years old and linked to Plato's Atlantis. Reports
disagree on depth (about 20 m, or exposed at low tide) and position (Salmedina, or "two
miles off Cádiz").

**Ages.** Every age here is in calendar years before present. "11 ka" means 11,000 cal BP.
Radiocarbon dates are calibrated with the current IntCal or Marine curve, and the local marine
reservoir correction is stated with its source.

**Sea level, stated once so no step relies on it wrongly.** Global sea level rose about
15 m per thousand years from 11.4 to 8.2 ka (Lambeck et al. 2014). At 11 ka it stood
roughly 50–60 m below present and passed −20 m around 9–8.5 ka, before local land
movement. So a structure now at −20 m stood on dry land at 11 ka and drowned around
9–8.5 ka. An intertidal one was dry until sea level neared today's (~7–6 ka) and has sat
in the surf zone ever since. Depth neither supports nor refutes the age.

## What this protocol can decide, and what it cannot

Stated first, so that nobody signs expecting more.

- **It can show the walls are natural, or a historic work.** These are the verdicts the
  evidence reaches most easily, as at Zakynthos.
- **It can show the walls were built before the site drowned** (before about 9–8.5 ka at
  −20 m, about 7–6 ka if intertidal). That would already be a major result.
- **It will rarely be able to show "more than 11,000 years".** A site that was dry land until
  9 ka holds few deposits that formed against the blocks before then, and the sea reworked most
  of what there was. Two of the dating lines in Step 3 cannot exceed the drowning age by
  construction. Only one line, luminescence dating of the moment a block was set down, can reach
  11 ka, and it is unproven here. So the likeliest outcome for a wall that really is that old is
  **"built before drowning; P2 undetermined"**. That is not a refutation.
- **It cannot decide Atlantis.** See P4.

## How results become verdicts

Draft 1 had two systems that could disagree: step tables that said "refutes P2" on one result,
and a verdict rule that forbids committing on one family of evidence. Draft 2 has one.

- **Each step produces findings.** A finding is a fixed, pre-registered piece of evidence for or
  against an account: "counts against P2", "favours P2", "undetermined".
- **Only [the verdict rule](#the-verdict-rule) issues a verdict.** It commits only when the
  leading account survives the loss of any one family of evidence.
- **A claim can still end at Step 1**, when two families agree and none dissents. Example: the
  works records name a breakwater at the registered position (documentary), and the images show
  nothing there before its construction date (chronometric).

## Step 0 — Commitment (cost: nothing but time)

### 0.1 What the claimant deposits

One archive, hashed (SHA-256) and timestamped before any analysis. Either an embargoed
Zenodo/OSF deposit or an OpenTimestamps proof of the hash will do; the claimant picks.

| Item | Form |
|---|---|
| Site position | GNSS coordinates (ETRS89) of each wall's ends and corners, with the receiver and its stated accuracy |
| Footprint | A polygon per wall, traced on the current PNOA orthophoto, as GeoJSON |
| Depth | Depth of each wall's base and crest, referred to the Cádiz tide-gauge datum, with date and time of measurement. If both the ~20 m and the intertidal versions are meant, they are registered as two separate sites |
| The structure | A list of blocks by ID: "in place", "damaged" or "displaced". Only listed blocks are tested |
| Raw archive | A hash manifest of all dive video, stills and survey files, whether or not they are released now |
| Signature | The decision tables below, signed unchanged or with amendments both sides sign |

### 0.2 The claim, split into propositions

Each proposition gets its own verdict, **per registered wall**. One failing does not fail the
others. A statement about the site as a whole ("the walls are younger than X") needs a majority
of the registered walls. One wall's verdict is reported as that wall's only. With five walls and
two refuting routes each, a 1% error per route is a 10% chance that some wall is wrongly
counted against ([statistics.md](statistics.md) §6).

| ID | Proposition | Decidable here? |
|---|---|---|
| P1 | The walls were made by people | Yes: natural, historic work, or built before drowning |
| P2 | The present arrangement was set up more than 11,000 years ago | Can be refuted. Can be upheld only by the luminescence line in Step 3, if that line proves usable |
| P3 | The "damaged" and "displaced" blocks were moved by a violent event | Partly (1b gives which events could have moved them; the Step 2 refit decides how) |
| P4 | The site is Plato's Atlantis | **No.** Recorded as outside what any physical test can decide. Not tested, not scored |

### 0.3 If the claimant declines

The protocol still runs, on every location named in the published accounts: the
Salmedina intertidal crest, the Salmedina flank at ~20 m, and a ring two miles off Cádiz.
The analysts trace candidate features themselves and deposit them the same way. The
verdict is recorded as **"undetermined: not located by claimant"**, with whatever the
candidate locations showed. It is never recorded as a refutation. A later "wrong spot"
objection cannot void the result for any location that was in the published accounts.

### 0.4 Who does what

- **Two analysts for each test, blind to each other's results.** Agreement is reported as Cohen's
  kappa for detections and an intraclass correlation for measurements. The bars are
  kappa ≥ 0.6 and ICC ≥ 0.75 as one-sided 95% lower bounds, on at least 25 jointly scored
  detections and 13 jointly measured blocks ([statistics.md](statistics.md) §7). If a bar is
  missed, a third analyst re-scores. If it is still missed, that line is undetermined.
- **The claimant may name one of the analysts** and may observe every step.
- **One adjudicator, named at signature and accepted by both sides.** The adjudicator holds the
  deposit, rules on whether a departure from this document is allowed, and keeps a dated log of
  every departure. The log is published with the results.
- **Funding is declared at signature**: who pays for each step, and that payment does not depend
  on the result.
- **Permits.** All fieldwork in Steps 2–3 runs under authorisation from the competent heritage
  authority (**to confirm**: the Junta de Andalucía, through its Centro de Arqueología
  Subacuática), within Spanish heritage law and the UNESCO 2001 Convention. The protocol names
  who applies. No sampling without the permit.
- **Publication.** All data, code and the filled decision tables are published, whatever the
  result, with one exception: precise positions. They go to the heritage authority and are
  published only at a precision that authority approves, because a site that turns out real
  must not be exposed to looting.

## Step 1a — Archive time-lapse (budget: US$3k cap)

**What it tests.** Whether each listed wall is visible, and unchanged, in every dated
image able to show it. A feature missing from images proven able to show a similar
feature is either younger than those images, has moved since, or was under sand. This bears
on P2 directly, and on P1 when a feature matches a documented historic work.

### Inputs

| Source | Epochs | Status |
|---|---|---|
| IGN/CNIG Fototeca: "vuelo americano" Serie A | 1945–46 | Series confirmed; coverage of Salmedina to check |
| IGN/CNIG Fototeca: "vuelo americano" Serie B | 1956–57 | Series confirmed; coverage to check |
| IGN/CNIG Fototeca: later national flights (Interministerial, Nacional) | 1970s–80s | **To confirm**: names, dates and coverage in the Fototeca catalogue |
| PNOA orthophotos | 2004 onward, every 2–3 years | Standard national product. Mosaics mix flight dates, so the date is taken per frame from the flight metadata |
| Landsat 5/7/8/9 | 1984 onward | Used only where the controls show they can resolve a feature of the wall's width; at 30 m pixels that is unlikely |
| Sentinel-2 | 2015 onward | As Landsat (10 m pixels); also used for satellite-derived bathymetry |
| Charts of the Salmedina hazard | Tofiño (1789), 19th-c. Spanish and British Admiralty surveys, current IHM charts | Chart list **to compile**; charts show the shoal and documented works, not walls |
| Archaeological and works records | IAPH underwater archaeological map of Andalusia; corral-de-pesca concessions; beacon and harbour works records | **To request** |
| Tides at image time | Puertos del Estado REDMAR, Cádiz gauge (Punta de San Felipe), and Bonanza; REDMAR runs from 1992 | For earlier flights: tidal prediction for the flight date and time, with its error carried into the detection probability |

**Image selection is by rule, not by eye.** An image is used if (i) its date is known to the
day and (ii) it can be georeferenced to within a stated error against fixed ground control (the
Salmedina beacon base, harbour structures, rock outcrops on land).

**There is no tide cutoff.** Draft 1 used only images taken below mean low water springs. The
water is that low for a few percent of the time, so the rule would have discarded nearly every
archive flight, including the two oldest, which matter most. The tide now enters through the
detection model: each image's detection probability is computed for the water depth over the
wall's crest at the moment of exposure. An image taken at high water simply has low power.
(**To check** before signature: how often each source falls near low water. Satellites that
pass at a fixed time of day may never see a spring low tide at Cádiz.)

### Detection power and false detections, measured not assumed

- **Controls.** In each image, a blind analyst marks whether known structures of documented
  date are visible: corrales de pesca at Rota and Chipiona, dated breakwater segments, the
  beacon base. Controls must be of similar width, relief and water depth to the claimed walls.
- **Detection probability p.** A logistic model of detection against width, water depth and
  image type, with controls pooled across images of the same flight or season. "p ≥ 0.9" below
  means the model's **lower 95% bound**, not its point estimate. A single frame cannot support
  that on its own: it would need 29 controls, all seen ([statistics.md](statistics.md) §3).
- **Blinding.** The analyst sees the images in random order with dates hidden, and marks
  polygons without knowing which are claimed.
- **False detections f.** Each claimed polygon is mixed with decoy polygons, drawn on the same
  shoal at matched depth where the newest high-resolution image shows no linear feature. At
  least as many decoys as claimed walls (number **to fix**). The share of decoys marked
  "feature present" is the false-detection rate f. Draft 1 assumed f = 0, so one misread rock
  ledge in the 1946 frame would have made a wall impossible to refute.
- **Sand cover s, and how long it lasts.** From the controls on the shoal: the share of time a
  control is hidden, and how long a hidden control stays hidden, in **years**. The 1946 and
  1957 flights are eleven years apart and the recent ones three, so persistence is modelled in
  time, not per image.

### The comparison

Two accounts are compared for each wall: "the wall predates every image" and "the wall was built
after image t", for each t.

- **Under "predates"**, the wall is, at each image, either under sand or exposed, and moves
  between the two as the controls do. Exposed, it is detected with probability p. Under sand, it
  is "detected" only by a false detection, f.
- **Under "built after t"**, images up to t can show only false detections. Later images are
  scored as under "predates".

The finding is the likelihood ratio between the best "built after t" and "predates".

### Decision table

| Result | Finding |
|---|---|
| Likelihood ratio **above 100 to 1** for "built after t" **[author decision: 100 or 20]**, **or** the wall moves or rotates between images by more than 3× the georeferencing error | **Counts against P2** for that wall: it is younger than, or has moved since, that image. A moved wall goes to 1b and the Step 2 refit as possibly mobile |
| The wall is **present with stable geometry** in every image with p ≥ 0.9, back to the earliest | **Favours P2 (necessary condition met)**: the wall is older than the earliest such image. Passes on to 1b and Step 3 |
| The wall's outline overlaps a documented corral, beacon or harbour work by >70% | **P1: anthropogenic, historic**, naming the archive record (documentary family). Counts against P2 for that wall |
| No image reaches p ≥ 0.9 at the registered depth | **Undetermined: insufficient optical power at depth D.** Goes to 1c and Step 3 |

**What the bar costs, either way** ([analysis/draft2_checks.py](analysis/draft2_checks.py),
100,000 simulated intertidal walls per case, twelve images 1946–2023, sand cover from 8% lasting a
year to 25% lasting thirty years; the numbers are illustrative):

| Rule | Truly old wall wrongly counted against | Wall built in 1965 caught | Wall built in 2000 caught |
|---|---|---|---|
| Draft 1 (20 to 1, images independent, f = 0) | 2.5–10.7% | 29–73% | 93–96% |
| Draft 2's model at 20 to 1 (sand cover persistent in time, f measured) | 2.6–10.0% | 27–74% | 93–98% |
| Draft 2 as drafted: the same model at 100 to 1 | 0.5–1.8% | 4–14% | 90–94%; 12% if sand cover lasts thirty years |

It is the bar that protects a real wall. The better sand model alone does not: at 20 to 1 it
errs as often as draft 1. The price of 100 to 1 is most of the power against a work built
between the 1957 flight and the 1970s, because two images before construction are not enough to
reach it. Such a work has to be caught by the records, by 1b or by Step 3. Where sand cover
lasts decades, the images are not decisive at any bar that protects a real wall.

**Expected outcome, stated in advance.** At ~20 m in the turbid Gulf of Cádiz, optical
imagery will probably not reach 0.9; 1a then ends undetermined for the deep version, and its
value is in fixing the target and checking the archives. The intertidal version is where
1a has real power. Presence back to 1945 only rules out a modern origin: it cannot tell
Roman from 11 ka.

## Step 1b — Could the arrangement have survived? (budget: US$8k cap, no sampling)

**What it tests.** For each listed block, the flow velocity needed to move it, against the
flows its claimed age forces it to have survived. A dry-laid arrangement cannot be older
than the last event strong enough to break it up. This dates the arrangement, not the stone.
It is a **necessary** condition only: passing does not confirm an 11 ka age.

### A known weakness, built into the design

The standard boulder-transport equations (Nott 2003; Nandasena et al. 2011) are disputed.
A systematic review (Cox et al. 2020) argues they are flawed and that storm-moved boulders
are often misread as tsunami-moved. Kain et al. (2012) also dispute Nandasena's revision.
The test is built around that, in two stages that draft 1 ran together:

1. **Validation, with central coefficients.** The equations are run with mid-range
   coefficients on local blocks of known history (below). This measures how biased the
   equations are here, and how uncertain that bias is. With coefficients tilted toward "stays
   put", as draft 1 had it, the model would wrongly fail its own test on blocks known to have
   moved.
2. **The claim test, with coefficients favourable to the claim.** Every coefficient (drag, lift,
   friction, interlocking, density) is then taken at the value **most favourable to the blocks
   staying put**, within the range the literature and the photogrammetry allow, and the
   claimant may pick within that range. The measured bias from stage 1 is applied on top.

A finding against the claim also needs the forcing to exceed the threshold by a factor of
**2** in velocity, about the stated uncertainty of the equations.

### Inputs

| Input | Source |
|---|---|
| Block axes a, b, c; contact type (free, interlocked, cemented, joint-bounded); setting | Scaled photogrammetry of the listed blocks: claimant footage if it carries scale bars, otherwise 1–2 dive days |
| Density | Schmidt hammer on each block, against published values for Cádiz calcarenite and beachrock (**reference values to find**) |
| Thresholds | Nandasena et al. (2011) equations for sliding, overturning and lifting, submerged and joint-bounded cases. **The exact forms must be transcribed from the paper and checked by both analysts before signature**; they are not reproduced here from memory |
| Forcing (a): breaker-zone passage during the sea-level rise | Depth-limited breaking, H ≈ 0.78 d, for water 0–5 m above the site; wave periods from the present Gulf of Cádiz climate (Puertos del Estado deep-water buoy and SIMAR hindcast; **station to name**). Timing from Lambeck et al. (2014) plus a local relative sea-level curve (**to choose**, with its tectonic correction) |
| Forcing (b): the 1755 tsunami | Flow depths and speeds at the site from published inundation models for the Bay of Cádiz. **Which model(s) is fixed at signature; candidates still to be listed and checked** |
| Forcing (c): present storms | Near-bed orbital velocity for the 1-in-50-year storm at the site depth, linear wave theory: u_b = πH / (T sinh kh) |

Forcing (c) is deliberately mild. A wall claimed to have stood for 9,000 years has met storms far
rarer than 1 in 50 years, and met them in shallower water while the sea was still rising. Those
cannot be estimated from sixty years of wave records. So surviving (c) is weak support, and the
table below says so.

### Validation, before looking at the Salmedina features

The pipeline runs on local blocks whose history is known **from records, not from inference**:

- survivors: Roman harbour blocks or stone anchors still in place, corral walls of documented
  date;
- movers: breakwater or corral blocks recorded as displaced in a named, dated storm (harbour
  works records, **to request**).

Boulders *attributed* to the 1755 tsunami are not used. That attribution rests on the same
equations, which is the circularity Cox et al. (2020) describe. They may be used only if a
written record of 1755 describes the movement.

The validation yields one number with a range: the bias factor of the equations at this site.
The model is **void**, and 1b ends undetermined, if fewer than 12 blocks of known history can
be found, or if the bias range spans more than a factor of 2 either way (both limits ours).

### How the uncertainty is computed

Blocks in one wall are not independent witnesses. They are all judged by the same equations, so
one bias moves every block together ([statistics.md](statistics.md) §5: in one illustration
this raised the chance of a "more than half would move" result from 2% to 25%). So "P > 0.95"
below is defined over a Monte Carlo with three layers:

1. **Shared.** The equation bias, drawn **once per iteration** from the validated range. The
   coefficients stay fixed at the claimant-favourable values and are not sampled.
2. **Per block.** Measurement noise in the axes, density and contact type.
3. **Per forcing.** The spread of the published 1755 models and of the wave climate.

### Decision table (per wall, over the listed "in place" blocks)

| Result | Finding |
|---|---|
| In ≥95% of iterations, >50% of "in place" blocks would move under the **1755** forcing with the factor-2 margin | **Counts against P2**, and against any age before 1755 for the present arrangement |
| As above, under the **breaker-zone** forcing | **Counts against P2, provisionally.** It becomes a full finding only when the Step 2 sub-bottom profile shows no sign that the wall was buried through the sea-level rise |
| In ≥95% of iterations, >80% of "in place" blocks survive all three forcings | **Consistent with P2 (necessary condition met, weak support)**: passes on to Step 3 dating |
| Anything else | **Undetermined**, stating the fraction of blocks and the largest source of uncertainty |
| Any block is joint-bounded or attached to bedrock | Not a mobile block: reported as **bedrock-attached** and passed to the Step 2 bedding test (bears on P1) |

**Burial is checked for every wall, not argued.** Draft 1 admitted burial only if the claimant
registered it at Step 0. But burial is a fact about the seabed, not an argument, and in the
simulator 35% of real ancient sites below the tide line were buried through the rise. So the
sub-bottom profile checks it for every wall before a breaker-zone finding counts. The claimant
does not have to foresee it.

**Displaced blocks (P3).** If the "displaced" blocks are the ones below threshold, their
offsets point along the storm or tsunami approach (W–SW) and they are imbricated, that
favours natural transport. If they lie within one wall-height of their gap, fall downslope
regardless of wave direction, and the blocks still in the wall are above threshold, that
favours collapse. The Step 2 digital refit decides between them; 1b only says which events
were strong enough.

**Expected power, stated in advance.** For an intertidal site, the test is strong: the
arrangement must have survived ~6–7 ka in the surf zone plus 1755. At ~20 m, present storms
and 1755 flows near the bed are weaker, and breaker-zone passage (~9–8.5 ka, if local motion
is small) carries most of the weight, so the local sea-level curve and the burial check matter
most.

## Step 1c — Is it there, and does it follow the rock? (budget: US$2k cap, ours; desk only)

New in draft 2. Draft 1 had no test of whether the walls exist where registered, and no desk
test at all for the −20 m version, where 1a is expected to end undetermined. Existing seabed
surveys and the geological map can answer both without a dive.

### Inputs

| Input | Source | Status |
|---|---|---|
| Multibeam bathymetry and backscatter over Salmedina | Instituto Hidrográfico de la Marina surveys; the coastal ecocartography of Cádiz province (Dirección General de la Costa y el Mar); IEO surveys | **To confirm**: which exist, their grid size and how to obtain them. EMODnet's regional grid (about 100 m) is too coarse for walls and is used only for the shape of the shoal |
| Satellite-derived bathymetry | Sentinel-2, from 1a | For the intertidal and shallow versions only |
| Bedding strike and dip, mapped joints, beachrock ridges | IGME geological map (MAGNA 1:50,000 sheet for Cádiz–Chipiona, **sheet to name**), and the outcrops visible in the PNOA orthophotos at low water | Standard national product |

The strike of the bedrock and of any beachrock ridges is measured **outside** the registered
footprints, and the threshold angles below are fixed from that, before anyone overlays the walls.

### Decision table

| Result | Finding |
|---|---|
| No survey has a grid finer than half the registered wall width | **Undetermined: no survey fine enough.** Goes to Step 2 |
| A fine enough survey shows no relief at the registered position, within the position error | **"Not found as registered."** Not a refutation. The claimant may correct the position once, by a new deposit; the first one stays on record |
| The ridges continue beyond the registered footprint along the mapped strike, or the concentric pattern follows mapped bedding or a beachrock ridge to within the fixed angle, over >70% of its length | **Favours natural** (material and setting family). Eroded dipping beds and old beach ridges both make concentric ridges |
| The ridges cut across the mapped strike by more than the fixed angle, or end where the outcrop continues | **Favours placed** (weak: a wall can also follow an outcrop it was built on) |

**Expected outcome, stated in advance.** If a metre-scale multibeam survey of the shoal exists,
this is the cheapest strong test in the protocol for the deep version. If none exists, 1c ends
undetermined and the question passes to the Step 2 survey.

## Step 2 — What the blocks are and what they stand on (fieldwork; survey permit, one sample permit)

**What it tests.** P1, and whether the blocks are even candidates for P2. Every test here was
on offer in the simulator, and the rules below are the ones that kept the selected method
from being fooled there. Step 2 starts with a scaled diver survey of the listed blocks.

| Test | What it decides | Rule fixed in advance |
|---|---|---|
| Survey: block axes, contact (free, interlocked, joint-bounded), displaced blocks | The block list for every later test | A joint-bounded or "attached" block is **not** evidence of natural rock on its own. In the simulator, placed blocks cemented to the floor read the same way. It counts toward natural only once the sub-bottom profile shows the block continuous with bedrock |
| Sub-bottom profile | What the blocks rest on, and past burial | "Rests on sediment" over postglacial sediment favours placement (the test that settled Lake Constance; Perler et al. 2024). "Continuous with bedrock" favours natural. Run for **every** wall: it is the burial check that a 1b breaker-zone finding waits for |
| Bedding: dip and strike of each block against the adjacent bedrock | Bedrock cracked in place against laid slabs and boulders | Bedrock: dip and strike both match. Laid slabs: dip often matches, strike is random. Boulders and concretions: both random. Threshold angles are set from the local outcrop before the blocks are measured |
| Refit of each "displaced" block to its gap | P3: collapse against wave transport | Near its gap and downslope: collapse. Far and along the W–SW wave approach: transport. This is the test 1b handed on |
| Lab sample: thin section, XRD, stable isotopes on one or two blocks | Concretion against worked stone | Authigenic carbonate concretions (the Zakynthos case; Andrews et al. 2016) are **natural**. Local bedrock does **not** tell built from natural, because builders used the local stone. Tool marks count only if a blind second analyst finds them |
| Blind identification parade: six raters, the claimed blocks mixed with dated local foils, at least 24 built and 24 natural, in random order | Whether "looks built" carries information at this site | Weak evidence either way. Real early stone works were first called natural (Lake Constance, the Alpena–Amberley drive lane), so a "looks natural" result cannot count against P1. Raters are weighted by their hit rate on the foils, shrunk toward the panel mean; chance level is tested by permuting the foil labels ([statistics.md](statistics.md) §8) |

**Stray finds count for nothing.** Artefacts lying on or between the blocks are not evidence of
P1. On real coasts they come from boats, ballast and offerings over natural rock (Khoa Reef). Only
finds sealed in context under or between the blocks count, at Step 3.

## Step 3 — When were the blocks placed? (fieldwork; excavation permit)

**What it tests.** P2. This is the step the earlier steps cannot replace: archives (1a) and wave
survival (1b) give only necessary conditions, and a Roman work that survived 1755 passes both.
The crust date is **not** a dating line. It dates the marine growth on the block, not its
placement, and in the simulator it refuted every real ancient site.

Four dating lines. The table says what each can and cannot reach.

| Line | What it measures | Can it show "before drowning"? | Can it show "> 11 ka"? | Rule fixed in advance |
|---|---|---|---|---|
| Pedestal clock: height of the wear pedestal under each block, divided by a local wear rate | Time the block has sat on the seabed in the marine wear window | Only together with Step 2 evidence that the block was **placed** (rests on sediment, laid bedding). A natural boulder grows a pedestal too | **No.** The clock starts at drowning | The wear rate is measured on blocks of **known date at this site and depth**. A rate from elsewhere, or an uncalibrated pedestal, is not used. Scour and burial distort the clock, so this line can support an age; it alone cannot count against one |
| Artefact search: test pits in sediment sealed against or under the blocks | Diagnostic finds in context, and dated organic material | Yes | Only as a period, not a bound | Diagnostic finds of the claimed period, sealed in context, support P1 and the period. Undiagnostic or unsealed finds and loose organic dates do not (natural bone beds and driftwood carry dates too) |
| Foundation bracket: dates on material sealed directly under a block and on deposits built up against it | The **latest** the ground under the block was open (material beneath: placement is younger), and the **earliest** deposit against it (placement is older) | Yes | In practice only as a refutation: material under the block younger than 11 ka. Deposits against the block older than 11 ka would have to be land deposits that survived the sea's advance | "No datable material" is undetermined, never a refutation |
| Emplacement luminescence (ours, new in draft 2, **unproven here**): luminescence on the sediment grains directly under a block and on the block's own buried underside | When that surface last saw daylight, which is when the block was set down. Both techniques dated a placed-stone site in the Negev (Sohbati et al. 2015) | Yes | **Yes: the only line that can** | Used only if (i) the laboratory confirms the local stone and sediment are datable, (ii) samples can be taken underwater without exposing them to light, and (iii) the method returns the right age, blind, on a block of known placement date at the site. Otherwise recorded as **unavailable**, and P2 can then be refuted or left undetermined, but not upheld |

## The verdict rule

This is the rule the loop selected, with one gate we added after it.

**How well it did, honestly stated.** On the 64 simulated sites it was tuned on, the combination
made no wrong verdict. On 1,600 fresh simulated sites it was wrong on **2.0%** (95% interval
1.4–2.8%): it called 2.0% of truly ancient sites recent (8 of 400) and 0.7% of other sites
ancient (8 of 1,200), was right on 76% and answered undetermined on 22%
([statistics.md](statistics.md) §1). The error rates both sides sign are these, measured on
sites the rule was not tuned on. The baseline it replaced (an unblinded expert look plus a crust
date) refuted every real ancient site.

**What those numbers do not cover.**

- **They are the simulator's.** The weights the real protocol will use are not set yet (see
  "Still to do"), and no simulation shows how the rule does in the field.
- **The simulator tested "built before the site drowned", not "older than 11 ka".** Its gate
  asked for a date older than 4,500 years. Rule 5 below has no simulated error rate at all.
- **The costs in the simulator were assumed, not quoted.** Draft 1 gave "about US$34k per
  site". That figure comes from made-up prices (an excavated foundation bracket for US$12k) and
  is dropped. Real quotes are on the to-do list.

1. **Every finding becomes evidence for or against three accounts: built before the site
   drowned, built since, and natural.** The weights are set before signature, from the published
   performance of each test where there is one and from the local controls where there is not.
   Calibrations come first: transport thresholds count only after the 1b validation and carry
   its measured bias, pedestals only after the local wear-rate calibration, archive absences only
   by measured detection power.
2. **Every finding belongs to one family**, grouped by what could make its members wrong
   together:
   - surface look: parade, survey shape;
   - deposit context: sub-bottom, finds in context;
   - chronometric: archive images, pedestal, bracket, luminescence;
   - mechanical: 1b, refit;
   - material and setting: lab sample, bedding, 1c;
   - documentary: works records and charts.

   The grouping matters less than the rule that uses it. In the simulator, assigning families at
   random scored almost the same (0.30 against 0.33), and the simulated method grouped some
   tests differently from this list. What carried the result is rule 3.
3. **Commit only to a verdict that survives losing any one family.** The leading account must
   stay ahead by a margin fixed at signature (0.8 nats, about 2.2 to 1, in the simulator) when any
   single family is deleted. Otherwise buy the test with the most expected discrimination per
   dollar. If nothing affordable can change the verdict, it is **undetermined**. In the
   simulator, removing this rule took the score from +0.33 to −0.21: the plain margin committed
   on one strong family that happened to be wrong.
4. **The gate: uphold "built before the site drowned" only on a dating line that measures it,
   and only for blocks shown to be placed.** The dating line is a calibrated pedestal clock,
   diagnostic finds sealed in context, a foundation bracket, or emplacement luminescence. The
   placement evidence is from Step 2: resting on sediment, or laid bedding. Elimination is not
   enough: no historic record, present in the earliest image, and looking built can all hold
   for a Roman work. A pedestal alone is not enough either: it shows time on the seabed, which a
   natural boulder also has. The gate is in addition to rule 3, so an upheld verdict needs both
   a dating line and support that does not rest on that line's family alone. In the simulator
   the gate removed the selected method's two false upholdings (Roman works called ancient) and
   cost nothing in correct verdicts. The placement condition is new in draft 2 and has not been
   simulated.
5. **P2 is decided by the placement interval, against 11 ka.** The dating lines give two 95%
   bounds on when a block was set down: **no earlier than** E (the youngest date on material
   sealed under it, or the luminescence age's upper bound) and **no later than** L (the oldest
   date on deposits against it, or the luminescence age's lower bound).

   | Interval | Verdict on P2 |
   |---|---|
   | L is older than 11 ka | **P2 upheld** for that block |
   | E is younger than 11 ka | **P2 refuted** for that block |
   | The interval contains 11 ka, or one bound is missing, and L is older than the local drowning age | **"Built before drowning; P2 undetermined"** |
   | Anything else | **Undetermined** |

   Either verdict needs the bound reproduced on at least two blocks of the wall, dated
   separately. Draft 1 said "a bound younger than the drowning age refutes P2" without saying
   which bound. A date showing a block is *at least* 3,000 years old does not refute 11,000.
6. **Report the weight of evidence, then what it means at stated starting odds
   [author decision].** The simulator's sites were balanced: a quarter were truly ancient. Real
   architecture deeper than about 15 m is far rarer. Every verdict is therefore published with
   its likelihood ratio, which does not depend on starting odds, and with this table
   ([statistics.md](statistics.md) §2):

   | Share of such claims that are real | Chance an "ancient" verdict is right |
   |---|---|
   | 25% (the simulator) | 0.97 |
   | 5% | 0.86 |
   | 1% | 0.54 |
   | 0.1% | 0.10 |

   The commitment in rule 3 is made at even odds, so that the claimant is not asked to overcome
   a prior before the first measurement. Both sides name the starting odds they hold at
   signature, and the result is reported at each.

**Expected outcome, stated in advance.** If the walls are natural, the likely verdict is
natural from 1c and from material and bedding evidence at Step 2, as at Zakynthos. If they are a
historic work, it is a records match with the images, or a bracket. If they are early and built,
the protocol can say so only through Step 3, and most likely as "built before drowning; P2
undetermined". In the simulator, about one truly ancient site in five ended undetermined: no
dating line was affordable or none returned datable material. An undetermined verdict is the
protocol working, not failing.

## Summary of what each step can settle

| Proposition | What counts against it | What supports it |
|---|---|---|
| P1 made by people | A historic-work match (1a, records: human-made but recent); ridges that follow the bedrock (1c); material and bedding evidence of natural rock (Step 2). A verdict needs two families | Finds sealed in context (Step 3), with Step 2 evidence of placement (resting on sediment, laid bedding). Not shape alone |
| P2 older than 11 ka | Young or mobile in images (1a); broken up by forcing it must have met (1b, after the burial check); material under a block younger than 11 ka (Step 3) | Only a luminescence placement date whose lower bound is older than 11 ka, on two blocks. Steps 1a and 1b give necessary conditions only |
| P3 violent displacement | The refit (Step 2): displaced blocks lie near their gaps, downslope | Partly: 1b says which events could move the blocks, the refit says whether they did |
| P4 Atlantis | Not tested | Not tested |

Steps 0–1 are capped at about US$13k with no sampling permit, plus 1–2 dive days if the
claimant's footage has no scale. The caps are ours. Steps 2–3 need survey, sampling and
excavation permits and have no cost estimate yet.

## Still to do before this can be signed

- **[Author decision]** The 1a bar: 100 to 1 (as drafted) or 20 to 1, given the table in Step 1a.
- **[Author decision]** Starting odds: rule 6 as drafted (commit at even odds, report at both
  sides' stated odds), or commit from a stated low prior.
- Confirm Fototeca flights and coverage over Salmedina; list chart sheets.
- Work out how often each image source falls near low water at Cádiz.
- Fix the number of decoy polygons and how they are drawn.
- Find which multibeam surveys cover Salmedina, at what grid size; name the geological map sheet.
- Choose the local relative sea-level curve and the 1755 inundation model(s), with
  references checked.
- Transcribe the Nandasena et al. (2011) equations from the paper and find published
  density values for local calcarenite and beachrock.
- Find local blocks with a recorded history, survivors and movers, for the 1b validation, or
  record that 1b is void.
- Set the verdict-rule weights for each test, the bedding and strike angle thresholds and the
  commitment margin from published test performance and local controls, and have both
  sides sign them.
- Find blocks of known date at Salmedina's depths for the pedestal wear-rate calibration, or
  record that the pedestal line is unavailable.
- Ask a luminescence laboratory whether the local stone and sediment are datable and whether
  light-tight sampling underwater is practical; find a block of known placement date for the
  blind test. Otherwise record that the line is unavailable and that P2 cannot be upheld.
- Fix the local drowning age of each registered depth from the chosen sea-level curve.
- Name the laboratory for the material analyses and the dating methods for the bracket.
- Name the adjudicator, the funder of each step and the permit applicant; confirm the competent
  authority and what position precision it allows to be published.
- Get real quotes for Steps 2–3.
- Re-run the simulator with the draft 2 changes it can represent (the placement condition in
  rule 4, the 1a rule) and report fresh-sample error rates for them.

## Changes from draft 1

| # | Where | Change | Why |
|---|---|---|---|
| 1 | New section "What this protocol can decide" | States that "> 11 ka" will rarely be reachable | No draft 1 dating line could practically give a lower bound older than 11 ka; the aim is a test the claim can win, so the ceiling is said first |
| 2 | New section "How results become verdicts"; all step tables | Steps give findings; only the verdict rule gives verdicts | Draft 1's tables refuted on one result while rule 3 forbade committing on one family |
| 3 | Step 0.4 | Adjudicator, departure log, funding, permits, confidential positions; agreement bars (A7) | Process gaps; publishing exact positions conflicts with protecting a site that may be real |
| 4 | Step 1a | No tide cutoff; tide enters the detection model | The cutoff would have excluded nearly every archive flight |
| 5 | Step 1a | Blind to dates, decoy polygons, false-detection rate in the likelihood | One false early detection made a wall unrefutable |
| 6 | Step 1a | Sand cover persistent in time; bar 100 to 1 (A4); p as a lower bound from pooled controls (A3) | Draft 1's rule wrongly counted against 2.5–10.7% of old walls in simulation. The bar does the protecting, and it costs power against works of 1957–1977, which A4 did not say |
| 7 | Step 1b | Validation with central coefficients, then the claim test with favourable ones; one treatment of bias; shared-bias Monte Carlo (A5) | The favourable coefficients made the validation fail by design; three passages treated the bias three ways |
| 8 | Step 1b | Validation blocks need a recorded history; attributed 1755 boulders excluded | The attribution rests on the equations being validated |
| 9 | Step 1b, Step 2 | Burial checked for every wall by sub-bottom profile | Burial is a fact, not an argument the claimant must foresee |
| 10 | Step 1b | Says that surviving the 1-in-50-year storm is weak support | The claim spans 9,000 years |
| 11 | New Step 1c | Existing bathymetry and the geological map | No draft 1 test of existence or of the deep version at the desk stage |
| 12 | Step 2 | Parade sizes and weighting (A8) | Rater weights were mostly noise below 24 foils a side |
| 13 | Step 3 | Each line's reach stated; luminescence line added; pedestal needs placement evidence | Pedestal and bracket cannot exceed the drowning age; a natural boulder has a pedestal too |
| 14 | Verdict rule, intro | Fresh-sample error rates (A1, A2); what the simulator did not test; cost figure dropped | "No wrong verdict" was measured on the tuning sites; the simulator's gate was 4,500 years; its prices were assumed |
| 15 | Verdict rule 2 | Families grouped by shared failure; ablation result stated | The grouping was presented as load-bearing; the run's own ablation says it is not |
| 16 | Verdict rule 5 | P2 decided by the placement interval against 11 ka, on two blocks | Draft 1's refutation clause did not say which bound, and a minimum age cannot refute |
| 17 | Verdict rule 6 | Likelihood ratio plus the starting-odds table (A9) | The simulator's balanced sites overstate what an "ancient" verdict means |
| 18 | Step 0.2 | Per-wall verdicts; site-wide statements need a majority (A6) | Several walls multiply the chance of one false finding |
| 19 | Throughout | Ages in calendar years BP | "11,000 years" was ambiguous |

## References (checked against Crossref, 2026-12-14; those added on 2026-12-15 checked that day)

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
- Koo, T.K. & Li, M.Y. (2016). A guideline of selecting and reporting intraclass correlation
  coefficients for reliability research. *Journal of Chiropractic Medicine* 15(2):155–163.
  doi:10.1016/j.jcm.2016.02.012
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
- Sohbati, R., Murray, A.S., Porat, N., Jain, M. & Avner, U. (2015). Age of a prehistoric
  "Rodedian" cult site constrained by sediment and rock surface luminescence dating techniques.
  *Quaternary Geochronology* 30:90–99. doi:10.1016/j.quageo.2015.09.002
