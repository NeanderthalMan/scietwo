"""Run configuration: stage budgets and which model plays which role.

Budget defaults are the paper's own (ScientistTwo, arXiv 2609.19644, Appendix A.2)
wherever the paper states one; the rest are marked as our choice.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

DEFAULT_MODEL = "claude-opus-5-5"


class Budgets(BaseModel):
    # --- Section 3.1: limitations and seed ideas ---
    limitation_rounds: int = 16  # paper: "extract limitations for a maximum of 16 rounds"
    n_seed: int = 8  # ours: the paper does not state N_seed
    novelty_refs: int = 2  # paper: "retrieves two reference papers"

    # --- Section 3.2 / 3.3: evaluating and evolving ideas ---
    engineer_rounds: int = 2  # paper: engineering refinement "at most two rounds"
    subset_timeout_s: int = 30 * 60  # ours: wall-clock limit on one subset_cmd run
    full_timeout_s: int = 6 * 3600  # ours: wall-clock limit on one full_cmd run
    evolve_rounds: int = 4  # paper: K, "up to four rounds"
    success_target: int = 4  # paper: S, stop "once four successful ideas are obtained"
    seeds_per_round: int = 1  # paper: each round = one seed idea ...
    evolved_per_round: int = 1  # ... plus one evolved idea

    # --- Section 3.4: ablations ---
    ablation_plans: int = 5  # ours: generated papers report 5-6 ablations
    ablation_refine: int = 1  # paper: refine from ablation "at most once"

    # --- Section 3.5 / 3.6: review ---
    review_rounds: int = 2  # paper: peer review "at most two rounds"
    review_accept_score: float = 8.0  # paper: stop early at a score of 8
    rebuttal_experiments: int = 3  # ours: experiments run per review round, at most
    meta_refine: int = 1  # paper: review-based refinement "at most once"

    # --- Integrity audit (Table 7) ---
    audit_rounds: int = 2  # ours: manuscript audits, with a correction between each
    audit_score_tolerance: float = 0.01  # ours: relative gap allowed between the paper and a re-run

    # --- Spend (ours; the paper's runs averaged ~$3,765) ---
    run_budget_usd: float = 150.0
    coder_call_budget_usd: float = 8.0  # passed to `claude -p --max-budget-usd`


class Models(BaseModel):
    """Model per agent role. Any role not listed uses `default`.

    The paper ran cheap Gemini Flash for every non-coding agent and kept the
    strong model for coding, ablation, rebuttal and draft enhancement. Lowering a
    critic/extractor role here is the main cost lever.
    """

    default: str = DEFAULT_MODEL
    effort: str = "high"
    roles: dict[str, str] = Field(default_factory=dict)
    coder: str | None = None  # None = whatever `claude` is configured to use

    def for_role(self, role: str) -> str:
        return self.roles.get(role, self.default)


class Config(BaseModel):
    runs_dir: Path = Path("~/scietwo-runs").expanduser()
    budgets: Budgets = Field(default_factory=Budgets)
    models: Models = Field(default_factory=Models)
    # How the non-coding agents call Claude. claude-code: headless `claude -p` on Claude
    # Code's login (a claude.ai subscription works). api: the Messages API, which needs
    # Console credits (ant auth login or ANTHROPIC_API_KEY) but adds adaptive thinking
    # and the server-side refusal fallback.
    llm_backend: Literal["claude-code", "api"] = "claude-code"
    coder_bare: bool = False  # `claude --bare` needs ANTHROPIC_API_KEY; off = use your normal login
    coder_allowed_tools: list[str] = Field(
        default_factory=lambda: ["Read", "Edit", "Write", "Glob", "Grep", "Bash"]
    )

    @classmethod
    def load(cls, path: Path | None) -> "Config":
        if path is None or not Path(path).exists():
            return cls()
        data = yaml.safe_load(Path(path).read_text()) or {}
        cfg = cls.model_validate(data)
        cfg.runs_dir = Path(cfg.runs_dir).expanduser()
        return cfg
