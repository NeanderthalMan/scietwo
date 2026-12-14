"""Integrity audit (paper, Table 7 and Section 4.2): check the final paper against its
artifacts, correct what writing can correct, and release it only if every check passes.

    once, on the code:
      1. score verification  re-run the final method's benchmark and compare with the paper
      2. spec compliance     the code follows the problem's rules, with no metric gaming
    each round, on the manuscript:
      1. score verification  every number in the prose is backed by a measurement
      3. references          every cited work is found in a bibliographic index
      4. method-code         the paper describes what the code does
      any issue -> a corrector revises the manuscript, then it is audited again

The paper uses three refinement agents during writing plus the post-hoc CoE audit (Meng et
al., 2026). Ours, not the paper's:

- One stage does both: it audits the finished paper and the corrector is its refine step.
  `audit_rounds` caps the audits (so `audit_rounds - 1` corrections).
- Code problems cannot be fixed by rewriting, so a failed re-run or a rule violation fails
  the audit at once.
- The spec and method-code audits read the code diff from the baseline, not the whole
  repository, and use a model rather than the coding agent.
- References are looked up by title in OpenAlex, or in Crossref once OpenAlex's daily
  allowance for keyless use runs out. A match needs the title and either the first author
  or the year. Lookups are cached in the audit report, so a second audit does not repeat
  them. A reference the index does not hold counts as unverified even
  if it exists, and the corrector replaces it with [citation needed].
- The released paper goes to <run>/verified/ only if every check passes. Otherwise that
  directory holds just the audit report, saying why nothing was released.
"""

from __future__ import annotations

import difflib
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel, Field

from ..llm import LLM
from ..problem import Problem
from ..stage import Judgement, Verdict, stage
from ..state import Run
from .ablate import code_diff, load_report
from .evaluate import EvaluationError, Measurement, measure
from .write import Manuscript, PaperReport, evidence, load_paper, paper_tables, render

Lookup = Callable[[str], list[dict]]  # a title query -> [{"title", "year", "authors": [names]}]


# ---------- schemas ----------
class ScoreCheck(BaseModel):
    reported: float | None  # the primary metric the paper's tables give the method
    measured: Measurement
    tolerance: float
    ok: bool
    detail: str


class Violation(BaseModel):
    rule: str = Field(description="The rule broken, quoted from the problem, or 'metric gaming'")
    where: str = Field(description="File and function or lines in the diff")
    evidence: str = Field(description="What the code does that breaks it")


class SpecAudit(BaseModel):
    violations: list[Violation] = Field(description="Only real violations; empty if the code complies")
    notes: str = Field(description="What you checked, in a few sentences")


class ClaimIssue(BaseModel):
    claim: str = Field(description="The sentence or number, quoted from the manuscript")
    problem: str = Field(description="Why the evidence does not back it: absent, contradicted, or misstated")


class ClaimsAudit(BaseModel):
    issues: list[ClaimIssue] = Field(description="Only claims the evidence does not back; empty if all are backed")


class Citation(BaseModel):
    cited_as: str = Field(description="How the manuscript cites it, e.g. 'Christiaens & Vanden Berghe (2020)'")
    title: str = Field(description="The full title of the work it refers to")
    first_author_surname: str
    year: int | None = None


class Citations(BaseModel):
    citations: list[Citation] = Field(description="Every distinct work the manuscript cites; empty if none")


class RefCheck(BaseModel):
    citation: Citation
    found: bool
    match: str = ""  # the index entry it matched, as "title (year), authors"


class Mismatch(BaseModel):
    paper_says: str = Field(description="What the manuscript claims about the method, quoted or close to it")
    code_does: str = Field(description="What the code actually does, with file and function")


class MethodAudit(BaseModel):
    mismatches: list[Mismatch] = Field(description="Only material mismatches; empty if the paper describes the code")


class AuditRound(BaseModel):
    n: int
    manuscript: Manuscript
    claims: ClaimsAudit | None = None
    citations: Citations | None = None
    refs: list[RefCheck] | None = None
    method: MethodAudit | None = None

    @property
    def clean(self) -> bool:
        return (not self.claims.issues and all(r.found for r in self.refs) and not self.method.mismatches)


class AuditReport(BaseModel):
    paper: str  # the paper artifact audited
    ablation: str
    score: ScoreCheck | None = None
    spec: SpecAudit | None = None
    rounds: list[AuditRound] = Field(default_factory=list)
    lookups: dict[str, list[dict]] = Field(default_factory=dict)  # reference query -> index hits
    final: Manuscript | None = None
    passed: bool | None = None
    reason: str = ""
    done: bool = False


# ---------- prompts ----------
SPEC_AUDITOR = (
    "You are the Specification Auditor. Below are a research problem with its rules and the diff "
    "from the baseline code to the method a paper reports. Find any way the code breaks a rule or "
    "games the metric: reading test data or answers it should not, special-casing benchmark "
    "instances, changing how the score is computed, skipping work the rules require, exceeding a "
    "stated resource limit, or editing a protected file. Report only real violations you can point "
    "to in the diff, not style or quality issues. If the diff was cut short, say so in your notes."
)
CLAIMS_AUDITOR = (
    "You are the Score Auditor. Check every quantitative claim in the manuscript's prose against "
    "the evidence: the pipeline's own measurements, ablations and rebuttal experiments. A number "
    "must appear in the evidence or follow from it by simple arithmetic (a difference, a ratio, a "
    "rounding). Report each claim the evidence does not back: a number that is absent, one that "
    "contradicts a measurement, or a comparison stated the wrong way round. The tables were "
    "generated from the measurements and are correct; check the prose. Do not report qualitative "
    "judgements or style.\n\n"
    "Check results only: measured numbers, comparisons and findings. Do not check how the method "
    "is described (its steps, parameters or design). The evidence holds the idea as it was "
    "proposed, and the code may differ from it; a separate auditor checks the method description "
    "against the code, which is the authority on what the method does."
)
CITATION_EXTRACTOR = (
    "List every distinct work the manuscript cites, as it cites it, with the full title of the "
    "work, the first author's surname and the year. Give the title exactly as the work was "
    "published; if you are not sure which work a citation means, give your best reading. Do not "
    "list [citation needed] markers."
)
METHOD_AUDITOR = (
    "You are the Method-Code Auditor. Compare what the manuscript says the method does with the "
    "code diff from the baseline. Report material mismatches only: a component the paper describes "
    "that the code does not have, a component in the code that the paper omits and that plausibly "
    "carries the result, or a parameter, schedule or algorithmic step stated differently from the "
    "code. Do not report details a reader would not need to reimplement the method. If the diff was "
    "cut short, report only what you can see."
)
CORRECTOR = (
    "You are the Integrity Corrector. An audit found problems in the manuscript below. Revise it so "
    "that every issue is resolved, changing nothing else:\n"
    "- an unbacked number or claim: correct it to what the evidence shows, or remove it;\n"
    "- an unverified reference: remove the citation and write [citation needed] in its place, or "
    "drop the claim it supported; never replace it with another reference from memory;\n"
    "- a method-code mismatch: describe what the code does. The code is the authority on the "
    "method; where the evidence's description of the idea differs from it, follow the code.\n"
    "Keep {{RESULTS}} and {{ABLATIONS}} on lines of their own; the pipeline fills them with its "
    "own tables."
)


# ---------- references ----------
def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "scietwo"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def openalex_lookup(query: str) -> list[dict]:
    """Search OpenAlex by title. Raises OSError when it cannot be reached or refuses."""
    data = _get("https://api.openalex.org/works?" + urllib.parse.urlencode(
        {"search": query, "per-page": 5, "select": "display_name,publication_year,authorships"}))
    return [{"title": w.get("display_name") or "", "year": w.get("publication_year"), "index": "OpenAlex",
             "authors": [a["author"]["display_name"] for a in w.get("authorships") or []]}
            for w in data.get("results") or []]


_CROSSREF_LAST = 0.0


def crossref_lookup(query: str) -> list[dict]:
    """Search Crossref's bibliographic query. Raises OSError when it cannot be reached.
    Keyless use is limited to one request a second, so calls are spaced, and a 429 is
    retried a few times with a growing pause."""
    global _CROSSREF_LAST
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(
        {"query.bibliographic": query, "rows": 5, "select": "title,author,issued"})
    for attempt in range(4):
        time.sleep(max(0.0, _CROSSREF_LAST + 1.2 - time.monotonic()))
        _CROSSREF_LAST = time.monotonic()
        try:
            data = _get(url)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))
    out = []
    for w in (data.get("message") or {}).get("items") or []:
        parts = ((w.get("issued") or {}).get("date-parts") or [[None]])[0]
        out.append({"title": (w.get("title") or [""])[0], "year": parts[0] if parts else None, "index": "Crossref",
                    "authors": [" ".join(x for x in (a.get("given"), a.get("family")) if x) for a in w.get("author") or []]})
    return out


_OPENALEX_REFUSED = False


def default_lookup(query: str) -> list[dict]:
    """OpenAlex, falling back to Crossref for the rest of the process once OpenAlex refuses
    (it gives keyless use a small daily allowance, and answers 429 when it is spent)."""
    global _OPENALEX_REFUSED
    if not _OPENALEX_REFUSED:
        try:
            return openalex_lookup(query)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 403):
                raise
            _OPENALEX_REFUSED = True
    return crossref_lookup(query)


def match_citation(c: Citation, hits: list[dict]) -> dict | None:
    want = _fold(c.title)
    for h in hits:
        got = _fold(h["title"])
        title_ok = bool(want and got) and (difflib.SequenceMatcher(None, want, got).ratio() >= 0.85
                                          or (len(want) > 20 and (want in got or got in want)))
        author_ok = _fold(c.first_author_surname) in _fold(" ".join(h["authors"])) if c.first_author_surname else False
        year_ok = c.year is not None and h["year"] is not None and abs(int(h["year"]) - c.year) <= 1
        if title_ok and (author_ok or year_ok):
            return h
    return None


def check_references(citations: Citations, lookup: Lookup, cache: dict[str, list[dict]] | None = None,
                     saved: Callable[[], None] = lambda: None) -> list[RefCheck]:
    """Look up every citation. `cache` maps a query to its hits and is filled as it goes;
    `saved` is called after each new lookup so a stop part-way keeps them."""
    cache = {} if cache is None else cache

    def find(q: str) -> list[dict]:
        if q not in cache:
            try:
                cache[q] = lookup(q)
            except (OSError, ValueError) as e:
                raise EvaluationError(f"could not look up references ({e}); run the audit again later") from e
            saved()
        return cache[q]

    out = []
    for c in citations.citations:
        h = match_citation(c, find(c.title)) or match_citation(c, find(f"{c.title} {c.first_author_surname}"))
        out.append(RefCheck(citation=c, found=h is not None,
                            match=f"{h['title']} ({h['year']}), {', '.join(h['authors'][:3])}"
                                  + (f" [{h['index']}]" if h.get("index") else "") if h else ""))
    return out


# ---------- helpers ----------
def _source(run: Run) -> tuple[str, str]:
    """The paper and ablation artifacts to audit: the meta-review's final, else Section 3.5's."""
    if run.has("meta"):
        meta = run.load("meta")
        if not meta.get("done"):
            raise EvaluationError("the meta-review of this run is unfinished; run `scietwo meta` on it first")
        return meta["final"]["paper"], meta["final"]["ablation"]
    return "paper", "ablation"


def _rebuttals(report: PaperReport) -> str:
    rows = [f"- {e.request.name} (round {r.n}): `{e.cmd}` -> "
            + (json.dumps(e.measurement.results) if e.measurement and e.measurement.results is not None else "no results")
            for r in report.rounds for e in r.experiments]
    return "\n".join(rows) or "- none"


def score_check(problem: Problem, report: PaperReport, m: Measurement, tol: float) -> ScoreCheck:
    reported, got = problem.value(report.method.full_results), problem.value(m.results)
    if not m.ok or got is None:
        return ScoreCheck(reported=reported, measured=m, tolerance=tol, ok=False,
                          detail=f"the method's benchmark did not run (exit {m.returncode})")
    ok = reported is not None and abs(got - reported) <= tol * max(abs(reported), 1e-12)
    return ScoreCheck(reported=reported, measured=m, tolerance=tol, ok=ok,
                      detail=f"paper reports {reported}, re-run measured {got} (tolerance {tol:.1%})")


# ---------- the stage ----------
def load_audit(run: Run) -> AuditReport | None:
    return AuditReport.model_validate(run.load("audit")) if run.has("audit") else None


def run_audit(llm: LLM, run: Run, lookup: Lookup | None = None) -> AuditReport:
    """`lookup` searches a bibliographic index; default OpenAlex, then Crossref."""
    lookup = lookup or default_lookup
    problem, budgets = run.problem(), run.config().budgets
    paper_name, abl_name = _source(run)
    paper = load_paper(run, paper_name)
    if paper is None or not paper.done:
        raise EvaluationError("this run has no finished paper yet; run `scietwo write` on it first")
    report = load_audit(run) or AuditReport(paper=paper_name, ablation=abl_name)
    if report.done:
        return report
    save = lambda: run.save("audit", report)  # noqa: E731
    method = paper.method
    abl = load_report(run, abl_name)
    tables = paper_tables(run, paper, abl_name)
    diff = code_diff(problem.baseline_dir, Path(method.workspace))
    ev = evidence(problem, paper, abl, run) + f"\n## Rebuttal experiments (pipeline-measured)\n{_rebuttals(paper)}\n"

    # Code checks: once, since no correction changes the code.
    if report.score is None:
        report.score = score_check(problem, paper, measure(problem, Path(method.workspace), "full", budgets, run),
                                   budgets.audit_score_tolerance)
        run.log("audit.score", ok=report.score.ok, detail=report.score.detail)
        save()
    if report.spec is None:
        protected = ", ".join(problem.protected_files) or "(none)"
        report.spec = llm.structured(
            "spec_auditor", SPEC_AUDITOR,
            f"{problem.brief()}\nProtected files (must be unchanged): {protected}\n\n"
            f"## Code diff: baseline -> method\n```diff\n{diff}```\n",
            SpecAudit,
        )
        run.log("audit.spec", violations=len(report.spec.violations))
        save()
    if not report.score.ok or report.spec.violations:
        why = [] if report.score.ok else [f"score not reproduced: {report.score.detail}"]
        why += [f"rule violation: {v.rule} ({v.where})" for v in report.spec.violations]
        return _finish(run, report, paper.final, False, "; ".join(why), tables)

    calls = {"critic": 0, "refine": 0}

    def critic(ms: Manuscript) -> Judgement:
        n = calls["critic"] = calls["critic"] + 1
        if n > len(report.rounds):
            report.rounds.append(AuditRound(n=n, manuscript=ms))
            save()
        r = report.rounds[n - 1]
        text = render(r.manuscript, *tables)
        if r.claims is None:
            r.claims = llm.structured("claims_auditor", CLAIMS_AUDITOR,
                                      f"# Evidence\n\n{ev}\n# The manuscript\n\n{text}", ClaimsAudit)
            save()
        if r.citations is None:
            r.citations = llm.structured("citation_extractor", CITATION_EXTRACTOR, text, Citations)
            save()
        if r.refs is None:
            r.refs = check_references(r.citations, lookup, report.lookups, save)
            save()
        if r.method is None:
            r.method = llm.structured("method_auditor", METHOD_AUDITOR,
                                      f"# The manuscript\n\n{text}\n# Code diff: baseline -> method\n```diff\n{diff}```\n",
                                      MethodAudit)
            save()
        run.log("audit.round", round=n, claims=len(r.claims.issues), refs=len(r.refs),
                unverified=sum(not x.found for x in r.refs), mismatches=len(r.method.mismatches))
        return Judgement(Verdict.ACCEPT, "every check passed") if r.clean else Judgement(Verdict.REFINE, _issues(r))

    def refine(ms: Manuscript, feedback: str) -> Manuscript:
        k = calls["refine"] = calls["refine"] + 1
        if k < len(report.rounds):  # replay: the correction is the next round's manuscript
            return report.rounds[k].manuscript
        fixed = llm.structured("audit_corrector", CORRECTOR,
                               f"# Evidence\n\n{ev}\n# The manuscript\n\n{render(ms, '{{RESULTS}}', '{{ABLATIONS}}')}\n"
                               f"# Audit findings\n\n{feedback}", Manuscript)
        run.log("audit.corrected", round=k)
        return fixed

    res = stage("audit", paper.final, critic, refine, budgets.audit_rounds, run)
    last = report.rounds[-1]
    return _finish(run, report, last.manuscript, res.accepted,
                   "" if res.accepted else f"issues remain after {len(report.rounds)} audits: {_issues(last)}", tables)


def _issues(r: AuditRound) -> str:
    out = [f"- unbacked claim: \"{i.claim}\" ({i.problem})" for i in r.claims.issues]
    out += [f"- unverified reference: {x.citation.cited_as}, \"{x.citation.title}\" (not found in OpenAlex or Crossref)"
            for x in r.refs if not x.found]
    out += [f"- method-code mismatch: the paper says {m.paper_says}; the code {m.code_does}" for m in r.method.mismatches]
    return "\n".join(out)


def _finish(run: Run, report: AuditReport, ms: Manuscript, passed: bool, reason: str,
            tables: tuple[str, str]) -> AuditReport:
    report.final, report.passed, report.reason, report.done = ms, passed, reason, True
    run.log("audit.done", paper=report.paper, passed=passed, reason=reason)
    run.save("audit", report)
    out = run.root / "verified"
    out.mkdir(exist_ok=True)
    (out / "paper.md").unlink(missing_ok=True)
    if passed:
        (out / "paper.md").write_text(render(ms, *tables))
    (out / "audit.md").write_text(audit_md(report))
    return report


def audit_md(report: AuditReport) -> str:
    verdict: Literal["PASSED", "FAILED"] = "PASSED" if report.passed else "FAILED"
    lines = [f"# Integrity audit: {verdict}\n", f"Paper audited: `{report.paper}`.\n"]
    if not report.passed:
        lines.append(f"**No paper is released.** {report.reason}\n")
    s = report.score
    lines.append(f"## 1. Score verification\n\n{'pass' if s.ok else 'FAIL'}: {s.detail}.\n")
    v = report.spec
    lines.append("## 2. Specification compliance\n\n"
                 + ("pass: no violation found.\n" if not v.violations else "FAIL:\n" + "\n".join(
                     f"- {x.rule} at {x.where}: {x.evidence}" for x in v.violations) + "\n")
                 + f"\nAuditor's notes: {v.notes}\n")
    for r in report.rounds:
        lines.append(f"## Manuscript audit {r.n}\n")
        lines.append(f"Claims: {len(r.claims.issues)} unbacked.\n" + "".join(
            f"- \"{i.claim}\": {i.problem}\n" for i in r.claims.issues))
        lines.append(f"References: {sum(x.found for x in r.refs)} of {len(r.refs)} found in a bibliographic index.\n" + "".join(
            f"- {'found' if x.found else 'NOT FOUND'}: {x.citation.cited_as}, \"{x.citation.title}\""
            + (f" -> {x.match}" if x.match else "") + "\n" for x in r.refs))
        lines.append(f"Method-code: {len(r.method.mismatches)} mismatches.\n" + "".join(
            f"- paper: {m.paper_says} / code: {m.code_does}\n" for m in r.method.mismatches))
    if report.final:
        lines.append(f"\n[citation needed] markers in the final manuscript: "
                     f"{(report.final.body + report.final.abstract).count('[citation needed]')}\n")
    return "\n".join(lines)
