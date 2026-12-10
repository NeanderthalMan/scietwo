"""User mistakes end in one line and exit 2; an interrupted seeds run resumes."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from scietwo import cli
from scietwo.llm import CLAUDE_CODE_MIN, BackendError, ClaudeCodeLLM
from scietwo.stages.seeds import Idea, Limitation, LimitationSet, Novelty, Sufficiency, run_seed_stage

from .conftest import FakeLLM
from .test_core import Outer

EXAMPLES = Path(__file__).parent.parent / "examples"


def one_line_error(capsys, argv) -> str:
    """Run the CLI, check it failed the quiet way, and return what it said."""
    assert cli.main([str(a) for a in argv]) == 2
    err = capsys.readouterr().err
    assert err.startswith("scietwo: ") and err.count("\n") == 1 and "Traceback" not in err
    return err


# ---------- one-line errors ----------
def test_missing_problem_file(capsys, tmp_path):
    assert "problem file not found" in one_line_error(capsys, ["new", tmp_path / "nope.yaml"])


def test_problem_file_with_missing_fields_names_them(capsys, tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: x\n")
    err = one_line_error(capsys, ["new", bad])
    assert "is not valid" in err and "metrics: field required" in err and "statement" in err


def test_problem_file_that_is_not_yaml_or_not_a_mapping(capsys, tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("name: [unclosed\n")
    assert "not valid YAML" in one_line_error(capsys, ["new", bad])
    bad.write_text("- just\n- a list\n")
    assert "bad.yaml" in one_line_error(capsys, ["new", bad])


def test_missing_config_file_is_an_error_not_a_silent_default(capsys, tmp_path):
    err = one_line_error(capsys, ["new", EXAMPLES / "toy-regression.yaml", "--config", tmp_path / "typo.yaml"])
    assert "config file not found" in err


@pytest.mark.parametrize("cmd", ["show", "seeds"])
def test_not_a_run_directory(capsys, tmp_path, cmd):
    err = one_line_error(capsys, [cmd, tmp_path])
    assert "not a scietwo run directory" in err and "scietwo new" in err


def test_debug_flag_brings_the_traceback_back(tmp_path):
    with pytest.raises(cli.UserError):
        cli.main(["--debug", "show", str(tmp_path)])


def test_seeds_without_claude_on_path(capsys, run, monkeypatch):
    def no_claude(*a, **kw):
        raise FileNotFoundError(2, "No such file or directory", "claude")

    monkeypatch.setattr(subprocess, "run", no_claude)  # the default runner, looked up per call
    err = one_line_error(capsys, ["seeds", run.root])
    assert "was not found on PATH" in err and "--backend api" in err


# ---------- the claude-code backend's own messages ----------
def test_old_claude_code_is_named_as_the_cause(run):
    def old_claude(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, "", "error: unknown option '--json-schema'\n")

    with pytest.raises(BackendError, match=rf"unknown option '--json-schema'.*{CLAUDE_CODE_MIN} or later"):
        ClaudeCodeLLM(run.config().models, run=run, runner=old_claude).structured("r", "s", "p", Outer)


def test_timeout_is_a_backend_error(run):
    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    with pytest.raises(BackendError, match="no answer within 5s"):
        ClaudeCodeLLM(run.config().models, run=run, runner=slow, timeout_s=5).structured("r", "s", "p", Outer)


# ---------- seeds checkpoint and resume ----------
def idea(t):
    return Idea(title=t, hypothesis="h", method="m", addresses=["A"], risks="r")


def nov(score):
    return Novelty(score=score, closest_prior_work="x", rationale="r")


def limits_script():
    return {
        "limitation_extractor": [LimitationSet(limitations=[Limitation(title="A", description="d", evidence="e")])],
        "limitation_verifier": [Sufficiency(sufficient=True, missing="")],
    }


def test_seeds_failure_keeps_finished_ideas_and_rerun_makes_only_the_missing_calls(run):
    # n_seed is 3 (conftest). The third idea's generator call fails: a usage limit, say.
    first = FakeLLM({**limits_script(), "idea_generator": [idea("one"), idea("two")], "novelty_checker": [nov(3), nov(9)]})
    with pytest.raises(IndexError):
        run_seed_stage(first, run)
    assert [s["idea"]["title"] for s in run.load("seed_ideas")] == ["two", "one"]

    second = FakeLLM({"idea_generator": [idea("three")], "novelty_checker": [nov(6)]})
    seeds = run_seed_stage(second, run)
    assert [r for r, _ in second.calls] == ["idea_generator", "novelty_checker"]  # no limitation calls
    assert "- one:" in second.calls[0][1] and "- two:" in second.calls[0][1]
    assert [s.idea.title for s in seeds] == ["two", "three", "one"]
    assert [s["idea"]["title"] for s in run.load("seed_ideas")] == ["two", "three", "one"]
    assert run.events("seeds.resumed")[0]["ideas"] == 2

    # Already complete: a third run calls nothing.
    third = FakeLLM({})
    assert len(run_seed_stage(third, run)) == 3 and third.calls == []


def test_fresh_discards_saved_limitations_and_ideas(run):
    run_seed_stage(FakeLLM({**limits_script(), "idea_generator": lambda p: idea("old"),
                            "novelty_checker": lambda p: nov(1)}), run)
    again = FakeLLM({**limits_script(), "idea_generator": lambda p: idea("new"), "novelty_checker": lambda p: nov(2)})
    seeds = run_seed_stage(again, run, fresh=True)
    assert [r for r, _ in again.calls][:2] == ["limitation_extractor", "limitation_verifier"]
    assert {s.idea.title for s in seeds} == {"new"} and len(seeds) == 3


def test_cli_reports_how_many_ideas_survived_a_failure(capsys, run, monkeypatch):
    llm = FakeLLM({**limits_script(), "idea_generator": [idea("one")], "novelty_checker": [nov(3)]})

    def fail_after_first(role, system, prompt, schema):
        if role == "idea_generator" and not llm.script["idea_generator"]:
            raise RuntimeError("idea_generator: claude -p failed: usage limit reached")
        return FakeLLM.structured(llm, role, system, prompt, schema)

    llm.structured = fail_after_first
    monkeypatch.setattr("scietwo.llm.make_llm", lambda cfg, run=None: llm)
    err = one_line_error(capsys, ["seeds", run.root])
    assert "usage limit reached" in err and "1 idea(s) are saved" in err and "again to continue" in err
