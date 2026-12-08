# scietwo — agent notes

Rebuild of ScientistTwo (arXiv:2609.19644). Read `docs/DESIGN.md` before changing a stage:
it maps every stage to its section of the paper and lists where we deliberately differ.

- Issues live in the `stw-` beads workspace (`~/beads/scietwo/.beads`). Epic `stw-f06`.
- Every stage is `scietwo.stage.stage()` (Listing 1). New stages go in `scietwo/stages/`, use
  pydantic schemas for every agent answer, and log through `Run.log` — never print-only.
- Budget defaults in `config.Budgets` cite Appendix A.2. Mark any value the paper does not
  state as "ours".
- Critics compare numbers from the problem's results file, never the coding agent's own claims.
- Runs go to `~/scietwo-runs/`, outside the repo. Do not move them into the repo: the global
  worktree guard would deny the coding agent's edits there.
- Tests use `tests/conftest.py::FakeLLM`; no test may call the real API or `claude`.
  Run `uv run pytest -q`.
- Model IDs: default `claude-opus-5-5`. Do not lower a role's model without the user's say-so.
