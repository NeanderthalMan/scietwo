# scietwo — agent notes

Rebuild of ScientistTwo (arXiv:2609.19644). Read `docs/DESIGN.md` before changing a stage:
it maps every stage to its section of the paper and lists where we deliberately differ.

- The maintainer tracks work in a private beads workspace (prefix `stw-`; epics `stw-f06`
  for the stages, `stw-cb9` for public-readiness polish). Outside contributors: use GitHub issues.
- Every stage is `scietwo.stage.stage()` (Listing 1), except the §3.3 round loop, which has no
  critic of its own. New stages go in `scietwo/stages/`, use
  pydantic schemas for every agent answer, and log through `Run.log` — never print-only.
- Budget defaults in `config.Budgets` cite Appendix A.2. Mark any value the paper does not
  state as "ours".
- Critics compare numbers from the problem's results file, never the coding agent's own claims.
  A score comes only from `stages.evaluate.measure`, which runs the benchmark command itself;
  later stages that need a number must call it rather than read `CoderResult.results`.
- Runs go to `~/scietwo-runs/`, outside the repo. Do not move them into the repo: the coding
  agent must edit a plain directory, not a git checkout whose hooks or edit guards (the
  maintainer's worktree guard, for one) would block it.
- Tests use `tests/conftest.py::FakeLLM`; no test may call the real API or `claude`.
  Run `uv run pytest -q`.
- Model IDs: default `claude-opus-5-5`. Do not lower a role's model without the user's say-so.
