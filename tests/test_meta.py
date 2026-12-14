"""Section 3.6: meta-review, one review-driven refinement, re-ablation and re-write."""
from __future__ import annotations

from pathlib import Path

import pytest

from scietwo import cli
from scietwo.stages.evaluate import EvaluationError
from scietwo.stages.meta import MetaReview, load_meta, run_meta
from scietwo.stages.seeds import Idea
from scietwo.stages.write import load_paper, run_write

from .conftest import FakeLLM
from .test_ablate import judge, plans, won  # noqa: F401  (won is a fixture)
from .test_evaluate import FakeCoder, erun, value  # noqa: F401  (erun is a fixture)
from .test_write import ablated, ms, review  # noqa: F401  (ablated is a fixture)


def meta(decision, direction=""):
    return MetaReview(decision=decision, critique=f"meta says {decision}", direction=direction)


def idea(title="Sharper idea"):
    return Idea(title=title, hypothesis="h", method="m", addresses=[], risks="r")


@pytest.fixture
def written(ablated):
    """A run with a finished paper on its method (full rmse 10.5 against a baseline of 11.0)."""
    run_write(FakeLLM({"drafter": [ms("First paper")], "reviewer": [review(9)], "final_reviewer": [review(5)]}),
              FakeCoder(), ablated)
    return ablated


def rewrite_llm(**extra):
    """Answers for a whole Section 3.4 + 3.5 pass on a revised method."""
    return {"ablation_planner": [plans("no-core")], "ablation_critic": [judge(True)],
            "drafter": [ms("Second paper")], "reviewer": [review(9)], "final_reviewer": [review(7)], **extra}


def test_accept_keeps_the_paper_and_copies_it_to_final(written):
    llm = FakeLLM({"meta_reviewer": [meta("accept")]})
    report = run_meta(llm, FakeCoder(), written)

    assert report.done and report.accepted and report.final.paper == "paper"
    assert len(report.rounds) == 1 and report.rounds[0].revision is None
    # The meta-reviewer saw the paper with real tables, the reviews and the measured numbers.
    prompt = dict(llm.calls)["meta_reviewer"]
    assert "# First paper" in prompt and "| Baseline (reproduced) | 11.0000 |" in prompt
    assert "Independent final review" in prompt and "Score: 5" in prompt and "- the method: 10.5" in prompt
    final = written.root / "final"
    assert (final / "paper.md").read_text().startswith("# First paper")
    assert "Decision: accept" in (final / "meta-review.md").read_text()
    assert run_meta(llm, FakeCoder(), written).done  # a re-run changes nothing


def test_a_better_revision_is_ablated_rewritten_and_reviewed_again(written):
    coder = FakeCoder(value(0.3), value(1.0))  # the revision (10.3); its one ablation
    llm = FakeLLM(rewrite_llm(meta_reviewer=[meta("refine", "sharpen it"), meta("accept")],
                              meta_refiner=[idea()]))
    report = run_meta(llm, coder, written)

    (r1, r2) = report.rounds
    rev = r1.revision
    assert rev.kept and rev.reference.results == {"rmse": 10.5} and rev.measurement.results == {"rmse": 10.3}
    assert Path(rev.workspace).name.startswith("meta1-")
    assert coder.roles == ["meta_engineer", "ablation_coder"] and "sharpen it" in coder.calls[0][1]
    assert written.load("ablation-meta1")["done"] and written.load("paper-meta1")["done"]
    assert written.load("ablation")["rounds"][0]["method"]["title"] == "First idea"  # the first pass is untouched
    assert r2.version.paper == "paper-meta1" and r2.version.method.title == "Sharper idea"
    assert report.final.paper == "paper-meta1" and report.accepted
    # The new paper knows where its method came from and keeps the old one in its table.
    assert "How this method came about" in dict(llm.calls)["drafter"]
    second = (written.root / "final" / "paper.md").read_text()
    assert second.startswith("# Second paper") and "| Sharper idea (final, refined) | 10.3000 |" in second
    assert "| First idea (selected) | 10.5000 |" in second
    assert (written.root / "paper" / "paper.md").read_text().startswith("# First paper")
    assert [r for r, _ in llm.calls].count("meta_reviewer") == 2


def test_a_revision_that_is_not_better_is_discarded(written):
    llm = FakeLLM({"meta_reviewer": [meta("refine", "try x")], "meta_refiner": [idea()]})
    report = run_meta(llm, FakeCoder(value(0.7)), written)  # 10.7: worse than 10.5

    assert report.rounds[0].revision.kept is False and len(report.rounds) == 1
    assert report.final.paper == "paper" and not report.accepted
    assert not written.has("ablation-meta1") and not written.has("paper-meta1")
    assert "not kept" in (written.root / "final" / "meta-review.md").read_text()


def test_refine_on_the_last_round_is_not_carried_out(written):
    llm = FakeLLM(rewrite_llm(meta_reviewer=[meta("refine", "a"), meta("refine", "b")], meta_refiner=[idea()]))
    report = run_meta(llm, FakeCoder(value(0.3), value(1.0)), written)
    assert len(report.rounds) == 2 and report.rounds[1].revision is None
    assert report.final.paper == "paper-meta1" and not report.accepted


def test_a_stopped_meta_resumes_without_reviewing_again(written):
    def boom(ws):
        raise RuntimeError("usage limit")

    llm = FakeLLM({"meta_reviewer": [meta("refine", "x")], "meta_refiner": [idea()]})
    with pytest.raises(RuntimeError):
        run_meta(llm, FakeCoder(boom), written)
    assert load_meta(written).rounds[0].revision.idea.title == "Sharper idea"
    llm2 = FakeLLM(rewrite_llm(meta_reviewer=[meta("accept")]))
    report = run_meta(llm2, FakeCoder(value(0.3), value(1.0)), written)
    assert report.done and report.final.paper == "paper-meta1"
    assert [r for r, _ in llm2.calls][0] == "ablation_planner"  # no second meta-review or refiner call


def test_needs_a_finished_paper(ablated):
    with pytest.raises(EvaluationError, match="run `scietwo write`"):
        run_meta(FakeLLM({}), FakeCoder(), ablated)


def test_cli_meta(capsys, written, monkeypatch):
    import scietwo.coder
    import scietwo.llm
    monkeypatch.setattr(scietwo.coder, "make_coder", lambda cfg: FakeCoder())
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM({"meta_reviewer": [meta("accept")]}))
    assert cli.main(["meta", str(written.root)]) == 0
    out = capsys.readouterr().out
    assert "round 1: paper (First idea), final review 5.0/10" in out and "meta-review: ACCEPT" in out
    assert "result: paper accepted by the meta-reviewer" in out
    assert cli.main(["show", str(written.root)]) == 0
    assert "meta:      paper, accepted" in capsys.readouterr().out
    assert load_paper(written).done
