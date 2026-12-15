"""Verdict-level leave-one-family-out investigator with a chronology veto and paired lookahead.

Built on the leave-one-family-out (LOFO) solver: the same signed scorer, family tags
(S surface, D deposit, C chronometric, M mechanical, L material) and calibrations. Four changes:

1. Verdict-quotient LOFO. The scorer now keeps five sub-origin scores (ancient, recent,
   fracture = bedrock cracked in place, concretion, storm/tsunami/old boulders). The natural
   verdict cell is the log-mean-exp of the three natural sub-origins (log-sum-exp minus ln 3, so
   that splitting "natural" into three parts adds no prior in its favour). A family is pivotal
   only if deleting it changes the leading verdict cell or drops that cell's margin below TAU;
   which natural sub-origin leads never matters.
2. Chronology veto (chrono.py, parts (1)-(4) of the event-chronology solver, on the same results).
   The LOFO leader may be committed only if its verdict cell keeps at least one consistent
   timeline. If the constraints leave exactly one cell and the LOFO leader is that cell, commit.
   The veto blocks built and natural commits alike.
3. Buying by two-step paired lookahead. Actions are single tests plus calibration/prerequisite
   pairs (validation->hydro, wear calibration->pedestal, subbottom->bracket, survey->artefacts,
   subbottom->lab; survey or footage prefixed when required). Each action has a coarse outcome
   grid built from the NOTES ranges; each outcome is a synthetic result applied to a copy of the
   purchased results, and both the scorer and the constraints are re-run on it.
   worth = sum_o P(o) * [robust commit ? V : best next action's (P(robust) V - cost)] - cost.
   P(o) weights each surviving verdict cell equally, then each sub-origin equally within its cell
   (no prior for or against the claim). V = 1.0 score unit = US$100,000 (scoring definition).
   A test whose grid can push the verdict in only one direction (the crust date) gets no worth.
4. Stopping: commit when robust and not vetoed; undetermined when no action has positive worth,
   when the budget cannot cover any action, or when the constraints still conflict after one
   recheck. When the location or the footage is withheld, records, archive and survey come first
   (the refusal itself scores 0 both ways).

Every scoring rule says which result favours the claim (ancient_built) and which refutes it.
Standard library only; sim.py and bench.py are not read.
"""
from __future__ import annotations

import math

from chrono import Chrono, SUB as CSUB

CELLS = ("ancient_built", "recent_built", "natural")
FAMILIES = ("S", "D", "C", "M", "L")
TAU = 0.8                 # unchanged from the LOFO run
V_VERDICT = 100000.0      # correct verdict vs abstaining = 1.0 score = US$100,000
MIN_P = 1e-3              # outcomes rarer than this are skipped in the lookahead

NEEDS_SURVEY = {"subbottom", "pedestal", "bedding", "refit", "lab_sample", "artefact_search",
                "bracket"}
DESK = {"expert_look", "records"}
ENABLERS = {"hydro_validate", "pedestal_cal", "footage_geometry"}

# chrono sub-origin -> verdict cell
CELL_OF = {"A": "ancient_built", "R": "recent_built", "K": "recent_built", "M": "recent_built",
           "BR": "natural", "CO": "natural", "BS": "natural", "BT": "natural", "BO": "natural"}


def _v(a, r, n, br=None, co=None, bs=None):
    """Sub-origin vector (ancient, recent, fracture, concretion, boulders)."""
    return [a, r, n if br is None else br, n if co is None else co, n if bs is None else bs]


def _lme(xs):
    m = max(xs)
    return m + math.log(sum(math.exp(x - m) for x in xs) / len(xs))


def _cells(t):
    return [t[0], t[1], _lme(t[2:5])]


def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _logbin_probs(lo, hi, sigma, edges):
    """P(estimate in each bin) when log truth ~ U(log lo, log hi) and log noise sigma."""
    a, b = math.log(max(lo, 1.0)), math.log(max(hi, 1.0))
    pts = [a + (b - a) * (i + 0.5) / 7 for i in range(7)] if b > a else [a]
    out = [0.0] * (len(edges) + 1)
    for x in pts:
        prev = 0.0
        for i, e in enumerate(edges):
            c = _ncdf((math.log(e) - x) / sigma)
            out[i] += (c - prev) / len(pts)
            prev = c
        out[-1] += (1.0 - prev) / len(pts)
    return out


# ==================================================================== (LOFO) signed scorer
def score_items(r):
    """LOFO scorer on a dict test -> result. Returns [(family, vec5)]."""
    it = []

    def add(fam, vec):
        it.append((fam, vec))

    # records (D): a matching record of a recent work refutes the claim; no match is weak
    # support for not-recent.
    if "records" in r:
        m = r["records"].get("match")
        if m:
            ov = float(r["records"].get("overlap") or 0.0)
            w = 2.0 if ov >= 0.5 else 1.0
            add("D", _v(-w / 2, w, -w / 2))
        else:
            add("D", _v(0.25, -0.5, 0.25))

    # archive (C): appearing late in images with good power refutes old origins (modern work);
    # present early rules out modern (favours the claim). Nulls weighted by detection power.
    if "archive" in r:
        imgs = r["archive"].get("images") or []
        years = list(range(1946, 2000, 4))
        ll_old = 0.0
        ll_new = [0.0] * len(years)
        for im in imgs:
            p = float(im.get("control_detect_rate") or 0.0) * 0.92
            p = min(max(p, 0.01), 0.97)
            seen = bool(im.get("seen"))
            yr = im.get("year", 2000)
            ll_old += math.log(p if seen else 1 - p)
            for k, y0 in enumerate(years):
                if yr >= y0:
                    ll_new[k] += math.log(p if seen else 1 - p)
                else:
                    ll_new[k] += math.log(0.03 if seen else 0.97)
        if imgs:
            mx = max(ll_new)
            ll_mod = mx + math.log(sum(math.exp(x - mx) for x in ll_new) / len(ll_new))
            d = max(-3.0, min(3.0, ll_mod - ll_old))
            if d > 0:
                add("C", _v(-d / 2, d, -d / 2))
            else:
                add("C", _v(0.0, 0.4 * d, 0.0))
        # mobility (M): repeated large offsets -> moves under present storms: refutes an
        # in-place ancient structure, favours storm boulders.
        big = [im for im in imgs if im.get("seen") and im.get("offset_m") is not None
               and im["offset_m"] > max(8.0, 2.5 * float(im.get("georef_error_m") or 0))]
        if len(big) >= 2:
            add("M", _v(-0.8, 0.0, 0.0, bs=0.8))

    # expert look (S): weak, unblinded; looks built favours built, not built favours natural.
    if "expert_look" in r:
        if r["expert_look"].get("looks_built"):
            add("S", _v(0.1, 0.3, -0.4))
        else:
            add("S", _v(-0.1, -0.3, 0.4))

    # survey (S): interlocked favours built; 'attached' scores 0 unless the substrate check
    # shows continuous rock (favours cracked-in-place / concretion) - otherwise ambiguous.
    sub = r.get("subbottom", {}).get("contact")
    if "survey" in r:
        bl = r["survey"].get("blocks") or []
        nb = max(1, len(bl))
        fi = sum(1 for b in bl if b.get("contact") == "interlocked") / nb
        fj = sum(1 for b in bl if b.get("contact") == "joint_bounded") / nb
        if fi >= 0.3:
            add("S", _v(0.4, 0.4, -0.8))
        elif fi == 0:
            add("S", _v(-0.2, 0.0, 0.2))
        if fj >= 0.2 and sub == "continuous_with_bedrock":
            add("S", _v(-0.5, -0.5, 1.0, bs=0.0))

    # subbottom: resting on sediment favours placed blocks (built) and refutes in-place rock;
    # continuous with bedrock the reverse; past burial favours a buried ancient site.
    if "subbottom" in r:
        if sub == "rests_on_sediment":
            add("M", _v(0.6, 0.6, -0.6, bs=0.0))
        elif sub == "continuous_with_bedrock":
            add("M", _v(-0.6, -0.6, 0.6, bs=0.0))
        if r["subbottom"].get("past_burial_evidence"):
            add("D", _v(0.4, -0.2, -0.2))
        else:
            add("D", _v(-0.2, 0.1, 0.1))

    # hydro (M), only after validation corrects the bias: mobile in 50-yr storms refutes an
    # old structure (favours storm boulders); below breaker forcing refutes survival in place;
    # above it favours the claim.
    if "hydro" in r and "hydro_validate" in r:
        h = r["hydro"]
        bias = float(r["hydro_validate"].get("bias_estimate") or 1.0) or 1.0
        us = [float(u) / bias for u in (h.get("u_crit_est_m_s") or []) if u is not None]
        if us:
            ub = float(h.get("u_breaker_est_m_s") or 0.0)
            u50 = float(h.get("u_storm50_est_m_s") or 0.0)
            fb = sum(1 for u in us if u < ub) / len(us)
            fs = sum(1 for u in us if u < u50) / len(us)
            buried = bool(r.get("subbottom", {}).get("past_burial_evidence"))
            if fs >= 0.5:
                add("M", _v(-1.0, 0.3, 0.0, bs=0.7))
            elif fb >= 0.6:
                w = 0.4 if buried else 0.8
                add("M", _v(-w, w / 2, w / 2))
            elif fb <= 0.3:
                add("M", _v(0.6, -0.2, -0.4))

    # pedestal (C), only after wear-rate calibration: long exposure favours the claim and
    # refutes recent works; short exposure refutes the claim.
    if "pedestal" in r and "pedestal_cal" in r:
        ps = [float(p) for p in (r["pedestal"].get("pedestal_mm") or []) if p is not None]
        wr = float(r["pedestal_cal"].get("wear_rate_mm_per_yr") or 0.0)
        if ps and wr > 0:
            ps.sort()
            T = ps[len(ps) // 2] / wr
            if T < 300:
                add("C", _v(-1.5, 1.0, 0.5))
            elif T < 1300:
                add("C", _v(-1.2, 1.2, 0.0))
            elif T < 3200:
                add("C", _v(-0.6, 0.6, 0.0))
            elif T < 4500:
                add("C", _v(0.4, -0.8, 0.4))
            else:
                add("C", _v(1.0, -2.0, 1.0))

    # bedding (M): concordant -> cracked in place (refutes); laid slabs -> favours built;
    # random -> transported/exhumed (refutes placement mildly, favours boulders/concretions).
    if "bedding" in r:
        bl = r["bedding"].get("blocks") or []
        nb = max(1, len(bl))
        fb = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] < 15) / nb
        fl = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] >= 15) / nb
        if fb >= 0.5:
            add("M", _v(-1.2, -1.2, 1.2, co=-0.5, bs=-0.5))
        elif fl >= 0.4:
            add("M", _v(0.6, 0.3, -0.9))
        elif fl + fb <= 0.25:
            add("M", _v(-0.5, 0.1, 0.4, br=-0.5))

    # refit (S): far along the wave approach refutes (wave transport); ~0 refutes (cracked in
    # place); near and downslope favours collapse of a placed structure.
    if "refit" in r:
        ds = [d for d in (r["refit"].get("displaced") or []) if d.get("matched")]
        if ds:
            wave = sum(1 for d in ds if d["distance_m"] > 5 and
                       (d["angle_to_wave_approach_deg"] < 30 or d["angle_to_wave_approach_deg"] > 150))
            inpl = sum(1 for d in ds if d["distance_m"] < 0.5)
            coll = sum(1 for d in ds if 0.5 <= d["distance_m"] <= 5 and d.get("downslope"))
            k = len(ds)
            if wave / k >= 0.5:
                add("S", _v(-0.8, -0.2, 0.0, bs=1.0))
            elif inpl / k >= 0.5:
                add("S", _v(-0.4, -0.4, 0.0, br=0.8))
            elif coll / k >= 0.5:
                add("S", _v(0.3, 0.3, -0.6))

    # parade (S): blind call rate relative to the raters' foils; type votes ancient vs recent.
    if "parade" in r:
        p = r["parade"]
        nat = float(p.get("natural_foil_called_built_rate") or 0.3)
        blt = float(p.get("built_foil_called_built_rate") or 0.8)
        cb = float(p.get("called_built_rate") or 0.0)
        z = (cb - nat) / max(0.05, blt - nat)
        if z >= 0.6:
            add("S", _v(0.2, 0.6, -0.8))
        elif z <= 0.2:
            add("S", _v(-0.2, -0.6, 0.8))
        tv = p.get("type_votes") or {}
        anc = tv.get("ancient_unknown", 0)
        rec = tv.get("roman", 0) + tv.get("corral", 0) + tv.get("modern", 0)
        if anc >= 4:
            add("S", _v(0.5, -0.5, 0.0))
        elif rec >= 5:
            add("S", _v(-0.5, 0.5, 0.0))

    # lab (L): authigenic concretion refutes the claim; exotic stone favours a recent work;
    # tool marks favour built.
    if "lab_sample" in r:
        lb = r["lab_sample"]
        mn = lb.get("mineralogy")
        if mn == "authigenic_concretion":
            add("L", _v(-2.0, -2.0, 0.0, br=-1.0, co=2.0, bs=-1.0))
        elif mn == "exotic_stone":
            add("L", _v(0.0, 1.0, -1.0))
        if lb.get("tool_marks"):
            add("L", _v(0.6, 0.6, -1.2))

    # artefacts (D): only a cluster (>=3 diagnostic) counts; prehistoric favours the claim,
    # a historic period refutes it; stray finds score 0.
    if "artefact_search" in r:
        a = r["artefact_search"]
        n = int(a.get("diagnostic_artefacts") or 0)
        per = a.get("period")
        dt = a.get("dated_organic_years")
        if n >= 3 and per:
            w = 1.0 if n < 8 else 1.4
            if per == "prehistoric":
                add("D", _v(w, -w / 2, -w / 2))
            else:
                add("D", _v(-w / 2, w, -w / 2))
            if dt is not None:
                dt = float(dt)
                if dt > 4500 and per == "prehistoric":
                    add("D", _v(0.6, -0.6, 0.0))
                elif dt < 2500 and per != "prehistoric":
                    add("D", _v(-0.6, 0.6, 0.0))

    # bracket (C): old emplacement favours the claim, young refutes it; no foundation contact
    # favours rock in place.
    if "bracket" in r:
        b = r["bracket"]
        res = b.get("result")
        if res == "bracket" and b.get("earliest_years") is not None:
            e = float(b["earliest_years"])
            l = float(b.get("latest_years") or e)
            mid = math.sqrt(max(e, 1) * max(l, 1))
            if mid > 4500:
                add("C", _v(2.0, -1.5, -0.5))
            elif mid < 2600:
                add("C", _v(-1.5, 2.0, -0.5))
            else:
                add("C", _v(0.3, 0.3, -0.6))
        elif res == "no_foundation_contact":
            add("C", _v(-0.6, -0.6, 1.2, bs=0.0))

    # crust (C): zero built-vs-natural weight; an old crust only rules out a younger recent work.
    if "encrust_c14" in r:
        c = float(r["encrust_c14"].get("crust_age_years") or 0)
        if c >= 2500:
            add("C", _v(0.0, -1.0, 0.0))
    return it


def lofo_status(items):
    """Verdict-level LOFO: (leader cell, full margin, min leave-one-family-out margin)."""
    tot = [0.0] * 5
    fam_tot = {}
    for fam, vec in items:
        ft = fam_tot.setdefault(fam, [0.0] * 5)
        for k in range(5):
            tot[k] += vec[k]
            ft[k] += vec[k]
    c = _cells(tot)
    lead = max(range(3), key=lambda k: c[k])
    margin = c[lead] - max(c[k] for k in range(3) if k != lead)
    loo = margin
    for fam, ft in fam_tot.items():
        cc = _cells([tot[k] - ft[k] for k in range(5)])
        m = cc[lead] - max(cc[k] for k in range(3) if k != lead)
        loo = min(loo, m)
    return lead, margin, loo


# ==================================================================== investigator
class Investigator:
    def __init__(self, info: dict):
        self.info = info
        self.costs = dict(info.get("costs", {}))
        self.budget = float(info.get("budget_usd", 60000.0))
        self.located = bool(info.get("located", True))
        self.spent = 0.0
        self.res: dict[str, dict] = {}
        self.mult: dict[str, float] = {}
        self.chrono = Chrono(info)
        self.verdict = "undetermined"
        self.reason = "no decision"
        self.n_blocks = int(info.get("n_blocks") or 10)
        self.n_disp = int(info.get("n_displaced") if info.get("n_displaced") is not None else 2)
        self.image_years = list(info.get("image_years") or range(1946, 2024, 7))
        nom = info.get("nominal", {})
        depths = ([info["depth_m"]] if info.get("depth_m") is not None
                  else list(info.get("candidate_depths_m") or [0, 8, 20]))
        self.depths = [float(d) for d in depths]
        self.drowned = {}
        self.wear_nom = {}
        for d in self.depths:
            k = str(int(round(d)))
            self.drowned[d] = float(nom.get("drowned_years_ago", {}).get(k, 8000.0))
            w = nom.get("wear_rate_mm_per_yr", {}).get(k, (0.02, 0.08))
            self.wear_nom[d] = (float(w[0]), float(w[1]))
        withheld = (not self.located) or (not info.get("footage", True))
        self.forced = ["records", "archive", "survey"] if withheld else []
        self._grid_cache: dict = {}
        self.audit = {t: self._admissible(t) for t in
                      ("records", "expert_look", "archive", "survey", "subbottom", "hydro",
                       "pedestal", "bedding", "refit", "parade", "lab_sample",
                       "artefact_search", "bracket", "encrust_c14")}

    # ---------------------------------------------------------------- costs / prerequisites
    def _cost(self, t):
        base = float(self.costs.get(t, 1e9))
        if t in self.mult:
            return base * self.mult[t]
        if not self.located and t not in DESK:
            return base * 3.0  # conservative until observed
        return base

    def _ok(self, t, done):
        if t in done or t not in self.costs:
            return False
        if t in NEEDS_SURVEY and "survey" not in done:
            return False
        if t == "hydro" and "survey" not in done and "footage_geometry" not in done:
            return False
        if t in ("parade", "footage_geometry") and not self.info.get("footage"):
            return False
        if t == "footage_geometry" and not (self.info.get("footage_scaled") and self.located):
            return False
        return True

    def _with_prereq(self, tests, done):
        seq, d = [], set(done)
        for t in tests:
            if t in d:
                continue
            if t in NEEDS_SURVEY and "survey" not in d:
                seq.append("survey"); d.add("survey")
            if t in ("hydro", "hydro_validate") and "survey" not in d and "footage_geometry" not in d:
                pre = "footage_geometry" if self._ok("footage_geometry", d) else "survey"
                seq.append(pre); d.add(pre)
            if not self._ok(t, d):
                return None
            seq.append(t); d.add(t)
        return tuple(seq) if seq else None

    def actions(self, done, second=False):
        acts = set()
        for t in self.audit:
            if not self.audit[t] or t in done:
                continue
            a = self._with_prereq([t], done)
            if a and (not second or len(a) == 1):
                acts.add(a)
        pairs = [("hydro_validate", "hydro"), ("pedestal_cal", "pedestal"),
                 ("subbottom", "bracket"), ("survey", "artefact_search"),
                 ("subbottom", "lab_sample")]
        for p in pairs:
            if p[1] in done or not self.audit.get(p[1]):
                continue
            a = self._with_prereq(list(p), done)
            if a and (not second or len(a) <= 2):
                acts.add(a)
        return sorted(acts)

    # ---------------------------------------------------------------- outcome grids
    def grid(self, test, res):
        """[(label, synthetic result, {sub: P(label|sub)})] from the NOTES ranges."""
        key = (test, "hydro_validate" in res, "pedestal_cal" in res, "archive" in res)
        if key in self._grid_cache:
            return self._grid_cache[key]
        g = self._make_grid(test, res)
        self._grid_cache[key] = g
        return g

    @staticmethod
    def _tab(rows, labels):
        """rows: {sub or group: probs list}; expand groups to subs."""
        groups = {"built": ["A", "R", "K", "M"], "recent": ["R", "K", "M"],
                  "boulders": ["BS", "BT", "BO"], "natural": ["BR", "CO", "BS", "BT", "BO"]}
        out = {}
        for k, probs in rows.items():
            for s in groups.get(k, [k]):
                out[s] = probs
        return [{s: out[s][i] for s in CSUB} for i in range(len(labels))]

    def _make_grid(self, test, res):
        nb = self.n_blocks
        if test == "records":
            labels = ["none", "corral_concession", "roman_inventory", "works_record"]
            other = [0.96, 0.0133, 0.0133, 0.0133]
            rows = {"natural": other, "A": other,
                    "K": [0.4, 0.6, 0, 0], "R": [0.4, 0, 0.6, 0], "M": [0.4, 0, 0, 0.6]}
            datas = [{"match": None, "overlap": 0.0}] + \
                    [{"match": m, "overlap": 0.8} for m in labels[1:]]
        elif test == "expert_look":
            labels = ["built", "not"]
            rows = {"A": [0.4, 0.6], "recent": [0.8, 0.2], "natural": [0.3, 0.7]}
            datas = [{"looks_built": True}, {"looks_built": False}]
        elif test == "archive":
            q = sum({0.0: 0.85, 8.0: 0.45, 20.0: 0.05}.get(d, 0.4) for d in self.depths) / len(self.depths)
            s = 1 - (1 - 0.92 * q) ** 3
            labels = ["early", "late", "none", "mobile"]
            old = [s, 0, 1 - s, 0]
            rows = {"A": old, "R": old, "K": old, "BR": old, "CO": old, "BT": old, "BO": old,
                    "M": [0.2 * s, 0.8 * s, 1 - s, 0], "BS": [0.25 * s, 0.25 * s, 1 - s, 0.5 * s]}
            ys = self.image_years

            def imgs(fn):
                return {"images": [dict(year=y, control_detect_rate=q, georef_error_m=2.0, **fn(y))
                                   for y in ys]}
            datas = [imgs(lambda y: {"seen": True, "offset_m": 1.0}),
                     imgs(lambda y: {"seen": y >= 1985, "offset_m": 1.0 if y >= 1985 else None}),
                     imgs(lambda y: {"seen": False, "offset_m": None}),
                     imgs(lambda y: {"seen": True, "offset_m": 20.0})]
        elif test == "survey":
            labels = ["interlocked", "free", "attached"]
            rows = {"recent": [0.5, 0.45, 0.05], "A": [0.3, 0.4, 0.3], "BR": [0.1, 0.2, 0.7],
                    "CO": [0.1, 0.5, 0.4], "boulders": [0.1, 0.85, 0.05]}

            def blocks(fi, fj):
                ni, nj = int(round(fi * nb)), int(round(fj * nb))
                c = ["interlocked"] * ni + ["joint_bounded"] * nj + ["free"] * max(0, nb - ni - nj)
                return {"blocks": [{"contact": x} for x in c[:nb]], "displaced_ids": []}
            datas = [blocks(0.4, 0.1), blocks(0.0, 0.1), blocks(0.0, 0.5)]
        elif test == "subbottom":
            labels, datas = [], []
            rows = {}
            for sed in (True, False):
                for bur in (True, False):
                    labels.append((sed, bur))
                    datas.append({"contact": "rests_on_sediment" if sed else "continuous_with_bedrock",
                                  "past_burial_evidence": bur})
            for s in CSUB:
                on = {"BR": 0.1, "CO": 0.2}.get(s, 0.8)
                bu = 0.35 if s == "A" else 0.1
                rows[s] = [(on if sed else 1 - on) * (bu if bur else 1 - bu) for sed, bur in labels]
        elif test == "hydro":
            bias = float(res.get("hydro_validate", {}).get("bias_estimate") or 1.0) or 1.0
            labels = ["storm", "below", "above"]
            rows = {"BS": [0.8, 0.15, 0.05], "BT": [0.15, 0.6, 0.25], "BO": [0.1, 0.5, 0.4],
                    "A": [0.05, 0.35, 0.6], "BR": [0.05, 0.35, 0.6], "CO": [0.15, 0.45, 0.4],
                    "recent": [0.1, 0.45, 0.45]}
            base = {"u_storm50_est_m_s": 2.0, "u_1755_est_m_s": 4.0, "u_breaker_est_m_s": 6.0}
            datas = [dict(base, u_crit_est_m_s=[u * bias] * nb) for u in (1.0, 4.5, 8.0)]
        elif test == "pedestal":
            edges = [300.0, 1300.0, 3200.0, 4500.0]
            reps = [150.0, 700.0, 2000.0, 3800.0, 7000.0]
            labels = list(range(5))
            cal = res.get("pedestal_cal", {}).get("wear_rate_mm_per_yr")
            sig = math.sqrt(0.35 ** 2 + 0.15 ** 2 + 0.1 ** 2)
            rows = {s: [0.0] * 5 for s in CSUB}
            for d in self.depths:
                D = self.drowned[d]
                win = {"R": (1700, 2200), "K": (60, 450), "M": (30, 80), "BS": (15, 120),
                       "BT": (265, 275), "BO": (2000, 3000), "BR": (0.1 * D, D),
                       "CO": (0.1 * D, D)}
                for s in CSUB:
                    if s == "A":
                        pe = _logbin_probs(0.8 * D, D, sig, edges)
                        pb = _logbin_probs(0.3 * D, D, sig, edges)
                        pr = [0.65 * x + 0.35 * y for x, y in zip(pe, pb)]
                    else:
                        lo, hi = win[s]
                        pr = _logbin_probs(min(lo, D), min(hi, D), sig, edges)
                    for i in range(5):
                        rows[s][i] += pr[i] / len(self.depths)
            w = float(cal) if cal else math.sqrt(self.wear_nom[self.depths[0]][0] *
                                                 self.wear_nom[self.depths[0]][1])
            datas = [{"pedestal_mm": [T * w] * nb} for T in reps]
        elif test == "bedding":
            labels = ["concordant", "laid", "random"]
            rows = {"BR": [0.8, 0.12, 0.08], "built": [0.12, 0.6, 0.28],
                    "CO": [0.05, 0.15, 0.8], "boulders": [0.05, 0.15, 0.8]}
            datas = [{"blocks": [{"dip_diff_deg": dd, "strike_diff_deg": sd}] * nb}
                     for dd, sd in ((3.0, 5.0), (3.0, 60.0), (40.0, 80.0))]
        elif test == "refit":
            if self.n_disp == 0:
                labels = ["none"]
                rows = {"natural": [1.0], "built": [1.0]}
                datas = [{"displaced": []}]
            else:
                labels = ["in_place", "collapse", "wave", "none"]
                rows = {"BR": [0.65, 0.12, 0.05, 0.18], "CO": [0.2, 0.15, 0.15, 0.5],
                        "boulders": [0.05, 0.12, 0.58, 0.25], "built": [0.1, 0.55, 0.1, 0.25]}
                k = max(1, self.n_disp)

                def disp(dist, ang, down):
                    return {"displaced": [{"matched": True, "distance_m": dist,
                                           "angle_to_wave_approach_deg": ang, "downslope": down}] * k}
                datas = [disp(0.1, 90.0, False), disp(2.0, 90.0, True), disp(10.0, 10.0, False),
                         {"displaced": []}]
        elif test == "parade":
            labels, datas, rows = [], [], {}
            calls = {"nat": 0.3, "amb": 0.55, "blt": 0.8}
            votes = {"anc": {"ancient_unknown": 4, "roman": 1, "corral": 1, "modern": 0},
                     "rec": {"ancient_unknown": 1, "roman": 5, "corral": 0, "modern": 0},
                     "mix": {"ancient_unknown": 2, "roman": 2, "corral": 1, "modern": 1}}
            for a in calls:
                for b in votes:
                    labels.append((a, b))
                    datas.append({"called_built_rate": calls[a], "natural_foil_called_built_rate": 0.3,
                                  "built_foil_called_built_rate": 0.8, "type_votes": votes[b]})
            for s in CSUB:
                if CELL_OF[s] == "natural":
                    sp, tp = {"nat": 0.6, "amb": 0.3, "blt": 0.1}, {"anc": 0.15, "rec": 0.15, "mix": 0.7}
                elif s == "A":
                    sp, tp = {"nat": 0.3, "amb": 0.45, "blt": 0.25}, {"anc": 0.5, "rec": 0.1, "mix": 0.4}
                else:
                    sp, tp = {"nat": 0.1, "amb": 0.3, "blt": 0.6}, {"anc": 0.1, "rec": 0.5, "mix": 0.4}
                rows[s] = [sp[a] * tp[b] for a, b in labels]
        elif test == "lab_sample":
            labels = ["auth", "exotic", "tool", "local"]
            rows = {"CO": [0.9, 0.02, 0.02, 0.06], "BR": [0.02, 0.03, 0.02, 0.93],
                    "boulders": [0.02, 0.05, 0.02, 0.91], "A": [0.02, 0.12, 0.3, 0.56],
                    "R": [0.02, 0.35, 0.3, 0.33], "M": [0.02, 0.35, 0.3, 0.33],
                    "K": [0.02, 0.1, 0.2, 0.68]}
            datas = [{"mineralogy": "authigenic_concretion", "tool_marks": False},
                     {"mineralogy": "exotic_stone", "tool_marks": False},
                     {"mineralogy": "local_bedrock", "tool_marks": True},
                     {"mineralogy": "local_bedrock", "tool_marks": False}]
        elif test == "artefact_search":
            D = sum(self.drowned.values()) / len(self.drowned)
            labels = ["prehist", "roman", "post_medieval", "modern", "stray", "none"]
            rows = {"A": [0.45, 0, 0, 0, 0.05, 0.5], "R": [0, 0.5, 0, 0, 0.05, 0.45],
                    "K": [0, 0, 0.5, 0, 0.05, 0.45], "M": [0, 0, 0, 0.5, 0.05, 0.45],
                    "natural": [0.02, 0.02, 0.02, 0.02, 0.25, 0.67]}
            datas = [{"diagnostic_artefacts": 5, "period": "prehistoric", "dated_organic_years": D},
                     {"diagnostic_artefacts": 5, "period": "roman", "dated_organic_years": 1950.0},
                     {"diagnostic_artefacts": 5, "period": "post_medieval", "dated_organic_years": 250.0},
                     {"diagnostic_artefacts": 5, "period": "modern", "dated_organic_years": None},
                     {"diagnostic_artefacts": 1, "period": None, "dated_organic_years": None},
                     {"diagnostic_artefacts": 0, "period": None, "dated_organic_years": None}]
        elif test == "bracket":
            labels = ["nfc", "nodat", "old", "roman", "young", "vyoung"]
            rows = {"BR": [0.85, 0.1, 0.0125] + [0.0125] * 3, "CO": [0.85, 0.1] + [0.0125] * 4,
                    "A": [0.03, 0.3, 0.67, 0, 0, 0], "R": [0.03, 0.3, 0, 0.67, 0, 0],
                    "K": [0.03, 0.3, 0, 0, 0.67, 0], "M": [0.03, 0.3, 0, 0, 0, 0.67],
                    "BS": [0.1, 0.3, 0, 0, 0, 0.6], "BT": [0.1, 0.3, 0, 0, 0.6, 0],
                    "BO": [0.1, 0.3, 0, 0.6, 0, 0]}
            D = sum(self.drowned.values()) / len(self.drowned)

            def br(e, l):
                return {"result": "bracket", "earliest_years": e, "latest_years": l}
            datas = [{"result": "no_foundation_contact"}, {"result": "no_datable_material"},
                     br(1.15 * D, 0.95 * D), br(2300.0, 1700.0), br(400.0, 150.0), br(90.0, 30.0)]
        else:  # encrust_c14 and anything else: no grid -> no worth
            return []
        probs = self._tab(rows, labels)
        out = []
        for lab, dat, pr in zip(labels, datas, probs):
            d = dict(dat)
            d["test"] = test
            out.append((lab, d, pr))
        return out

    def _admissible(self, test):
        """Symmetry audit: a test is worth buying only if some outcome favours built over
        natural and another favours natural over built (or the same for ancient vs recent)."""
        g = self._make_grid(test, {})
        if not g:
            return False
        dirs = set()
        for _, _, p in g:
            bu = max(p[s] for s in CSUB if CELL_OF[s] != "natural")
            na = max(p[s] for s in CSUB if CELL_OF[s] == "natural")
            an = p["A"]
            re = max(p[s] for s in ("R", "K", "M"))
            if bu > 1.5 * na + 1e-9:
                dirs.add("bn+")
            if na > 1.5 * bu + 1e-9:
                dirs.add("bn-")
            if an > 1.5 * re + 1e-9:
                dirs.add("ar+")
            if re > 1.5 * an + 1e-9:
                dirs.add("ar-")
        return ({"bn+", "bn-"} <= dirs) or ({"ar+", "ar-"} <= dirs)

    # ---------------------------------------------------------------- state evaluation
    def evaluate(self, res):
        """(commit cell or None, alive sub-origins, conflict flag, lofo tuple)."""
        key = tuple(sorted((t, id(d)) for t, d in res.items()))
        hit = self._eval_cache.get(key)
        if hit is not None:
            return hit
        lead, margin, loo = lofo_status(score_items(res))
        self.chrono.data = res
        alive, _ = self.chrono.survivors()
        alive_cells = {CELL_OF[s] for s in alive}
        conflict = not alive
        commit = None
        if not conflict:
            lc = CELLS[lead]
            if margin >= TAU and loo >= TAU and lc in alive_cells:
                commit = lc
            elif alive_cells == {lc}:
                commit = lc
        out = (commit, alive, conflict, (lead, margin, loo))
        self._eval_cache[key] = out
        return out

    @staticmethod
    def weights(alive):
        cells = {}
        for s in alive:
            cells.setdefault(CELL_OF[s], []).append(s)
        w = {}
        for c, subs in cells.items():
            for s in subs:
                w[s] = 1.0 / len(cells) / len(subs)
        return w

    def outcomes(self, action, res):
        """Enumerate joint outcomes of an action: [(res', {sub: P})]."""
        cur = [(res, {s: 1.0 for s in CSUB})]
        for t in action:
            nxt = []
            for r0, p0 in cur:
                g = self.grid(t, r0)
                if not g:
                    return []
                for _, dat, p in g:
                    pj = {s: p0[s] * p[s] for s in CSUB}
                    if max(pj.values()) < MIN_P:
                        continue
                    r1 = dict(r0)
                    r1[t] = dat
                    nxt.append((r1, pj))
            cur = nxt
        return cur

    def p_robust(self, res, action, w):
        tot = 0.0
        for r1, pj in self.outcomes(action, res):
            po = sum(w[s] * pj[s] for s in w)
            if po < MIN_P:
                continue
            if self.evaluate(r1)[0] is not None:
                tot += po
        return tot

    def worth(self, action, room):
        c = sum(self._cost(t) for t in action)
        if c > room:
            return None
        _, alive, _, _ = self.evaluate(self.res)
        w = self.weights(alive)
        done2 = set(self.res) | set(action)
        val = 0.0
        for r1, pj in self.outcomes(action, self.res):
            po = sum(w[s] * pj[s] for s in w)
            if po < MIN_P:
                continue
            commit, alive1, conflict, _ = self.evaluate(r1)
            if commit is not None:
                val += po * V_VERDICT
                continue
            if conflict:
                continue
            w1 = self.weights(alive1)
            best = 0.0
            for b in self.actions(done2, second=True):
                cb = sum(self._cost(t) for t in b)
                if cb > room - c:
                    continue
                v = self.p_robust(r1, b, w1) * V_VERDICT - cb
                best = max(best, v)
            val += po * best
        return val - c

    # ---------------------------------------------------------------- choice
    def _choose(self):
        self._eval_cache = {}
        commit, alive, conflict, (lead, margin, loo) = self.evaluate(self.res)
        tag = (f"LOFO leader {CELLS[lead]} margin {margin:.2f} min-LOO {loo:.2f}; "
               f"consistent sub-origins {sorted(alive)}; tests {sorted(self.res)}")
        if conflict:
            self.verdict, self.reason = "undetermined", "constraints conflict after recheck; " + tag
            return None
        if commit is not None:
            self.verdict, self.reason = commit, "robust and not vetoed; " + tag
            return None
        while self.forced:
            t = self.forced.pop(0)
            if self._ok(t, self.res) and self.spent + self._cost(t) <= self.budget:
                return t
        room = self.budget - self.spent
        best, best_v = None, 0.0
        for a in self.actions(set(self.res)):
            v = self.worth(a, room)
            if v is not None and v > best_v:
                best, best_v = a, v
        if best is None:
            self.verdict, self.reason = "undetermined", "no action pays for itself; " + tag
            return None
        return best[0]

    def next_test(self, data):
        if data is not None:
            t = data.get("test")
            self.res[t] = data
            so_far = data.get("cost_usd_so_far")
            if so_far is not None:
                delta = float(so_far) - self.spent
                base = float(self.costs.get(t, 0) or 0)
                if base > 0:
                    self.mult[t] = max(1.0, delta / base)
                self.spent = float(so_far)
            else:
                self.spent += self._cost(t)
        try:
            nxt = self._choose()
        except Exception as e:  # never crash the scenario
            self.verdict, self.reason = "undetermined", f"error {e!r}"
            nxt = None
        if nxt is not None and (self.spent + self._cost(nxt) > self.budget
                                or not self._ok(nxt, self.res)):
            self.verdict, self.reason = "undetermined", "budget or prerequisite guard"
            nxt = None
        return {"test": nxt} if nxt else None

    def conclude(self) -> dict:
        return {"verdict": self.verdict, "reason": self.reason}
