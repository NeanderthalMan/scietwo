# scietwo

A local, budget-capped rebuild of the **ScientistTwo** autonomous research loop
([arXiv:2609.19644](https://arxiv.org/abs/2609.19644)) on Claude. You give it a problem
and a runnable baseline. It finds the baseline's weaknesses, proposes ideas, tests them on a
benchmark slice and then the full benchmark, evolves ideas from what worked and what failed,
ablates the winner, and writes it up behind a simulated review.

**Status: M0.** The core and the first stage (limitations + seed ideas) work. The later
stages are tracked as beads (`stw-f06.*`). See [docs/DESIGN.md](docs/DESIGN.md).

## Setup

```sh
uv sync
```

Every agent runs through headless Claude Code (`claude -p`) by default, so all you need is
Claude Code installed and logged in. A claude.ai subscription works, and its usage limits
apply. To call the Messages API instead (Console credits, adaptive thinking, server-side
refusal fallback), set `llm_backend: api` in the config or pass `--backend api`, and sign in
with `ant auth login` (or set `ANTHROPIC_API_KEY`).

## Use

```sh
uv run scietwo new examples/toy-regression.yaml          # prints the run directory
uv run scietwo seeds ~/scietwo-runs/<run>                 # limitations + ranked seed ideas
uv run scietwo show  ~/scietwo-runs/<run>                 # artifacts and spend
```

A problem file names the baseline directory, a fast `subset_cmd`, a `full_cmd`, the metrics
and the rules. Both commands must write `{metric: value}` JSON to `results_file`. See
[examples/toy-regression.yaml](examples/toy-regression.yaml) (a plumbing smoke test) and
[examples/tsp-heuristic.yaml](examples/tsp-heuristic.yaml): a nearest-neighbour TSP baseline
under a 1 s limit per instance, whose fixes are textbook, so you can tell by eye whether the
limitations and novelty scores make sense. Budgets and the model for each
agent role are set in a config file: [examples/config.example.yaml](examples/config.example.yaml).

Runs are written to `~/scietwo-runs/`, outside the repo.

## Test

```sh
uv run pytest -q
```
