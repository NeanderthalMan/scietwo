# submerged-features — seeds-only problem (the Submerged Feature Assessment Protocol, applied to the Salmedina Shoal)

No runnable benchmark: `subset_cmd`/`full_cmd` deliberately fail (as in lenr-mfmp).

Background on the claim (the documentary Atlantica) checked 2026-12-14 from press reports only; no peer-reviewed source exists:
- https://www.aol.com/articles/massive-underwater-ruins-could-evidence-130010275.html (Fox News: Salmedina, >11,000 years)
- https://dailygalaxy.com/2025/07/archaeologist-found-atlantis-spain ("two miles off Cadiz", unverified)
- https://greekreporter.com/2025/09/10/lost-atlantis-spain-coast/ (damaged / displaced walls)
- https://www.iflscience.com/editors-blog/mysterious-waterlogged-structures-spark-claims-of-atlantis-discovery/
- https://southseriesfest.com/en/atlantica-the-south-faces-the-mysteries-of-a-submerged-empire/

The run first merged in PR #13 (20261214-211435) was given a wrong premise: that a structure
now at ~20 m could not have been on dry land at ~11 ka without subsidence. Sea level then was
roughly 50-60 m below present (Lambeck et al. 2014), so such a structure would have been dry.
The problem was corrected and the run replaced by 20261214-213146.

A readable write-up of all three archaeology runs, with references checked by hand:
[drowned-coasts-research-directions.pdf](https://github.com/NeanderthalMan/sunken-coastlines/blob/main/sunken-coastlines/drowned-coasts-research-directions.pdf).

The protocol (Steps 0–3 and the verdict rule) is drafted as a pre-registration, with decision
tables, in [protocol.md](protocol.md). It is at draft 2; the changes from draft 1 are listed at
its end.

A plain-language PDF of the protocol, for non-specialists, with protocol.md word for word as
Part 2: [Salmedina-Shoal-protocol-plain-language.pdf](Salmedina-Shoal-protocol-plain-language.pdf).
Rebuild it with `examples/submerged-features/report/build.sh` after any change to protocol.md.

Renamed from `submerged-claims` on 2026-12-15 (the protocol is now the Submerged Feature Assessment
Protocol, applied first to the Salmedina Shoal stone features). Run records under `runs/` are left as
written and still name the old paths and "Atlantica".
