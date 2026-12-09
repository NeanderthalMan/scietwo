from __future__ import annotations

import json
import subprocess
from pathlib import Path

from pydantic import BaseModel

from scietwo.coder import ClaudeCodeAgent, fresh_workspace
from scietwo.config import Config
from scietwo.llm import strict_schema
from scietwo.problem import Problem
from scietwo.stage import Judgement, Verdict, stage


# ---------- stage loop (Listing 1) ----------
def test_stage_accepts_after_refinement(run):
    verdicts = iter([Judgement(Verdict.REFINE, "more"), Judgement(Verdict.ACCEPT)])
    res = stage("t", 1, lambda c: next(verdicts), lambda c, fb: c + 1, max_rounds=5, run=run)
    assert res.value == 2 and res.rounds == 2 and res.accepted
    assert [e["verdict"] for e in run.events("stage.t.round")] == ["refine", "accept"]


def test_stage_reject_discards(run):
    res = stage("t", 1, lambda c: Judgement(Verdict.REJECT, "bad"), lambda c, fb: c, max_rounds=5)
    assert res.value is None and res.rounds == 1


def test_stage_exhaustion_discards_by_default_and_skips_wasted_refine():
    refines = []
    res = stage("t", 0, lambda c: Judgement(Verdict.REFINE), lambda c, fb: refines.append(c) or c + 1, max_rounds=3)
    assert res.value is None and len(refines) == 2  # no refine after the final verdict


def test_stage_exhaustion_can_keep_last_refinement(run):
    res = stage("t", 0, lambda c: Judgement(Verdict.REFINE), lambda c, fb: c + 1, max_rounds=3,
                run=run, keep_last_on_exhaust=True)
    assert res.value == 3 and not res.accepted
    assert run.events("stage.t.exhausted")


# ---------- run state ----------
def test_run_round_trips_problem_config_and_artifacts(run, problem):
    assert run.problem().name == problem.name
    assert run.config().budgets.n_seed == 3
    run.save("thing", {"a": 1})
    assert run.has("thing") and run.load("thing") == {"a": 1}
    run.log("spend.llm", cost_usd=0.25)
    run.log("spend.coder", cost_usd=1.5)
    assert run.spend_usd() == 1.75


def test_problem_load_resolves_baseline_relative_to_file():
    p = Problem.load(Path(__file__).parent.parent / "examples" / "toy-regression.yaml")
    assert p.baseline_dir.is_dir() and (p.baseline_dir / "train.py").exists()
    assert p.primary_metric.name == "rmse"
    assert "lower is better" in p.brief()


def test_config_defaults_match_paper_appendix():
    b = Config().budgets
    assert (b.limitation_rounds, b.engineer_rounds, b.evolve_rounds, b.success_target) == (16, 2, 4, 4)
    assert (b.review_rounds, b.review_accept_score, b.ablation_refine, b.meta_refine) == (2, 8.0, 1, 1)


# ---------- LLM schema ----------
class Inner(BaseModel):
    x: int


class Outer(BaseModel):
    name: str
    items: list[Inner]


def test_strict_schema_closes_every_object():
    s = strict_schema(Outer)
    assert s["additionalProperties"] is False and set(s["required"]) == {"name", "items"}
    assert s["$defs"]["Inner"]["additionalProperties"] is False


# ---------- coding agent ----------
def test_coder_builds_capped_headless_command_and_reads_results(run, problem):
    ws = fresh_workspace(run, problem.baseline_dir, "idea-1")
    seen = {}

    def fake_runner(cmd, cwd, **kw):
        seen["cmd"], seen["cwd"] = cmd, cwd
        (Path(cwd) / "results.json").write_text(json.dumps({"rmse": 0.3}))
        out = {"result": "done", "total_cost_usd": 0.42, "session_id": "s1", "is_error": False}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(out), "")

    agent = ClaudeCodeAgent(["Read", "Bash"], model="claude-opus-5-5", runner=fake_runner)
    res = agent.run(ws, "implement the idea", budget_usd=5, run=run)
    cmd = seen["cmd"]
    assert cmd[:3] == ["claude", "-p", "implement the idea"]
    assert cmd[cmd.index("--max-budget-usd") + 1] == "5.00"
    assert "--bare" not in cmd and seen["cwd"] == ws
    assert res.ok and res.results == {"rmse": 0.3} and res.cost_usd == 0.42
    assert run.spend_usd() == 0.42


def test_claude_code_llm_makes_a_lean_structured_call(run):
    from scietwo.llm import ClaudeCodeLLM
    seen = {}

    def fake_runner(cmd, cwd, input, **kw):
        seen.update(cmd=cmd, cwd=cwd, input=input)
        out = {"is_error": False, "stop_reason": "tool_use", "structured_output": {"name": "n", "items": [{"x": 1}]},
               "total_cost_usd": 0.01, "usage": {"input_tokens": 2, "cache_creation_input_tokens": 1000,
                                                 "output_tokens": 30}, "session_id": "s"}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(out), "")

    llm = ClaudeCodeLLM(run.config().models, run=run, runner=fake_runner)
    res = llm.structured("novelty_checker", "SYS", "the prompt", Outer)
    cmd = seen["cmd"]
    assert res == Outer(name="n", items=[Inner(x=1)])
    assert seen["input"] == "the prompt" and seen["cwd"] == str(run.root)  # prompt on stdin, not argv
    assert cmd[cmd.index("--system-prompt") + 1] == "SYS"
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--setting-sources") + 1] == ""
    assert "--strict-mcp-config" in cmd and "--no-session-persistence" in cmd
    assert json.loads(cmd[cmd.index("--json-schema") + 1])["additionalProperties"] is False
    (ev,) = run.events("spend.llm")
    assert ev["backend"] == "claude-code" and ev["input_tokens"] == 1002 and run.spend_usd() == 0.01


def test_claude_code_llm_raises_on_error_result(run):
    import pytest
    from scietwo.llm import ClaudeCodeLLM
    out = {"is_error": True, "result": "usage limit reached", "total_cost_usd": 0}
    runner = lambda cmd, cwd, input, **kw: subprocess.CompletedProcess(cmd, 1, json.dumps(out), "")
    with pytest.raises(RuntimeError, match="usage limit"):
        ClaudeCodeLLM(run.config().models, run=run, runner=runner).structured("r", "s", "p", Outer)


def test_backend_defaults_to_subscription():
    from scietwo.llm import ClaudeCodeLLM, ClaudeLLM, make_llm
    assert isinstance(make_llm(Config()), ClaudeCodeLLM)
    # Constructing the API client sends no request, so this stays offline.
    assert isinstance(make_llm(Config(llm_backend="api")), ClaudeLLM)


def test_coder_survives_non_json_output(run, problem):
    ws = fresh_workspace(run, problem.baseline_dir, "idea-2")
    runner = lambda cmd, cwd, **kw: subprocess.CompletedProcess(cmd, 1, "boom", "err")
    res = ClaudeCodeAgent(["Read"], runner=runner).run(ws, "t", budget_usd=1)
    assert not res.ok and res.results is None and res.cost_usd == 0.0
