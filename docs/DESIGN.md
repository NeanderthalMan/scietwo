# scietwo design

A local rebuild of **ScientistTwo** (Nam, Yoon, Pan, Wang, Meng, Ranganathan, Pfister;
Google Cloud AI Research. *ScientistTwo: Pioneering the Human Knowledge Frontier with
Autonomous AI*, arXiv:2609.19644, 17 Sep 2026). The paper released no code, so
everything here is rebuilt from its text: Section 3 (method), Listing 1, Table 1, Appendix A.2.

## What the paper does

Given a problem G plus a runnable state-of-the-art (SOTA) baseline, a fixed pipeline of agents produces a better method, its
code and a paper. Every stage is the same loop (Listing 1):

```
candidate -> critic -> accept | refine(candidate, feedback) | reject      (capped rounds)
```

| § | Stage | Candidate | Critic asks | Refine |
|---|---|---|---|---|
| 3.1 | Limitations | set of SOTA weaknesses | enough to guide a novel improvement? | add missing ones |
| 3.1 | Seed ideas | ideas, scored for novelty | is it novel? | add more novel ideas |
| 3.2 | Subset test | idea → code → subset results | better than reproduced baseline? Bad / Good / Engineer | engineering loop |
| 3.2 | Full set | Good idea on whole benchmark | better than the original SOTA? | engineering loop |
| 3.3 | Evolution | 1 evolved + 1 unevaluated seed per round | (each goes through 3.2) | evolve from all traces, failures included |
| 3.3 | Selector | best of the Good ideas | n/a | n/a |
| 3.4 | Ablation | N_p component ablations | is the gain attributable to the mechanism? | refine; keep only if strictly better |
| 3.5 | Draft + review | manuscript | review score ≥ 8? | rebuttal *experiments*, then revise |
| 3.6 | Meta-review | manuscript + reviews | meets the venue bar? | refine the idea, redo 3.4–3.5 |

Budgets used in the paper (A.2): 16 limitation rounds; 2 ideas per round (1 seed + 1
evolved); 4 rounds max, stop at 4 Good ideas; engineering ≤ 2 rounds; ablation refine ≤ 1;
review ≤ 2 rounds, stop at 8; meta refine ≤ 1. Novelty uses 2 search-retrieved papers.
Models: Gemini 3.6 Flash for every agent except the coding-heavy ones (idea experiments,
ablations, rebuttal, draft enhancer), which ran Claude Code with Opus 4.8.

Paper results worth keeping in mind:
- 86/107 problems improved; **mean gain 25.2% but median 7.7%**. A few large wins pull up the mean.
- About **2.5 days and $3,765 per problem**, mostly spent in idea refinement and the review loops.
- Removing the integrity refinement agents brought back 19 hallucinated citations and 11/50
  method-code mismatches (Table 7). Those agents carry the system.
- The ablation critic rejected a 5-of-6-metric win because the gain came from EMA + label smoothing,
  not the proposed mechanism (App. B). Attribution is the part that separates this from AutoSOTA's
  config tweaks.
- Review scores are mostly from ScholarPeer, **the same reviewer used inside the loop**.
  Only the held-out Stanford reviewer and the 9-person human study tell you anything.

## How scietwo differs, and why

| Paper | scietwo | Why |
|---|---|---|
| Cloud VMs, ~$3.8k/run | Your machine; a per-call `--max-budget-usd` on the coding agent, and a `run_budget_usd` that `scietwo show` reports spend against (a hard stop at that figure is on the roadmap, not built) | personal use; spend must be bounded |
| Gemini Flash + Claude Code | Claude everywhere; model per role in config | one provider; roles can be lowered to Sonnet/Haiku to cut cost |
| API calls per agent | Default `llm_backend: claude-code`: every agent is a lean `claude -p --json-schema` call (no tools, MCP, settings or saved session) | runs on a claude.ai subscription with no Console credits; `api` remains for adaptive thinking and the refusal fallback |
| Target: an ICLR-style paper | Target: a verified improvement + write-up | the improvement is what matters for our own problems |
| Fully autonomous | Optional human approval gates before expensive stages (planned) | cheap ideas first, approve before spending on the full set |
| ScholarPeer in loop and in eval | The in-loop reviewer and the reporting reviewer must differ | avoid grading the loop with its own judge |
| A Baseline Coder agent reproduces the SOTA on the subset | scietwo runs `subset_cmd` on a copy of the baseline; the coding agent is called only if that fails | a baseline that already runs needs no agent, and no spend |
| Critics read the experiment results | After each coding call scietwo deletes the results file and runs the command itself; critics see only that measurement, with the agent's summary marked unverified | the results contract below |
| Full-set critic compares with the published SOTA | It compares with the baseline measured by `full_cmd` on this machine, once, when the first idea gets that far | both numbers come from the same harness and hardware |
| The critic alone decides Good | Good also needs a strictly better primary metric; otherwise the verdict is overruled to Engineer | a number is cheaper to trust than a judgement |
| (not stated) | `protected_files` are restored from the baseline before each measurement | an agent that edits the harness should not get a score from it |
| Each round tests one seed and one evolved idea (order not stated) | The seed goes first | the evolver then always has that round's result to read |
| A Selector picks the best Good idea | A ranking on the primary metric measured by `full_cmd`; no agent | the numbers are already comparable, so a judgement adds nothing but risk |
| Ablations (benchmark slice not stated) | On the full benchmark, after re-running the method once | the full set is what the method won on; the re-run shows the critic how large chance differences are |
| Refine from ablation, keep only if strictly better | Kept only if it beats both the method's selection number and its re-run | a noisy benchmark should not promote a refinement on luck |
| A Draft Enhancer agent improves the draft | None: result and ablation tables are generated from the pipeline's measurements and inserted at `{{RESULTS}}` / `{{ABLATIONS}}` | the numbers in a paper should not pass through a model |
| Rebuttal experiments are run by the coder | The coder sets each one up and names its command in `experiment.json`; scietwo runs the command and the reviser sees only that measurement | the results contract, extended to experiments the benchmark does not cover |
| ScholarPeer reviews in the loop and is also the reported score | A separate final reviewer (own prompt, no rebuttal history) gives the reported score; same model unless `final_reviewer` is configured | avoid grading the loop with its own judge |
| Workspaces on VMs | Copies of the baseline under `~/scietwo-runs/<run>/work/` | outside any git checkout, so the coder edits a plain directory that no repo hook or edit guard can block |

## Code map

| File | Role |
|---|---|
| `scietwo/stage.py` | Listing 1, plus `keep_last_on_exhaust` (limitations keep the set when the cap hits) |
| `scietwo/config.py` | `Budgets` (paper defaults), `Models` (model per role), `Config` |
| `scietwo/problem.py` | the human's input: statement, SOTA, baseline dir, subset/full commands, metrics, rules |
| `scietwo/state.py` | run directory, `events.jsonl` (append-only), artifacts, spend total |
| `scietwo/llm.py` | structured-output calls for non-coding agents: `ClaudeCodeLLM` (`claude -p`, default) or `ClaudeLLM` (Messages API, refusal fallback); spend logging |
| `scietwo/coder.py` | headless `claude -p` in a workspace copy, budget-capped; reads the results file |
| `scietwo/stages/seeds.py` | §3.1 limitation extractor/verifier, idea generator, novelty checker |
| `scietwo/stages/evaluate.py` | §3.2 baseline reproduction, `measure`, subset and full critics with the engineering loop, traces |
| `scietwo/stages/evolve.py` | §3.3 the round loop, the Idea Evolver, the selector |
| `scietwo/stages/ablate.py` | §3.4 ablation planner, coder and critic, the one refinement, `code_diff` |
| `scietwo/stages/write.py` | §3.5 drafter, reviewer, rebuttal experiments, reviser, final reviewer; the evidence pack and generated tables |
| `scietwo/stages/meta.py` | §3.6 meta-reviewer, the review-driven refinement, the re-run of 3.4–3.5, `<run>/final/` |
| `scietwo/stages/audit.py` | Table 7 integrity audit: score re-run, spec and claims auditors, OpenAlex/Crossref reference check, method-code auditor, corrector, `<run>/verified/` |

### Traces

§3.2 leaves one trace per idea, the paper's (h, E, C, d, r). The mapping to
`evaluate.Trace` is our reading of that tuple:

| Paper | Field | Holds |
|---|---|---|
| h | `idea` | the idea as proposed, plus `origin` (seed or evolved) |
| E | `experiments` | every attempt: phase, engineering round, the measurement, the verdict and why |
| C | `workspace` | the directory with the idea's code |
| d | `decision` | `good` only if it won on the full benchmark, else `bad`; `reached` says how far it got |
| r | `reasoning` | the last verdict's reasoning |

Each phase is one `stage()` call with `engineer_rounds + 1` rounds: a verdict on the first
attempt and one after each engineering round. An idea still at Engineer after the last
round is discarded.

### Evolution

`evolve.run_evolution` is the one stage that is not a `stage()` call: §3.3 has no critic of
its own, since every idea it produces is judged by §3.2. It is a loop over rounds whose
position (`artifacts/evolution.json`) is saved after every step, including an evolved idea
that has been proposed but not yet tested. The evolver's prompt is built by
`evolve.trace_text` from every trace, good and bad. An evolved idea's trace records its
`parents`, the tried ideas the evolver said it builds on.

### Ablation

`ablate.run_ablation` is one `stage()` call with `ablation_refine + 1` rounds. The critic is
the whole of one round (re-run the method, plan, code and measure each ablation, judge), and
`refine` is the Idea Refiner plus one coding call. The report is saved after every step, and
both functions replay from it, so a re-run skips finished work; that replay logs the stage's
earlier rounds again in `events.jsonl`. A refinement that is not strictly better ends the
stage with the original method, judged not attributable.

### Write-up

`write.run_write` is one `stage()` call with `review_rounds` rounds: the critic is the
in-loop reviewer, and `refine` runs the requested rebuttal experiments and the reviser. As
in ablation, there is no refine after the last review, so the final manuscript is always
one a reviewer has read. The report (`artifacts/paper.json`) is saved after every step and
replayed. The evidence pack (`write.evidence`) is the only thing the drafter and reviser
learn the results from; the reviewers see only the rendered manuscript.

### Meta-review

`meta.run_meta` is one `stage()` call with `meta_refine + 1` rounds. Its candidate is a
`Version`: a method plus the names of its ablation and paper artifacts, `ablation`/`paper`
for the first pass and `ablation-meta<k>`/`paper-meta<k>` after the k-th refinement.
`run_ablation` and `run_write` take those names, so a revision is ablated and written up
without touching the first pass, and each resumes on its own. The critic is the
meta-reviewer. `refine` is the Idea Refiner plus one coding call (the paper gives both to
its Full-Set Engineering Agent), then the full-set comparison, which replaces the paper's
Result Comparison Agent with measured numbers. A revision must beat the method's number and
a same-round re-run of it; if it does not, the next round rejects and the previous paper
stands, as in §3.6.

### Integrity audit

The paper gets integrity from three refinement agents that work during writing, and
measures it with the post-hoc CoE audit (Meng et al., 2026). `audit.run_audit` does both
after the fact, on the final paper. It runs two code checks once: a `measure` re-run within
`audit_score_tolerance` of the paper's number, and a spec auditor over the code diff. A
failure in either ends the audit, since rewriting cannot fix code. Then comes one `stage()`
call with `audit_rounds` rounds. The critic runs the claims auditor, the citation
extractor with an index lookup (OpenAlex, then Crossref once OpenAlex's keyless daily
allowance is spent; cached in the report; injectable as `lookup`, faked in tests), and the
method-code auditor. `refine` is the corrector. The paper is released to `verified/` only
on a pass. The model-based auditors read the diff rather than run the coding agent over the
repository as the paper does, a cost choice that a later version could revisit.

### The results contract

A problem's `subset_cmd` and `full_cmd` must write `{metric: value}` JSON to
`results_file` in the working directory. Every critic compares runs through that file, never
through the agent's own claims. `evaluate.measure` is the only place a score comes from: it
restores `protected_files`, deletes any existing results file, runs the command and reads
what it wrote. That is also what the score-verification audit will re-check.

### Safety of the coding agent

The coder runs `claude -p` with `--permission-mode acceptEdits` and `Bash` allowed, inside a
copy of the baseline. That is not a sandbox: an experiment can touch anything your user can.
For untrusted baselines, run scietwo inside a container or VM. `coder_bare: true` skips your
global hooks and CLAUDE.md for coder calls but needs `ANTHROPIC_API_KEY`.

## Roadmap

Done: the core (config, run state, the stage loop, the LLM and coding-agent wrappers), the
§3.1 seeds stage, §3.2 idea evaluation, §3.3 evolution with its selector, §3.4 ablation,
§3.5 draft, review and rebuttal, §3.6 meta-review, and the integrity audit.

Independent of that order: human approval gates, web-search novelty checking, and a spend
ledger with a hard stop at `run_budget_usd`.
