# Is a "how much of the drowned shelf has been searched?" paper new? Literature search, 2026-12-15

**Status: a first pass, from web-search summaries and one abstract. No full text was read.
Every source below must be read before it is cited, and "not found" here is weaker than "does
not exist".** About twenty searches; the Dutch-language literature and the main European review
volumes were not checked in depth.

The question came from the sunken-coastlines problem ([../sunken-coastlines.yaml](../sunken-coastlines.yaml)).
Its seeds run scored novelty from the model's memory, with no literature search. Adam wants a
paper that can be published, so the central claim has to be checked against what exists.

## Conclusion

Modelling **where people lived** on the drowned shelves is a crowded field. Measuring **how much
has been searched, and how well**, still looks open. The paper should lead with measurement:
the first quantified search-effort map and effort-corrected find rate for one shelf. It should
keep the "where people lived" layer small and built from published work.

## What already exists

| Topic | Work | Bearing on the paper |
|---|---|---|
| Predictive models of site location | The Danish "fishing site" model (Fischer; reported success above 75%, from a field report not seen); southeast Alaska (Monteleone, Dixon & Wickert); the north-western Black Sea shelf; southern California; BOEM studies for the US outer shelf; a carrying-capacity model for the Australian Northwest Shelf (Norman et al. 2024: 50,000–500,000 people) | Do not compete here. Cite, and reuse where a model covers the chosen shelf |
| A large funded project on the same shelf | SUBNORDICA (EU-funded): machine learning linking geophysical data to known sites in the southern North Sea and southern Baltic | The obvious competitor for prediction, and a possible partner or reviewer |
| Global drowned coastlines | De Groeve et al. 2022: a global raster dataset of coastline positions and shelf-sea extent since the glacial maximum, every 500 years, from a relative sea-level model (land movement included) | Largely settles the sea-level layer. Use it rather than build one |
| A finds database | The SPLASHCOS Viewer: 2,640 Stone Age and Early Bronze Age underwater sites in Europe; exact positions restricted | The source for known sites and for a held-out test |
| The bias, stated in words | Bailey 2004 (absence of evidence turned into evidence of absence); Bailey & Flemming 2008; Bynoe, Dix & Sturt 2016 (1,120 North Sea museum specimens tied to particular fleets and grounds); Maarleveld on how fishing technique and crews shape find distributions | The argument is conceded in the field. A paper that only makes it is an essay |
| Detection rates, on land | Banning and colleagues: "sweep widths" measured by seeding fields with artefacts; detection functions; survey quality assurance | The method to borrow for the sea |
| Preservation | Flemming's reviews; the ALSF 3362 report on modification by transgression. Qualitative: sheltered settings, gullies and thick sediment favour survival | No formal survival model turned up |

## The closest prior work

Nazari, Fraile-Jurado & Mejías-García (Universidad de Sevilla), *Auditing marine survey evidence
for submerged prehistoric landscapes on the Spanish Gulf of Cádiz shelf*, Research Square
preprint, posted 2026-09-29, doi:10.21203/rs.3.rs-11028557/v1. Abstract only, from Crossref; the
page would not load.

They audit 21 families of marine survey data against a stated target (preserved Late Pleistocene
to middle Holocene deposits able to hold occupation evidence) and ask whether any supports
"nothing is there". None does: 17 pass on metadata, 8 keep testable geometry, 2 keep an
interpretable configuration, and all 21 fail the requirement for an adequate negative inference.

This is the same idea as ours, on the same coast as the Atlantica claim, as a pass/fail audit.
The abstract reports no searched area and no detection rate. It must be read in full before
anything is built, and its authors are obvious people to contact.

## What was not found

- A number for how much of any shelf has been searched for prehistoric material.
- Find rates corrected for fishing effort. Trawl-effort maps from vessel tracking and find
  records both exist for the North Sea; no result joined them.
- Detection or miss rates for prehistoric material at sea. The nearest is Fitch & Cook Hale
  2024, a diver-checked test of one seismic method in Apalachee Bay, which is about false
  positives.
- Any use of Ice Age animal bones as a tracer for search and survival (the idea in
  [trawl-survey-protocol.md](trawl-survey-protocol.md)). The Dutch finds literature has to be
  checked before this is called new.

## A feasibility problem

Bynoe, Dix & Sturt report that most UK North Sea museum material was collected in the nineteenth
and early twentieth centuries. Vessel tracking starts around 2000. Effort can therefore be
measured only for recent decades, and the analysis has to rest on recent reporting schemes and
the Dutch collections. Whether those hold enough positioned finds is the next thing to
establish. Find positions from fishing are also imprecise, and much Dutch material comes from
dredged sand, not trawls.

## Next steps

1. Read the Seville preprint in full.
2. Count positioned, recent finds for the southern North Sea, and check that effort data covers
   the same years.
3. Check the Dutch literature for any bone-to-artefact comparison.
4. Read the review volumes: Bailey et al. 2020 and Flemming et al. 2017.
5. Find a specialist co-author. Candidates follow from 1 and from SUBNORDICA.

## Not to carry over from Deluvia

The Deluvia atlas's sea-level curve is fitted to story pins and disagrees with Lambeck et al.
2014 by 13–23 m at 11,000 years ago. Its reference library is worth mining; its numbers are not
(Deluvia bead dv-10cnm).

## Sources (found by search; not yet read in full)

- Nazari et al. 2026, preprint: https://www.researchsquare.com/article/rs-11028557/v1
- De Groeve et al. 2022, *Global Ecology and Biogeography*: https://dspace.library.uu.nl/bitstream/1874/426066/1/Global_Ecology_and_Biogeography_2022_De_Groeve_Global_raster_dataset_on_historical_coastline_positions_and_shelf_sea.pdf
- Bailey et al. (eds) 2020, *The Archaeology of Europe's Drowned Landscapes*, introduction: https://link.springer.com/chapter/10.1007/978-3-030-37367-2_1
- Peeters & Amkreutz 2020, the Dutch shelf: https://link.springer.com/chapter/10.1007/978-3-030-37367-2_27
- SPLASHCOS Viewer: https://core.tdar.org/document/466943/the-splashcos-viewer-the-first-online-atlas-of-submerged-prehistoric-sites-in-maritime-europe-and-the-mesolithic-site-of-strande-kiel-bay
- Bynoe, Dix & Sturt 2016, *Antiquity* 90(352):857–875, doi:10.15184/aqy.2016.129: https://eprints.soton.ac.uk/397143
- Bailey 2004: https://www.disperse-project.org/sites/disperse-project.org/files/uploads/2004_Bailey_JISHA.pdf
- Bailey & Flemming 2008, *Quaternary Science Reviews*: https://eprints.whiterose.ac.uk/79692/1/Bailey_Flemming_QSR2008.pdf
- ALSF 3362, modification of archaeology by transgression: https://archaeologydataservice.ac.uk/catalogue/adsdata/arch-866-1/dissemination/pdf/ALSF_3362_Theme_3_Modification_of_arch_by_transgression.pdf
- The Danish fishing-site model (York chapter): https://york.ac.uk/archaeology/middens/Chap%2005.pdf
- Southeast Alaska model: https://core.ac.uk/works/49630094
- Black Sea model: https://link.springer.com/10.1007/978-3-030-37367-2_21
- Southern California model: https://ui.adsabs.harvard.edu/abs/2013AGUFMNS43B..03H
- Norman et al. 2024, *Quaternary Science Reviews* 324:108418, doi:10.1016/j.quascirev.2023.108418: https://opus.lib.uts.edu.au/handle/10453/183720
- SUBNORDICA: https://cordis.europa.eu/project/id/101119164
- BOEM 2020-023, southern New England: https://espis.boem.gov/technical%20summaries/BOEM_2020-023.pdf
- Banning et al., sweep widths and survey quality assurance: https://link.springer.com/article/10.1007/s10816-016-9274-2
- Vessel-tracking maps of trawl effort: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2040201/
