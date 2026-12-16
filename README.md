# scietwo

A local, budget-capped rebuild of the **ScientistTwo** autonomous research loop
([arXiv:2609.19644](https://arxiv.org/abs/2609.19644)), running on Claude.

You give it a problem and a runnable baseline. The full loop described in the paper:

1. finds the baseline's weaknesses;
2. proposes ideas that address them and checks each one for novelty;
3. tests ideas on a fast benchmark slice, then on the full benchmark;
4. evolves new ideas from what worked and what failed;
5. ablates the winner to check the gain really comes from the idea;
6. writes it up and puts it through a simulated review;
7. has a meta-reviewer decide whether the paper meets the bar, and if not, revises the
   method once and redoes 5 and 6;
8. audits the final paper against its code, its measurements and the literature, and
   releases it only if it passes.

The paper released no code, so everything here is rebuilt from its text.
[docs/DESIGN.md](docs/DESIGN.md) maps each part to its section of the paper and lists where
scietwo deliberately differs.

## Status: what works today

**Every stage of the paper's loop works: seed ideas, testing an idea against your
benchmark, evolving new ideas from the results, ablating the winner, writing it up with a
simulated review, and the meta-review.** scietwo can propose ideas, have a coding agent
implement and measure them, propose further ideas from what worked and what failed, name
the best one, check that its gain comes from its idea, draft a paper that goes through
review and rebuttal experiments, and revise the method once if a meta-reviewer finds it
short of the bar. An integrity audit then checks the final paper and releases it only if it
passes.

| Stage (paper §) | State |
|---|---|
| Limitations of the baseline (3.1) | ✅ works |
| Seed ideas with a novelty critic (3.1) | ✅ works (novelty is judged from the model's own knowledge; no web search yet) |
| Subset → full-set testing with a coding agent (3.2) | ✅ works, one idea at a time (`scietwo evaluate`) |
| Evolution and selection (3.3) | ✅ works (`scietwo evolve`) |
| Ablation (3.4) | ✅ works (`scietwo ablate`) |
| Draft, review, rebuttal (3.5) | ✅ works (`scietwo write`) |
| Meta-review and review-driven refinement (3.6) | ✅ works (`scietwo meta`) |
| Integrity audit (Table 7) | ✅ works (`scietwo audit`) |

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
limitations and proposed 8 ideas in 18 model calls on `claude-opus-5-5`. For non-specialists,
[TSP-plain-summary.pdf](examples/tsp-heuristic/TSP-plain-summary.pdf) explains it in plain language.
[examples/lenr-mfmp/runs/20261208-224007-seeds/](examples/lenr-mfmp/runs/20261208-224007-seeds/)
is the same stage on an open science problem with no code at all: a path toward a decisive
low-energy nuclear reactions (LENR) result in the Martin Fleischmann Memorial Project's
experiments. It found 15 limitations and 8 research directions (novelty 3.5–6), written up in
[LENR-research-directions-MFMP.pdf](examples/lenr-mfmp/LENR-research-directions-MFMP.pdf).
[examples/lenr-sim/runs/20261211-095410-full/](examples/lenr-sim/runs/20261211-095410-full/)
takes the runnable version of that problem through every stage, seeds to meta-review, for
$18.71. The selected method raised `decisive_score` from −2.21 (MFMP practice) to 0.833 with
no false claims on the benchmark's nulls, and the meta-reviewer accepted its paper. The whole LENR
workpackage, with independent re-scoring and a stress test of the result, is analysed in
[LENR-workpackage-analysis.pdf](examples/lenr-sim/LENR-workpackage-analysis.pdf). It opens with
a three-page plain-language summary; the technical analysis follows as Part 2.
Three more seeds-only problems come from archaeology: whether the coasts drowned after the
last Ice Age were ever searched properly
([NeanderthalMan/sunken-coastlines](https://github.com/NeanderthalMan/sunken-coastlines), now its own private repo), whether the first cities were
re-founded by people displaced by the rising sea
([examples/coastal-relocation/](examples/coastal-relocation/)), and how to test a claim of
submerged ruins fairly ([examples/submerged-features/](examples/submerged-features/), the Salmedina
Shoal first). All three are written up in
[drowned-coasts-research-directions.pdf](https://github.com/NeanderthalMan/sunken-coastlines/blob/main/sunken-coastlines/drowned-coasts-research-directions.pdf),
and the Submerged Feature Assessment Protocol is drafted, for the Salmedina Shoal, as a pre-registration in
[protocol.md](examples/submerged-features/protocol.md).
Two of them also have runnable simulators, calibrated on a catalogue of 53 real drowned sites,
each taken through a full loop run. [examples/trawl-survey-sim/](examples/trawl-survey-sim/)
asks where to look on a drowned shelf from what trawlers bring up; its run
([README](examples/trawl-survey-sim/runs/20261215-135455-loop/README.md)) became the
field protocol [trawl-survey-protocol.md](https://github.com/NeanderthalMan/sunken-coastlines/blob/main/sunken-coastlines/trawl-survey-protocol.md).
[examples/submerged-features-sim/](examples/submerged-features-sim/) asks for a fair verdict on a
claimed submerged structure; its run
([README](examples/submerged-features-sim/runs/20261215-145916-loop/README.md)) raised the score
from −1.67 to +0.33, and to +0.42 with no wrong verdicts after one gate we added. It supplies Steps 2–3 and the verdict rule of
the Submerged Feature Assessment Protocol.

**How to read the results:**

- **Expect low novelty on well-studied problems.** On the TSP example every idea scored 2–3,
  with the right citations (Johnson & McGeoch, LKH, GPX, Guided Local Search…). That is the
  critic working: those fixes are textbook. A score means something only relative to how
  well mapped the field is.
- **Ideas are hypotheses, not results.** `seeds` codes and measures nothing. Treat its output
  as a researched brainstorm with a sceptic attached, and use `scietwo evaluate` to test one.
- **Novelty is judged from what the model already knows.** It can miss recent or obscure
  work, so check the closest-prior-work citations before relying on a high score.
- **No tools.** Each call is one structured answer from Claude. It does not browse, read
  files or run anything. A run takes a few minutes.

### Problems with no benchmark

`seeds` never runs the benchmark commands. You can use it on a problem with nothing to run
yet, such as an experimental-physics question, by giving placeholder `subset_cmd` and
`full_cmd` values. `evaluate` needs real commands.

## What to expect from `scietwo evaluate`

`evaluate` takes the most novel seed idea that has not been tested yet and puts it through
the paper's §3.2:

1. **Baseline.** The baseline is copied into the run and `subset_cmd` is run on it. That
   number is what every idea is compared with. The coding agent is called only if the
   command does not run as given.
2. **Subset.** A coding agent (headless Claude Code) implements the idea in a copy of the
   baseline. scietwo then runs `subset_cmd` itself and a critic answers **good**, **bad** or
   **engineer**. Engineer means the idea has not had a fair test (a crash, a bug, a limit
   overrun): the agent gets the critic's notes and tries again, up to 2 times.
3. **Full set.** A good idea is run on `full_cmd` and judged the same way, against the
   baseline measured on `full_cmd`. A bad idea never reaches this step.

Each idea ends as **good** (it beat the baseline on the full benchmark) or **bad**, with a
trace saved to `artifacts/traces.json`: the idea, every measurement and verdict, the reason,
and the directory holding its code (`<run>/work/idea-<title>/`).

Three checks keep a score honest:

- **Only scietwo's own measurement counts.** After every coding call it deletes the results
  file and runs the benchmark command again. The critic is shown those numbers, and the
  agent's own summary only as an unverified account.
- **The harness is put back.** Files listed in `protected_files` are restored from the
  baseline before each measurement, and the critic is told if the agent had changed one.
- **Good needs a measured win.** A critic that says good when the primary metric is not
  strictly better than the baseline's is overruled.

These do not make a result tamper-proof. An agent can still break a rule in a file that is
not protected, and nothing yet re-checks rule compliance after the fact; that audit is on
the roadmap.

**Cost.** One idea makes between 1 and 5 coding-agent calls, each capped at
`coder_call_budget_usd` (default $8), plus a few critic calls. `evaluate` tests one idea per
invocation unless you pass `--count`.

## What to expect from `scietwo evolve`

`evolve` runs the paper's §3.3 loop on top of `evaluate`. Each round tests two ideas:

1. the next untested seed idea;
2. one **evolved** idea. An evolver reads every attempt so far, with its measured numbers
   and the critic's reasoning, and proposes a new idea that builds on what worked or fixes
   what a failure showed. Failed attempts are read too.

It stops after 4 rounds, or as soon as 4 ideas are good (`evolve_rounds` and
`success_target` in the config). It then ranks the good ideas by the primary metric measured
on the full benchmark and saves the winner to `artifacts/selection.json`.

- Ideas you already tested with `evaluate` count towards the 4 good ideas and are read by
  the evolver.
- `--rounds 1` works on one round and pauses, so you can look before spending more.
- The loop saves its place after every step. If it stops part-way, run it again: it
  continues with the same evolved idea rather than asking for a new one.
- Evolved ideas are not scored for novelty.
- If no idea beats the baseline on the full benchmark, the selection has no winner and
  says so.

**Cost.** A round is two ideas, so 2 to 10 coding-agent calls at up to
`coder_call_budget_usd` each. A full default run is up to 8 ideas.

## What to expect from `scietwo ablate`

`ablate` takes the method `evolve` selected and asks whether its gain comes from the idea
or from generic parts any competent implementation would add (more local search, using the
whole time budget, a standard trick). It follows the paper's §3.4:

1. The method is re-run once on the full benchmark. The gap between its two runs shows how
   much a number moves by chance.
2. A planner names the idea's core mechanism and plans 5 ablations (`ablation_plans`), each
   removing or replacing one part. It reads a diff of the code, not only the idea's text.
   At least one ablation removes the core mechanism and keeps the generic parts.
3. The coding agent makes each ablation in its own copy of the method, and scietwo
   measures every copy on the full benchmark.
4. A critic decides whether the gain is **attributable** to the mechanism.

If it is not, the idea is refined once (`ablation_refine`): a refiner rewrites it so its own
mechanism should carry the gain, and the coding agent implements that. The refinement is
kept only if it beats both of the method's measurements, and a kept refinement is ablated
in turn.

The report goes to `artifacts/ablation.json`. A result of "not attributable" does not undo
the measured win: the method still beats the baseline, but the write-up cannot credit the
idea for it.

**Cost.** One coding-agent call and one full-benchmark run per ablation, so about 5 calls
per round and up to 11 with a refinement. Every step is saved, so if it stops, run it again.

## What to expect from `scietwo write`

`write` drafts a paper about the method `ablate` ended with and puts it through the
paper's §3.5 review loop:

1. A drafter writes the paper from the evidence: the problem, the limitations, every idea
   tested, the measured results, the ablations and their verdict, and a diff of the code.
2. A reviewer scores it from 1 to 10 and may ask for up to 3 experiments
   (`rebuttal_experiments`). At 8 or more (`review_accept_score`) the loop stops.
3. Below 8, the coding agent sets up each requested experiment in a copy of the method and
   names the command that runs it. scietwo runs that command itself, and a reviser revises
   the paper from what it measured. Then it is reviewed again, up to 2 reviews in all
   (`review_rounds`).
4. A separate final reviewer, with its own prompt and no view of the rebuttal, scores the
   finished paper. That is the score to quote. The in-loop reviewer's score only tells you
   whether the loop stopped early.

Output goes to `<run>/paper/`: `paper.md`, `reviews.md` (every review, rebuttal experiment
and response) and `final-review.md`.

How the paper is kept honest:

- **Its tables are scietwo's.** The drafter writes prose around `{{RESULTS}}` and
  `{{ABLATIONS}}` markers, and scietwo fills them with its own measurements, so a number in a
  table cannot be invented.
- **Ablation verdicts are carried through.** If ablation found the gain is not the idea's,
  the drafter is told to say so in the abstract and conclusion.
- **No invented citations.** The drafter may only name prior work the novelty checker
  listed, and writes `[citation needed]` otherwise. Those names are themselves unchecked,
  and nothing yet verifies the prose against the tables; that is the integrity audit on the
  roadmap.

The final reviewer uses the same model as the in-loop one unless you give the
`final_reviewer` role a different model in the config. Do that if you want the score to
mean more.

**Cost.** A handful of model calls, plus one coding-agent call per rebuttal experiment
(up to 3 per review round).

## What to expect from `scietwo meta`

`meta` is the paper's §3.6. A meta-reviewer reads the finished paper, the in-loop reviews
with the responses, the final review and the measured numbers, and decides:

- **Accept**: the paper meets the bar of a top-tier venue. It is the final paper.
- **Refine**: it has a critical algorithmic or empirical weakness. An idea refiner revises
  the method from the meta-review, the coding agent implements the revision, and scietwo
  measures it on the full benchmark. The revision is kept only if it beats both the
  method's own number and a re-run of the method made in the same round. If it is kept,
  `ablate` and `write` run again on it, and the meta-reviewer reads the new paper. If not,
  the first paper stands.

There is at most one refinement (`meta_refine`). The first pass stays where it was: the
revision's ablation and paper go to `ablation-meta1` and `<run>/paper-meta1/`, and the
paper's results table also lists the method it replaced. Whichever paper ends up final is
copied to `<run>/final/`, with `meta-review.md`.

**Cost.** One model call if the paper is accepted. A kept refinement costs one coding-agent
call, two full-benchmark runs, and then a whole `ablate` and `write` over again.

## What to expect from `scietwo audit`

`audit` runs the paper's four integrity checks (Table 7) on the final paper: the
meta-review's if `meta` ran, otherwise the one `write` produced.

1. **Score verification.** scietwo re-runs the final method's full benchmark and compares
   the result with the paper's number. They must agree within 1% (`audit_score_tolerance`).
   An auditor also checks every number in the prose against the measurements, ablations and
   rebuttal experiments.
2. **Specification compliance.** An auditor reads the code diff from the baseline against
   the problem's rules and looks for metric gaming.
3. **References.** Every cited work is looked up by title in
   [OpenAlex](https://openalex.org), or in [Crossref](https://www.crossref.org) once
   OpenAlex's small daily allowance for keyless use is spent. It must match on title and on
   first author or year. Lookups are cached in the run, so they are not repeated.
4. **Method-code alignment.** An auditor compares what the paper says the method does
   with the code diff.

Checks 1 and 2 are on the code, so a failure there fails the audit at once. Problems in
the text go to a corrector, which fixes the numbers, replaces unverified references with
`[citation needed]` and rewrites the method description to match the code. The corrected
paper is then audited again, up to 2 audits in all (`audit_rounds`).

If every check passes, the paper goes to `<run>/verified/paper.md`. Either way,
`<run>/verified/audit.md` holds the full report, and on failure it says why no paper was
released.

Limits:

- A real work that neither index finds counts as unverified.
- The auditors read the diff from the baseline, cut at 60,000 characters, not the whole
  repository.
- The reference lookup is the one step that sends data off your machine: the titles of
  cited works, sent to OpenAlex or Crossref.

**Cost.** One full-benchmark run and about 4 model calls per audit, plus a corrector call
between audits.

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
uv run scietwo evaluate ~/scietwo-runs/<run>       # code and measure the next untested idea
uv run scietwo evolve ~/scietwo-runs/<run>         # rounds of seed + evolved idea, then the best
uv run scietwo ablate ~/scietwo-runs/<run>         # does the best method's gain come from its idea?
uv run scietwo write ~/scietwo-runs/<run>          # paper, review, rebuttal experiments, final review
uv run scietwo meta  ~/scietwo-runs/<run>          # meta-review; revise the method once if it falls short
uv run scietwo audit ~/scietwo-runs/<run>          # integrity audit; releases verified/paper.md if it passes
uv run scietwo show  ~/scietwo-runs/<run>          # artifacts and spend so far
```

`seeds` saves after every idea. If it stops part-way (a usage limit, a timeout), run the
same command again: it keeps the limitations and the ideas already saved and generates
only the rest. `seeds --fresh` discards them and starts over.

`evaluate` saves a trace after every idea, so running it again moves on to the next one.
`--count 3` tests three ideas in a row; `--idea 5` tests the fifth idea in the `seeds` list.
An idea that was interrupted part-way starts again in a new workspace.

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
| `protected_files` | optional benchmark harness files, relative to `baseline_dir`. `evaluate` restores them from the baseline before every measurement. |

The results file is the contract: critics compare runs only through it, never through an
agent's own claims about its results. `evaluate` runs both commands with a shell in the
workspace, so start scietwo from an environment where they work (`uv run` puts this
project's `python` on the path).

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
  instrument readings. The baseline (MFMP practice) claims an effect in half the null scenarios. A full
  run is in `examples/lenr-sim/runs/`.
- [examples/toy-regression.yaml](examples/toy-regression.yaml): a plumbing smoke test.

## Safety and cost

- **Spend.** `events.jsonl` logs every model call with its token counts. `scietwo show`
  reports the total against `run_budget_usd`. On the Claude Code backend the figure is Claude
  Code's estimate, since a subscription is not charged per call. The coding agent's calls are
  capped individually (`coder_call_budget_usd`). Nothing stops a run at `run_budget_usd`
  yet, so `evolve`, or `evaluate --count` with a large number, can pass it. A hard stop is
  on the roadmap.
- **The coding agent is not sandboxed.** `evaluate` runs Claude Code with edit and Bash
  access inside a copy of the baseline, and runs the benchmark commands and whatever code the
  agent wrote. A copy is not a sandbox, so run untrusted baselines in a container or VM.
  `seeds` runs no code.

## Roadmap

Every stage of the paper is built. Still to come, in any order: web-search novelty
checking, optional human approval gates before expensive stages, and a spend ledger with a
hard stop.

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
