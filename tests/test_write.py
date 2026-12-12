"""Section 3.5: draft, in-loop review with rebuttal experiments, independent final review."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scietwo import cli
from scietwo.stages.ablate import run_ablation
from scietwo.stages.evaluate import EvaluationError
from scietwo.stages.write import (
    ABLATIONS, RESULTS, Manuscript, RequestedExperiment, Review, Revision, load_paper, render, run_write,
)

from .conftest import FakeLLM
from .test_ablate import judge, plans, won  # noqa: F401  (won is a fixture)
from .test_evaluate import FakeCoder, erun, value  # noqa: F401  (erun is a fixture)


def ms(title, body=f"Intro.\n\n{RESULTS}\n\nWhy.\n\n{ABLATIONS}\n\nEnd."):
    return Manuscript(title=title, abstract=f"abstract of {title}", body=body)


def review(score, *exps):
    return Review(score=score, summary=f"scored {score}", strengths=["s"], weaknesses=[f"weak at {score}"],
                  questions=["q"], requested_experiments=[
                      RequestedExperiment(name=e, description=f"run {e}", why="to check") for e in exps])


def experiment(cmd_value):
    """A rebuttal coder that writes a script and an experiment.json naming it."""
    def edit(ws):
        (ws / "exp.py").write_text(f'import json; json.dump({{"rmse": {cmd_value}}}, open("exp.json", "w"))\n')
        (ws / "experiment.json").write_text(json.dumps({"cmd": "python3 exp.py", "results_file": "exp.json"}))
    return edit


@pytest.fixture
def ablated(won):
    run_ablation(FakeLLM({"ablation_planner": [plans("no-core")], "ablation_critic": [judge(True)]}),
                 FakeCoder(value(1.0)), won)
    return won


def test_low_score_runs_the_requested_experiments_and_revises(ablated):
    coder = FakeCoder(experiment(0.42))
    llm = FakeLLM({
        "drafter": [ms("Draft")],
        "reviewer": [review(5, "bigger-n"), review(8.5)],
        "reviser": [Revision(manuscript=ms("Revised"), response="We ran bigger-n.")],
        "final_reviewer": [review(7)],
    })
    report = run_write(llm, coder, ablated)

    assert [r.review.score for r in report.rounds] == [5, 8.5] and report.accepted_in_loop
    (e,) = report.rounds[0].experiments
    assert e.cmd == "python3 exp.py" and e.measurement.results == {"rmse": 0.42}
    assert coder.roles == ["rebuttal_coder"] and "bigger-n" in coder.calls[0][1]
    assert report.final.title == "Revised" and report.final_review.score == 7
    # The drafter saw the evidence; the reviewer saw only the rendered paper with real tables.
    draft_prompt = dict(llm.calls)["drafter"]
    assert "Every idea that was tested" in draft_prompt and "method/value.txt" in draft_prompt
    review_prompt = [p for r, p in llm.calls if r == "reviewer"][0]
    assert RESULTS not in review_prompt and "| Baseline (reproduced) | 11.0000 |" in review_prompt
    assert "| no-core | no-core part | 11.0000 |" in review_prompt and "Evidence" not in review_prompt
    # The reviser got the pipeline's measurement, with the agent's account marked unverified.
    revise_prompt = dict(llm.calls)["reviser"]
    assert 'Measured: {"rmse": 0.42}' in revise_prompt and "(unverified)" in revise_prompt
    # Files for a human.
    paper = (ablated.root / "paper" / "paper.md").read_text()
    assert paper.startswith("# Revised") and "| First idea (selected) | 10.5000 |" in paper
    assert "Score: 5" in (ablated.root / "paper" / "reviews.md").read_text()
    assert "Score: 7.0/10" in (ablated.root / "paper" / "final-review.md").read_text()


def test_accepted_first_time_runs_no_experiments(ablated):
    llm = FakeLLM({"drafter": [ms("Draft")], "reviewer": [review(9, "unneeded")], "final_reviewer": [review(8)]})
    report = run_write(llm, FakeCoder(), ablated)
    assert len(report.rounds) == 1 and report.rounds[0].experiments == [] and report.final.title == "Draft"


def test_rounds_are_capped_and_the_last_reviewed_draft_is_kept(ablated):
    coder = FakeCoder(lambda ws: None)  # names no command: the experiment is recorded as unrun
    llm = FakeLLM({
        "drafter": [ms("Draft")],
        "reviewer": [review(4, "x"), review(6, "y")],
        "reviser": [Revision(manuscript=ms("R1"), response="r")],
        "final_reviewer": [review(6)],
    })
    report = run_write(llm, coder, ablated)
    assert len(report.rounds) == 2 and report.final.title == "R1" and not report.accepted_in_loop
    assert report.rounds[0].experiments[0].cmd is None and report.rounds[1].experiments == []
    assert "nothing (the experiment did not produce results)" in dict(llm.calls)["reviser"]


def test_a_stopped_write_resumes_without_redrafting(ablated):
    def boom(ws):
        raise RuntimeError("usage limit")

    llm = FakeLLM({"drafter": [ms("Draft")], "reviewer": [review(5, "a")]})
    with pytest.raises(RuntimeError):
        run_write(llm, FakeCoder(boom), ablated)
    assert load_paper(ablated).draft.title == "Draft"
    llm2 = FakeLLM({"reviewer": [review(9)], "reviser": [Revision(manuscript=ms("R"), response="r")],
                    "final_reviewer": [review(8)]})
    report = run_write(llm2, FakeCoder(experiment(0.3)), ablated)
    assert report.done and report.final.title == "R"
    assert [r for r, _ in llm2.calls] == ["reviser", "reviewer", "final_reviewer"]  # no second draft or first review


def test_needs_a_finished_ablation(won):
    with pytest.raises(EvaluationError, match="run `scietwo ablate`"):
        run_write(FakeLLM({}), FakeCoder(), won)


def test_render_inserts_tables_and_appends_missing_ones():
    assert render(ms("T"), "RES", "ABL").count("RES") == 1
    out = render(ms("T", body="No placeholders."), "RES", "ABL")
    assert "## Results (measured)\n\nRES" in out and "## Ablations (measured)\n\nABL" in out


def test_cli_write_reports_both_reviewers(capsys, ablated, monkeypatch):
    import scietwo.coder
    import scietwo.llm
    monkeypatch.setattr(scietwo.coder, "make_coder", lambda cfg: FakeCoder())
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM(
        {"drafter": [ms("Draft")], "reviewer": [review(9)], "final_reviewer": [review(6.5)]}))
    assert cli.main(["write", str(ablated.root)]) == 0
    out = capsys.readouterr().out
    assert "review 1: 9.0/10 (in-loop reviewer)" in out and "final review: 6.5/10 (independent reviewer)" in out
    assert Path(out.split("paper:   ")[1].split()[0]).exists()
    assert cli.main(["show", str(ablated.root)]) == 0
    assert "paper:     final review 6.5/10" in capsys.readouterr().out
