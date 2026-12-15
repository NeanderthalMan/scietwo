# Trawl bycatch as a calibrated survey: field protocol

**Status: draft protocol, developed on a simulator. Nothing here has been measured on a real
shelf.** It turns the top idea of the sunken-coastlines seeds run (novelty 7.0: "trawl tracks as a
calibrated survey", [runs/20261214-210128-seeds/](runs/20261214-210128-seeds/)) into a procedure.
The procedure is the method that won the scietwo loop on the simulated shelf
([../trawl-survey-sim/runs/20261215-135455-loop/](../trawl-survey-sim/runs/20261215-135455-loop/)),
plus the checks that the loop's stress test showed it needs.

## The question

Adam's survivorship-bias argument says the drowned post-glacial shelves look empty because
nobody searched them properly, not because nobody lived there. The protocol asks it of one shelf:

> Was the deep part of the shelf (e.g. 60–80 m) occupied markedly less densely than the shallow
> part (e.g. 20–40 m), once search effort, reporting, burial and false finds are accounted for?

It answers **deeper band emptier**, **no deficit**, or **undetermined**, and it is built to be able
to answer either way.

## What the simulator showed

| Design | Score (correct − 4·wrong − cost) | Wrong calls | Cost per shelf (sim) |
|---|---|---|---|
| A find-spot map: finds per km², deep vs shallow (usual practice) | −0.98 | 40% | none |
| Effort-, reporting-, burial-corrected estimate from cores and replica seeding (hand-written) | −0.04 | 2% (but 71% undetermined) | ~$45k |
| **Bones as an internal tracer** (the loop's winner) | **+0.45** | 4% | ~$800 |

The find-spot map is wrong 40% of the time: deep grounds are fished by fleets that do not report,
and buried under more sand. Correcting each confound separately works but costs a lot and still
abstains often. The winner corrects them all at once with a tracer the nets already bring up.

## The method: Pleistocene bones as a tracer

Ice Age animal bones (mammoth, woolly rhino, aurochs, deer) come up in the same nets as
artefacts. Fishing effort, which fleet fished there, whether that fleet reports, how far fishing
has depleted the seabed, and how deep the sand is all act on bones and artefacts alike. So their
ratio cancels all five:

  R = (genuine artefacts ÷ bones) in the deep band ÷ (genuine artefacts ÷ bones) in the shallow band

R estimates the deep band's occupation density relative to the shallow band's, provided three
assumptions hold (below). Only one quantity has to be bought: the share of reported "artefacts"
that are genuine. That share is measured by having specialists examine samples of reports.

## Step 0: Pre-registration (before any data are opened)

Lodge these, hashed and time-stamped, as in the Submerged Feature Assessment Protocol:

1. **Bands and cells.** The two depth bands, the grid, and the reporting years used.
2. **Data sources.** VMS/AIS effort by fleet and cell (for the check in Step 3 only); the finds
   reporting records, e.g. Historic England's Fishing Industry Protocol for Archaeological
   Discoveries (FIPAD, run by Wessex Archaeology), the Dutch shelf collections (Peeters &
   Amkreutz 2020), and museum accessions; each find's position, year, fleet or port, and type.
3. **What counts.** "Genuine" means an artefact of the drowned landscape. Later objects (ship
   losses, ballast, offerings) and natural stones do not count. Pleistocene bones count as
   tracer only if they are identified to species and are not worked. Worked bone counts as an
   artefact.
4. **The decision rule** (the simulator's winner, unchanged):

| Result | Call |
|---|---|
| Posterior P(R < 0.5) > 0.8 | **Deeper band emptier** |
| Posterior P(R ≥ 0.5) > 0.8 | **No deficit**: the deep band was not markedly emptier; its apparent emptiness was a search artefact |
| Neither, after verification stops | **Undetermined**, with the posterior and the reason |
| Any Step 3 check fails | **Undetermined: tracer invalid**, whatever R says |

The 0.8 threshold (4:1 odds) matches a wrong call costing four times what a right one gains. The
0.5 cut is the simulator's; a real study should state its own threshold for "markedly".

## Step 1: Count (desk work, cost: staff time)

Per band, count reported artefacts A_b and reported Pleistocene bones B_b over the agreed years.
Note how much the yearly counts scatter (over-dispersion); it widens the interval on R.

## Step 2: Verify a sample of reports (specialist time per report)

Examine reported artefacts in batches of about 20, two-thirds from the deep band, where errors
matter most and counts are smaller. Classify each as genuine, later-period or natural. Keep a
Beta posterior on the genuine share in each band. After each batch, stop if the call in Step 0
is already reached, or if one more batch could not plausibly change it. In the simulator this
cost about $800 per shelf (about 20 checks at $40); dropping verification cut the score from
0.45 to −0.31, because false and later finds are concentrated on keen reporters' shallow grounds.

## Step 3: Check the tracer (the part the simulator could not check for itself)

The stress test reran the winner with its assumptions loosened:

| If… | Score | Wrong calls |
|---|---|---|
| assumptions hold (bone density deep/shallow 0.7–1.4) | 0.45 | 4% |
| bone density deep/shallow is 0.4–2.5 | 0.37 | 6% |
| bone density deep/shallow is 0.25–4 | 0.25 | 10% |
| sand hides bones *less* than artefacts | 0.64 | 2% |
| sand hides bones *more* than artefacts | 0.02 | 13% |

So the method survives not knowing how dense the bones were, but fails if sand, nets or fishers
treat bones and artefacts differently. Three assumptions must therefore be tested, each with its
own pass/fail rule fixed in Step 0:

| Assumption | Test | Passes if | Fails if |
|---|---|---|---|
| **T1. Same burial.** Sand hides bones and artefacts alike | Vibrocores or grabs in deep and shallow cells: depth below the seabed of bone vs. lithic fragments in the Holocene cover | Depth distributions overlap within the stated margin | Bones sit systematically shallower or deeper than lithics |
| **T2. Same catch and reporting.** Nets keep, and crews report, bones and artefacts at the same rate | Onboard observers on each main fleet for a few days per band: everything caught is logged. Compare the bone : artefact ratio in observed hauls with the same fleet's reports | Ratios agree within the margin | A fleet reports one kind more (mammoth teeth are prized and sold; flints are overlooked) |
| **T3. Bone density not tied to depth band** beyond what the prior allows | Bone : area density in the deep vs. shallow band from observer hauls, corrected for effort | Within the prior's range (×0.6–1.6) | Outside it: widen the prior and recompute; abstain if the call then flips |

Replica seeding (the original seeds idea) can test T2 directly: seed paired replica bones and
replica flints of matched size and density, and compare recovery and reporting.

## What this protocol cannot do

- It says nothing about *when* the deep band was occupied: the finds must be dated for that.
- R compares bands of one shelf. It does not give absolute population sizes.
- The simulator did not model gear types, seasonality, find size, spatial clustering along
  palaeo-rivers, or how a survey changes fishers' behaviour. Each could break T2.
- A "no deficit" result supports the survivorship-bias argument for that shelf. It does not show
  the deep band was densely settled, only that it was not markedly emptier than the shallow one.

## References

- Peeters, J.H.M. & Amkreutz, L.W.S.W. (2020). Netherlands: archaeology, landscapes and
  palaeontology of the Dutch continental shelf. In Bailey et al. (eds), *The Archaeology of
  Europe's Drowned Landscapes*, Springer. doi:10.1007/978-3-030-37367-2_27
- Historic England / Wessex Archaeology. *Fishing Industry Protocol for Archaeological
  Discoveries* (FIPAD), piloted in Sussex.
  historicengland.org.uk/images-books/publications/fishing-industry-protocol-archaeological-discoveries/
