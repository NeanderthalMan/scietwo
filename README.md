# scietwo

A local, budget-capped rebuild of the **ScientistTwo** autonomous research loop
([arXiv:2609.19644](https://arxiv.org/abs/2609.19644)), running on Claude.

You give it a problem and a runnable baseline. The full loop described in the paper:

1. finds the baseline's weaknesses;
2. proposes ideas that address them and checks each one for novelty;
3. tests ideas on a fast benchmark slice, then on the full benchmark;
4. evolves new ideas from what worked and what failed;
5. ablates the winner to check the gain really comes from the idea;
6. writes it up and puts it through a simulated review.

The paper released no code, so everything here is rebuilt from its text.
[docs/DESIGN.md](docs/DESIGN.md) maps each part to its section of the paper and lists where
scietwo deliberately differs.

## Status: what works today

**Only the first stage works: limitations and seed ideas.** scietwo does not yet write or
run any code against your benchmark. The later stages are designed (see [Roadmap](#roadmap))
but not built.

| Stage (paper §) | State |
|---|---|
| Limitations of the baseline (3.1) | ✅ works |
| Seed ideas with a novelty critic (3.1) | ✅ works (novelty is judged from the model's own knowledge; no web search yet) |
| Subset → full-set testing with a coding agent (3.2) | 🚧 the coding-agent wrapper exists; the stage does not |
| Evolution and selection (3.3) | ⏳ planned |
| Ablation (3.4) | ⏳ planned |
| Draft, review, rebuttal (3.5) and meta-review (3.6) | ⏳ planned |

## What to expect from `scietwo seeds`

`seeds` reads your problem statement, the current state of the art and the rules. It then
runs two critic loops:

- **Limitations.** An extractor lists the baseline's weaknesses. A verifier asks whether the
  set is good enough to guide a novel improvement, and the extractor refines it until the
  verifier accepts (up to 16 rounds).
- **Seed ideas.** A generator proposes ideas one at a time (8 by default). Each idea comes
  with a hypothesis, a method, the limitations it addresses and its risks. A separate
  novelty critic scores each idea from 1 to 10, names the closest prior work, and explains
  the score. The ideas are ranked by that score.

Output goes to a run directory under `~/scietwo-runs/`:

```
<run>/
  problem.yaml               the problem as the run saw it
  config.yaml                budgets and models used
  events.jsonl               every model call (role, model, tokens) and every stage event
  artifacts/limitations.json
  artifacts/seed_ideas.json  ideas in full, with novelty score, prior work and rationale
```

**A real example:**
[examples/tsp-heuristic/runs/20261208-175857-seeds/](examples/tsp-heuristic/runs/20261208-175857-seeds/)
is a complete seeds run on the TSP toy problem, with a readable summary. It found 7
limitations and proposed 8 ideas in 18 model calls on `claude-opus-5-5`.
[examples/lenr-mfmp/runs/20261208-224007-seeds/](examples/lenr-mfmp/runs/20261208-224007-seeds/)
is the same stage on an open science problem with no code at all: a path toward a decisive
low-energy nuclear reactions (LENR) result in the Martin Fleischmann Memorial Project's
experiments. It found 15 limitations and 8 research directions (novelty 3.5–6), written up in
[LENR-research-directions-MFMP.pdf](examples/lenr-mfmp/LENR-research-directions-MFMP.pdf).

**How to read the results:**

- **Expect low novelty on well-studied problems.** On the TSP example every idea scored 2–3,
  with the right citations (Johnson & McGeoch, LKH, GPX, Guided Local Search…). That is the
  critic working: those fixes are textbook. A score means something only relative to how
  well mapped the field is.
- **Ideas are hypotheses, not results.** Until stage 3.2 exists, nothing has been coded or
  measured. Treat the output as a researched brainstorm with a sceptic attached.
- **Novelty is judged from what the model already knows.** It can miss recent or obscure
  work, so check the closest-prior-work citations before relying on a high score.
- **No tools.** Each call is one structured answer from Claude. It does not browse, read
  files or run anything. A run takes a few minutes.

### Problems with no benchmark

`seeds` never runs the benchmark commands. You can use it on a problem with nothing to run
yet, such as an experimental-physics question, by giving placeholder `subset_cmd` and
`full_cmd` values. The later stages will need real commands.

## Setup

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), and
[Claude Code](https://claude.com/claude-code) 2.1.323 or later, installed and logged in
(tested with 2.1.341; check with `claude --version`, update with `claude update`).

```sh
git clone https://github.com/NeanderthalMan/scietwo && cd scietwo
uv sync
```

By default every agent runs through headless Claude Code (`claude -p --json-schema`), so a
claude.ai subscription is enough and its usage limits apply.

To call the Messages API instead, which adds adaptive thinking and a server-side refusal
fallback but bills Console credits:

- set `llm_backend: api` in the config, or pass `--backend api`;
- then sign in with `ant auth login` (or set `ANTHROPIC_API_KEY`).

## Use

```sh
uv run scietwo new   examples/tsp-heuristic.yaml   # creates a run, prints its directory
uv run scietwo seeds ~/scietwo-runs/<run>          # limitations + ranked seed ideas
uv run scietwo show  ~/scietwo-runs/<run>          # artifacts and spend so far
```

`seeds` saves after every idea. If it stops part-way (a usage limit, a timeout), run the
same command again: it keeps the limitations and the ideas already saved and generates
only the rest. `seeds --fresh` discards them and starts over.

`new --config my-config.yaml` sets the budgets and the model for each agent role.
[examples/config.example.yaml](examples/config.example.yaml) lists every option. The default
model for every role is `claude-opus-5-5`.

### Writing a problem file

A problem file is YAML with these fields:

| Field | Meaning |
|---|---|
| `name`, `statement` | what is being solved, in plain language |
| `sota` | the current best method and its numbers. The baseline should implement it. |
| `baseline_dir` | the runnable baseline, relative to the problem file |
| `subset_cmd` / `full_cmd` | a fast check and the full benchmark. Both must write `{metric: value}` JSON to `results_file`. |
| `metrics` | name and `goal` (`min`/`max`) for each metric. Mark one `primary: true`; otherwise the first is primary. |
| `rules` | what an idea may and may not change. Every agent sees these. |
| `context_files` | optional papers or notes for the agents, relative to `baseline_dir` |

The results file is the contract: critics compare runs only through it, never through an
agent's own claims about its results.

Examples:

- [examples/tsp-heuristic.yaml](examples/tsp-heuristic.yaml): nearest-neighbour TSP under a
  1-second limit per instance. Its harness validates, times and measures every tour itself,
  so a score never rests on the solver's word. The good fixes are textbook,
  so you can judge by eye whether the limitations and novelty scores make sense.
- [examples/lenr-mfmp.yaml](examples/lenr-mfmp.yaml): a **seeds-only** problem, research
  directions toward an unambiguous LENR excess-heat result. Its baseline is published
  experiments, not code, so `subset_cmd` and `full_cmd` deliberately fail and only `seeds`
  applies. The rules make every idea name the measurement that would expose an artefact.
- [examples/lenr-sim.yaml](examples/lenr-sim.yaml): the LENR problem made runnable. A
  simulated two-cell calorimetry lab hides a real effect or none, under the artefacts MFMP's
  measurements are criticised for. The experimenter runs in its own process and sees only
  instrument readings. The baseline (MFMP practice) claims an effect in half the null scenarios.
- [examples/toy-regression.yaml](examples/toy-regression.yaml): a plumbing smoke test.

## Safety and cost

- **Spend.** `events.jsonl` logs every model call with its token counts. `scietwo show`
  reports the total against `run_budget_usd`. On the Claude Code backend the figure is Claude
  Code's estimate, since a subscription is not charged per call. The coding agent's calls are
  capped individually (`coder_call_budget_usd`). A hard stop on the whole run is on the
  roadmap.
- **The coding agent is not sandboxed.** The later stages run Claude Code with edit and Bash
  access inside a copy of the baseline. A copy is not a sandbox, so run untrusted baselines
  in a container or VM. `seeds` runs no code.

## Roadmap

In dependency order:

1. idea evaluation with a coding agent (§3.2);
2. evolution and selector (§3.3);
3. ablation (§3.4);
4. draft, review and rebuttal (§3.5), then an integrity audit of citations and method-code
   consistency;
5. meta-review (§3.6).

These can be built in any order: web-search novelty checking, optional human approval gates
before expensive stages, and a spend ledger with a hard stop.

## Test

```sh
uv run pytest -q
```

Tests use a fake LLM and never call Claude.

## Credit

The method is from *ScientistTwo: Pioneering the Human Knowledge Frontier with Autonomous
AI* by Nam, Yoon, Pan, Wang, Meng, Ranganathan and Pfister (Google Cloud AI Research,
arXiv:2609.19644, 2026). scietwo is an independent rebuild and is not affiliated with the
authors.

## Licence

[MIT](LICENSE).
