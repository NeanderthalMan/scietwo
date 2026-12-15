# Seeds run: Finding the settlements drowned by post-glacial sea-level rise

Output of `scietwo new examples/sunken-coastlines.yaml` followed by `scietwo seeds <run>`, run on 2026-12-14 with `claude-opus-5-5` (effort high) through the Claude Code backend.
It made 18 model calls. Nothing was built or measured: this is a **seeds-only** problem (see [../../NOTES.md](../../NOTES.md)).

| File | What it holds |
|---|---|
| `problem.yaml` | the problem as the run saw it |
| `config.yaml` | budgets and models |
| `artifacts/limitations.json` | limitations the extractor found and the verifier accepted |
| `artifacts/seed_ideas.json` | each idea in full plus the novelty critic's score, closest prior work and rationale |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |

## Limitations found (12)

1. **No denominator: search effort is never quantified, so absence of evidence can't be interpreted**
2. **Geographic sampling follows opportunity, not where people were most likely to live**
3. **Depth and time bias: Last Glacial Maximum and deglacial shorelines (~60-130 m) are essentially unsampled**
4. **Preservation is cited as an excuse rather than modelled as a probability**
5. **Detection methods are tuned to landscapes, not sites, and their sensitivity is unmeasured**
6. **Few finds are both in context and dated, which caps the primary metric**
7. **High cost per km² and dependence on proprietary data that can't be reused**
8. **Relative sea-level reconstructions are too coarse to place target shorelines**
9. **Predictive site models are regional, rarely tested blind, and have no null hypothesis**
10. **Natural controls that could size the blind spot are ignored**
11. **No open database records negative results**
12. **No cheap, standard protocol to test extraordinary claims**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work from memory, without a literature search.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 7.0 | Trawl-swept-area survey: turning commercial bottom-trawl bycatch into a calibrated, global deep-shelf search, using seeded tagged replica artefacts (mark-recapture) | North Sea fisher/dredge bycatch recovery of Doggerland and Brown Bank material (Colinda harpoon 1931; Peeters & Amkreutz Brown Bank finds) and industr… |
| 6.0 | Catchment-scale molecular census: re-screening archived shelf cores for human faecal biomarkers to set dated, effort-calibrated limits on drowned coastal populations | Using faecal stanols and bile acids in lake sediments to reconstruct past human population size. Key papers: D'Anjou et al. 2012, PNAS (Lake Liland, N… |
| 6.0 | Reservoir-drowned sites as a calibration lab: blind trials of offshore methods on documented sites flooded by dams, to measure detection and preservation rates and apply them to shelf surveys | There are two closest precedents. The first is the US National Reservoir Inundation Study (NRIS; Lenihan et al. 1981; Ware 1989, "Archaeological Inund… |
| 6.0 | Counting what survives in the ravinement lag: a TL-dated census of fire-cracked rock and lithics in the transgressive gravel layer of the shelf | Artefacts recovered from reworked transgressive and aggregate gravels: Wessex Archaeology's Area 240 handaxes (Tizzard et al. 2014/2015), and the Dutc… |
| 5.5 | Drowned rock-shelter census: finding and dating cave and overhang mouths on 60–130 m palaeo-sea-cliffs, with flowstone "flood clocks" as the preservation control and onshore coastal caves as the null | There is no single precedent. The idea draws on four existing strands. (1) Targeted searches for drowned coastal caves next to famous onshore sites: t… |
| 5.0 | Drowned-oasis census: matched trials at submarine groundwater springs, where each core's own intact sediment shows whether a site could have survived | Faure, Walter & Grant (2002), "The coastal oasis: ice age springs on emerged continental shelves" (Global and Planetary Change) first proposed the cor… |
| 5.0 | The transgression displacement test: sizing the drowned shelf population from the dated onshore 'refugee pulse' it should have left, using a dose-response natural experiment across 26–6 ka coastlines | Rose 2010, "New Light on Human Prehistory in the Arabo-Persian Gulf Oasis" (Current Anthropology), which reads the sudden appearance of about 60 Neoli… |
| 5.0 | Sea-level pulses as preservation traps: a pre-registered census of back-barrier lagoon shell middens in barrier–lagoon systems drowned in place during meltwater pulses, found in open petroleum seismic | Overstepped barriers as places where archaeology could survive: Cooper & Green / Salzmann, Green & Cooper 2013 (KwaZulu-Natal shelf), Mellett et al. o… |
