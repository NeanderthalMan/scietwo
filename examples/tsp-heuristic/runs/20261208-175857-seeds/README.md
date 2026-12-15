# Seeds run: Euclidean TSP heuristic under a time limit

Output of `scietwo new examples/tsp-heuristic.yaml` followed by `scietwo seeds <run>` on the run directory it printed, run on 2026-12-08 with `claude-opus-5-5` (effort high) through the Claude Code backend.
It made 18 model calls. No code was written or benchmarked: seeds is the ideas stage only.

For a four-page summary in everyday words, read [TSP-plain-summary.pdf](../../TSP-plain-summary.pdf) (source: [`report/`](../../report/)).

| File | What it holds |
|---|---|
| `problem.yaml` | the problem as the run saw it |
| `config.yaml` | budgets and models |
| `artifacts/limitations.json` | limitations of the baseline the extractor found and the verifier accepted |
| `artifacts/seed_ideas.json` | each idea in full (hypothesis, method, limitations addressed, risks) plus the novelty critic's score, closest prior work and rationale |
| `events.jsonl` | the run log: every model call with tokens, and each stage event |

## Limitations found (7)

1. **No local improvement after construction**
2. **Uses almost none of the 1-second budget**
3. **Single deterministic start from city 0**
4. **Brute-force O(n²) scans with no spatial index or candidate lists**
5. **Long inter-cluster jumps and a long closing edge on clustered instances**
6. **No deadline scaffold to keep failures at 0 once real work is added**
7. **Subset and full-set scores disagree, and the metric mixes two distributions**

## Seed ideas, by novelty

Novelty is scored 1–10 by a separate critic that names the closest prior work. Low scores mean the idea is a known technique, which is expected for a problem this well studied.

| Novelty | Idea | Closest prior work |
|---|---|---|
| 3.0 | Backbone-guided search: several diverse 2-opt/Or-opt local optima, partition crossover (GPX) between them, and kicks aimed only at edges the optima disagree on | Whitley, Hains & Howe (2009/2010) Generalized Partition Crossover for TSP, and Tinós/Whitley/Ochoa GPX2 (2018) used with LK-type local optima; Zhang & Looks … |
| 3.0 | Reversal-free linked-list ruin-and-recreate (SISR-style) with time-scheduled annealing, seeded by a Hilbert-curve tour | Christiaens & Vanden Berghe (2020), 'Slack Induction by String Removals for Vehicle Routing Problems' (SISR): adjacent string removal, greedy reinsertion wit… |
| 3.0 | Iterated multilevel V-cycles: tour-edge coarsening into fixed fragments, with endpoint-only candidate lists at each level | C. Walshaw, "A Multilevel Approach to the Travelling Salesman Problem" (Operations Research, 2002), combined with Walshaw's iterated multilevel V-cycles that… |
| 3.0 | Balas–Simonetti exponential-neighbourhood DP sweeps alternating with neighbour-list 2-opt, plus windowed DP repair after kicks | Balas & Simonetti (2001), "Linear Time Dynamic-Programming Algorithms for New Classes of Restricted TSPs" (INFORMS J. Computing): it introduces the exact nei… |
| 3.0 | Guided Local Search with density-normalised edge penalties driving neighbour-list 2-opt/Or-opt with don't-look bits | Voudouris & Tsang (1999), "Guided local search and its application to the traveling salesman problem" (Guided Fast Local Search with don't-look bits, 2-opt/O… |
| 3.0 | Geometric scale-space continuation: optimise the tour on progressively less-smoothed copies of the cities, then use local coordinate-noise kicks instead of double-bridge | Codenotti, Manzini, Margara & Resta (1996), 'Perturbation: An Efficient Technique for the Solution of Very Large Instances of the Euclidean TSP' (coordinate-… |
| 2.0 | Grid-candidate greedy-edge start + Or-opt/2-opt with don't-look bits, then deadline-bounded localized double-bridge ILS | Johnson & McGeoch (1997), "The TSP: A Case Study in Local Optimization", which covers greedy-edge starts and 2-opt/Or-opt with neighbour lists and don't-look… |
| 2.0 | MST alpha-nearness + quadrant candidate sets driving a depth-3 Or-3opt (sequential LK-style) local search | Helsgaun (2000/2009), LKH: alpha-nearness candidate sets from 1-trees, plus quadrant candidates for clustered instances, driving sequential LK-style 3-opt mo… |
