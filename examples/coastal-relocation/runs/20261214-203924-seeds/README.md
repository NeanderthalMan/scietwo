# Seeds run: Were the "first cities" re-founded settlements displaced by rising seas?

Output of `scietwo new examples/coastal-relocation.yaml` followed by `scietwo seeds <run>`, run on 2026-12-14 with `claude-opus-5-5` (effort high) through the Claude Code backend.
It made 20 model calls. Nothing was built or measured: this is a **seeds-only** problem (see [../../NOTES.md](../../NOTES.md)).

| File | What it holds |
|---|---|
| `problem.yaml` | the problem as the run saw it |
| `config.yaml` | budgets and models |
| `artifacts/limitations.json` | limitations the extractor found and the verifier accepted |
| `artifacts/seed_ideas.json` | each idea in full plus the novelty critic's score, closest prior work and rationale |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |

## Limitations found (16)

1. **The key early levels have not been excavated, so local growth there is assumed**
2. **The timing argument checks the wrong event**
3. **Palaeo-shoreline uncertainty is large on the flat Gulf floor and rarely carried through**
4. **Site distributions are not corrected for what can be seen and found**
5. **'Sudden mature planning' has never been measured or compared with known cases**
6. **There is little or no ancient DNA from the core region, and no coastal comparison populations**
7. **Diet, mobility and maritime-technology tests have not been run**
8. **Coastal sites with Ubaid pottery are assumed to be later outposts**
9. **The drowned Gulf and other shelves have almost no archaeological survey**
10. **Known cases of drowned coastal settlement are not followed up**
11. **The standard view states no result that would count against it, and has run no tests**
12. **How fast the shoreline moved has never been turned into expected archaeological signals**
13. **Founder signals do not tell you where the founders came from, and inland source regions have not been compared**
14. **No regions are compared, there is no control region, and no ranking of where a decisive answer could come from**
15. **No one has estimated what population size and complexity the drowned coasts could have supported**
16. **No one has checked whether radiocarbon dating can tell which came first, the coast or the inland founding**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work from memory, without a literature search.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 6.5 | Ghost-source detection with cultural founder-effect statistics: checking whether the earliest southern Mesopotamian assemblages need an unsampled (drowned-coast) parent | Methods: cultural founder-effect and serial-founder studies of artefacts (Lycett & von Cramon-Taubadel 2008 on Acheulean handaxes; Hamilton & Buchanan… |
| 6.0 | Shoreline-tracking founding fronts: testing whether the founding dates of early Gulf and delta sites move with the transgressing coast or with downstream alluvial growth | Kennett & Kennett 2006, "Early State Formation in Southern Mesopotamia: Sea Levels, Shorelines, and Climate Change" (J. Island & Coastal Archaeology),… |
| 6.0 | Stowaway clocks: using flightless stored-product insects and commensal mice in waterlogged founding levels to tell an inherited settlement community from one that assembled locally | Two established research lines already use commensal species to trace human movement. (1) Archaeoentomology of synanthropic insect "packages" arriving… |
| 6.0 | Demographic mass balance from faecal biomarkers: measuring the population that left the drowned Gulf floor and checking whether it matches the one that appeared on the alluvium | Faecal-stanol paleodemography from lake and wetland cores: White et al. 2018/2019 (Cahokia, Horseshoe Lake, PNAS/Science Advances), D'Anjou et al. 201… |
| 6.0 | Displacement dose–response: a multi-region test of whether "founder-signature" strength tracks how much coast each region lost, with colony calibrations and narrow-shelf controls | Day et al. 2007 (EOS) 'Emergence of complex societies after sea level stabilized' (cross-regional link between sea-level stabilisation and early delta… |
| 5.0 | Childhood coast, adult alluvium: testing whether the first generations to die at the founding sites grew up on the Gulf coast, using tooth-by-tooth isotope life histories and dental-calculus fish DNA | Isotope studies that identify first-generation migrants in colonising or founding populations, e.g. Bentley, Price et al.'s strontium and oxygen work… |
| 5.0 | Inherited supply chains: using bitumen geochemistry to test whether the first southern Mesopotamian settlers kept a Gulf-coast sourcing network | Jacques Connan and colleagues' bitumen provenance work: Connan et al. on Tell el-'Oueili and Ubaid bitumens; Connan, Carter et al. 2005 on bituminous… |
| 4.5 | Geomagnetic barcode cross-dating: using archaeointensity sequences in fired sherds and hearths to work out which came first, the coastal founding or the alluvial one, without radiocarbon | Archaeointensity dating and reference curves for the Near East: Gallet & Le Goff 2006 and Gallet et al. 2008/2020 (Syria and Mesopotamia, including th… |
