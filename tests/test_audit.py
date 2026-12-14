"""Integrity audit: score re-run, spec compliance, claims, references, method-code, the gate."""
from __future__ import annotations

from pathlib import Path

import pytest

from scietwo import cli
from scietwo.stages.audit import (
    Citation, Citations, ClaimIssue, ClaimsAudit, MethodAudit, Mismatch, SpecAudit, Violation, _source,
    load_audit, match_citation, run_audit,
)
from scietwo.stages.evaluate import EvaluationError

from .conftest import FakeLLM
from .test_ablate import judge, plans, won  # noqa: F401  (won is a fixture)
from .test_evaluate import FakeCoder, erun, value  # noqa: F401  (erun is a fixture)
from .test_meta import written  # noqa: F401  (written is a fixture)
from .test_write import ablated, ms  # noqa: F401  (ablated is a fixture)

REAL = Citation(cited_as="Christiaens & Vanden Berghe (2020)", first_author_surname="Christiaens", year=2020,
                title="Slack induction by string removals for vehicle routing problems")
FAKE = Citation(cited_as="Smith (2031)", first_author_surname="Smith", year=2031, title="A paper that does not exist")
INDEX = {REAL.title: [{"title": "Slack Induction by String Removals for Vehicle Routing Problems", "year": 2020,
                       "authors": ["Jan Christiaens", "Greet Vanden Berghe"]}]}


def lookup(query):
    return next((hits for title, hits in INDEX.items() if query.startswith(title)), [])


def clean_spec():
    return SpecAudit(violations=[], notes="checked the diff")


def claims(*issues):
    return ClaimsAudit(issues=[ClaimIssue(claim=c, problem="not in the evidence") for c in issues])


def cites(*cs):
    return Citations(citations=list(cs))


def method(*mm):
    return MethodAudit(mismatches=[Mismatch(paper_says=m, code_does="something else") for m in mm])


def test_a_clean_paper_passes_and_is_released(written):
    llm = FakeLLM({"spec_auditor": [clean_spec()], "claims_auditor": [claims()], "citation_extractor": [cites(REAL)],
                   "method_auditor": [method()]})
    report = run_audit(llm, written, lookup)

    assert report.done and report.passed and report.paper == "paper"
    assert report.score.ok and report.score.reported == 10.5 and report.score.measured.results == {"rmse": 10.5}
    assert report.rounds[0].refs[0].found and "Christiaens" in report.rounds[0].refs[0].match
    prompts = dict(llm.calls)
    assert "method/value.txt" in prompts["spec_auditor"] and "Protected files (must be unchanged): bench.py" in prompts["spec_auditor"]
    assert "Rebuttal experiments (pipeline-measured)" in prompts["claims_auditor"]
    assert "| Baseline (reproduced) | 11.0000 |" in prompts["claims_auditor"]
    assert "method/value.txt" in prompts["method_auditor"]
    out = written.root / "verified"
    assert (out / "paper.md").read_text().startswith("# First paper")
    assert (out / "audit.md").read_text().startswith("# Integrity audit: PASSED")
    assert run_audit(llm, written, lookup).passed  # a re-run changes nothing


def test_issues_are_corrected_and_the_correction_is_audited_again(written):
    llm = FakeLLM({
        "spec_auditor": [clean_spec()],
        "claims_auditor": [claims("a 40% gain"), claims()],
        "citation_extractor": [cites(REAL, FAKE), cites(REAL)],
        "method_auditor": [method("uses annealing"), method()],
        "audit_corrector": [ms("Corrected paper")],
    })
    report = run_audit(llm, written, lookup)

    assert report.passed and len(report.rounds) == 2 and report.final.title == "Corrected paper"
    findings = dict(llm.calls)["audit_corrector"]
    assert 'unbacked claim: "a 40% gain"' in findings and "unverified reference: Smith (2031)" in findings
    assert "method-code mismatch: the paper says uses annealing" in findings
    assert "{{RESULTS}}" in findings  # the corrector keeps the placeholders, not the tables
    assert (written.root / "verified" / "paper.md").read_text().startswith("# Corrected paper")
    assert "NOT FOUND: Smith (2031)" in (written.root / "verified" / "audit.md").read_text()


def test_lookups_are_cached_across_audits(written):
    asked = []
    llm = FakeLLM({
        "spec_auditor": [clean_spec()], "claims_auditor": [claims("x"), claims()],
        "citation_extractor": [cites(REAL), cites(REAL)], "method_auditor": [method(), method()],
        "audit_corrector": [ms("Corrected")],
    })
    assert run_audit(llm, written, lambda q: asked.append(q) or lookup(q)).passed
    assert asked == [REAL.title]  # found on the first query, and not asked again in audit 2


def test_openalex_refusal_falls_back_to_crossref(monkeypatch):
    import urllib.error

    import scietwo.stages.audit as audit
    def refuse(q):
        raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
    monkeypatch.setattr(audit, "_OPENALEX_REFUSED", False)
    monkeypatch.setattr(audit, "openalex_lookup", refuse)
    monkeypatch.setattr(audit, "crossref_lookup", lambda q: [{"title": q, "year": 1, "authors": [], "index": "Crossref"}])
    assert audit.default_lookup("ILS")[0]["index"] == "Crossref" and audit._OPENALEX_REFUSED


def test_issues_that_remain_fail_the_audit_and_nothing_is_released(written):
    llm = FakeLLM({
        "spec_auditor": [clean_spec()], "claims_auditor": [claims(), claims()],
        "citation_extractor": [cites(FAKE), cites(FAKE)], "method_auditor": [method(), method()],
        "audit_corrector": [ms("Still citing Smith")],
    })
    report = run_audit(llm, written, lookup)
    assert not report.passed and "issues remain after 2 audits" in report.reason
    assert not (written.root / "verified" / "paper.md").exists()
    assert "**No paper is released.**" in (written.root / "verified" / "audit.md").read_text()


def test_a_score_that_does_not_reproduce_fails_without_auditing_the_text(written):
    paper = written.load("paper")
    Path(paper["method"]["workspace"], "value.txt").write_text("0.9")  # the code now scores 10.9, not 10.5
    llm = FakeLLM({"spec_auditor": [clean_spec()]})
    report = run_audit(llm, written, lookup)
    assert not report.passed and not report.score.ok and report.rounds == []
    assert "score not reproduced: paper reports 10.5, re-run measured 10.9" in report.reason
    assert [r for r, _ in llm.calls] == ["spec_auditor"]


def test_a_rule_violation_fails_the_audit(written):
    llm = FakeLLM({"spec_auditor": [SpecAudit(violations=[Violation(rule="no test data", where="solve.py:12",
                                                                    evidence="reads answers.json")], notes="n")]})
    report = run_audit(llm, written, lookup)
    assert not report.passed and "rule violation: no test data (solve.py:12)" in report.reason
    assert "FAIL:\n- no test data at solve.py:12" in (written.root / "verified" / "audit.md").read_text()


def test_an_unreachable_index_stops_and_the_audit_resumes(written):
    def offline(q):
        raise OSError("no network")

    llm = FakeLLM({"spec_auditor": [clean_spec()], "claims_auditor": [claims()], "citation_extractor": [cites(REAL)]})
    with pytest.raises(EvaluationError, match="run the audit again later"):
        run_audit(llm, written, offline)
    assert load_audit(written).rounds[0].claims is not None
    measured = len(written.events("evaluate.measure"))
    llm2 = FakeLLM({"method_auditor": [method()]})
    assert run_audit(llm2, written, lookup).passed
    assert [r for r, _ in llm2.calls] == ["method_auditor"]  # nothing audited twice
    assert len(written.events("evaluate.measure")) == measured  # the score was not re-measured


def test_match_citation_needs_the_title_and_an_author_or_year():
    hit = {"title": "Slack Induction by String Removals for Vehicle Routing Problems", "year": 2020,
           "authors": ["Jan Christiaens"]}
    assert match_citation(REAL, [hit])
    assert match_citation(REAL.model_copy(update={"year": 2019, "first_author_surname": "Nobody"}), [hit]) is not None
    assert match_citation(REAL.model_copy(update={"year": 2010, "first_author_surname": "Nobody"}), [hit]) is None
    assert match_citation(FAKE, [hit]) is None
    accented = Citation(cited_as="Lourenço (2003)", title="Iterated local search", first_author_surname="Lourenço", year=2003)
    assert match_citation(accented, [{"title": "Iterated Local Search", "year": 2003, "authors": ["Helena R. Lourenço"]}])


def test_audits_the_meta_reviews_final_paper(written):
    written.save("meta", {"done": True, "final": {"paper": "paper-meta1", "ablation": "ablation-meta1"}})
    assert _source(written) == ("paper-meta1", "ablation-meta1")
    written.save("meta", {"done": False})
    with pytest.raises(EvaluationError, match="run `scietwo meta`"):
        _source(written)


def test_cli_audit(capsys, written, monkeypatch):
    import scietwo.llm
    import scietwo.stages.audit
    monkeypatch.setattr(scietwo.stages.audit, "default_lookup", lookup)
    monkeypatch.setattr(scietwo.llm, "make_llm", lambda cfg, run=None: FakeLLM({
        "spec_auditor": [clean_spec()], "claims_auditor": [claims()], "citation_extractor": [cites(REAL)],
        "method_auditor": [method()]}))
    assert cli.main(["audit", str(written.root)]) == 0
    out = capsys.readouterr().out
    assert "1. score:      pass" in out and "0 of 1 reference(s) unverified" in out and "PASSED. paper:" in out
    assert cli.main(["show", str(written.root)]) == 0
    assert "audit:     PASSED" in capsys.readouterr().out
