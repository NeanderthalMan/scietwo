"""Trap-counterfactual investigator.

1. Plain signed scorer. Every test result becomes a hand-set log-likelihood-ratio vector over
   (ancient_built, recent_built, natural), the same size both ways. Each rule says which
   reading favours the claim (ancient_built) and which refutes it. There are no calibration
   gates. Readings are taken at face value: young crust counts as recent, 'attached' as
   natural, stray finds as built, and transport thresholds go uncorrected unless validated.
   Only the trap rule discounts them.

2. Trap catalogue (traps.py). A trap names a channel that a wrong origin can fake. It has a
   trigger, the classes it fakes, a counterfactual that reinterprets that channel as the
   trap's artefact, and the tests that unmask it.

3. Commit rule. Commit the leader V only if V still leads with margin >= TAU (a) on the
   full evidence, (b) under each relevant triggered trap's counterfactual on its own, and
   (c) under all relevant triggered traps applied together. A trap is relevant when it fakes
   V or fakes against V's main rival.

4. Buying rule. If a trap breaks the commit, buy that trap's unmasker with the best
   discriminating power per dollar. Otherwise buy by plain lead-vs-second power per dollar.
   Every purchase must fit under min(budget, CAP). When nothing fits, or nothing is worth
   its cost, commit V if the commit rule holds and return undetermined otherwise.

Ablations and controls are selected with environment variables, so the defaults below are
the method: SOLVER_MODE (trap | margin | shuffled_loo | scrambled | trap_nobuy |
trap_nojoint | trap_off_all), SOLVER_TAU, SOLVER_CAP (US$, 0 = uncapped).
Standard library only. Decides from test results and info() alone.
"""
from __future__ import annotations

import math
import os
import random

import traps as trapmod

CLASSES = ("ancient_built", "recent_built", "natural")
A, R, N = 0, 1, 2

MODE = os.environ.get("SOLVER_MODE", "trap")
TAU = float(os.environ.get("SOLVER_TAU", "1.5"))  # tuned on --subset
CAP = float(os.environ.get("SOLVER_CAP", "0"))      # 0 = no extra cap beyond the budget
VALUE_CAP = float(os.environ.get("SOLVER_VALUE_CAP", "0.25"))  # min nats per US$10k

# Hand-set discriminating power (expected |LLR|, nats) per class pair, for plain buying.
# Pairs: (A,R), (A,N), (R,N).
POWER = {
    "records":         (1.0, 0.2, 1.0),
    "archive":         (0.8, 0.3, 0.6),
    "expert_look":     (0.2, 0.3, 0.4),
    "encrust_c14":     (0.4, 0.1, 0.3),
    "survey":          (0.2, 0.5, 0.5),
    "subbottom":       (0.4, 0.8, 0.6),
    "hydro":           (0.4, 0.8, 0.4),
    "hydro_validate":  (0.1, 0.3, 0.1),
    "pedestal":        (1.3, 0.3, 1.0),
    "pedestal_cal":    (0.5, 0.1, 0.4),
    "bedding":         (0.5, 1.0, 0.7),
    "refit":           (0.2, 0.6, 0.5),
    "parade":          (0.7, 0.6, 0.8),
    "lab_sample":      (0.6, 1.0, 1.2),
    "artefact_search": (1.2, 0.9, 0.7),
    "bracket":         (2.2, 1.2, 1.2),
}
# Calibrations are only worth buying for a test already bought.
CAL_OF = {"hydro_validate": "hydro", "pedestal_cal": "pedestal"}
NEEDS_SURVEY = {"subbottom", "pedestal", "bedding", "refit", "lab_sample", "artefact_search",
                "bracket"}
DESK = {"expert_look", "records"}


def _pair_index(a, b):
    a, b = sorted((a, b))
    return {(A, R): 0, (A, N): 1, (R, N): 2}[(a, b)]


def _v(a=0.0, r=0.0, n=0.0):
    return [a, r, n]


def _neutral_an(vec):
    m = (vec[A] + vec[N]) / 2.0
    return [m, vec[R], m]


# ===================================================================== scorer
def _archive_llr(imgs):
    """Present-early (long-standing) vs appeared-late likelihood from dated images, with each
    image's measured detection power. Positive = appeared late (modern work)."""
    years = list(range(1946, 2000, 4))
    ll_old, ll_new = 0.0, [0.0] * len(years)
    for im in imgs:
        p = min(max(float(im.get("control_detect_rate") or 0.0) * 0.92, 0.01), 0.97)
        seen = bool(im.get("seen"))
        yr = im.get("year", 2000)
        ll_old += math.log(p if seen else 1 - p)
        for k, y0 in enumerate(years):
            if yr >= y0:
                ll_new[k] += math.log(p if seen else 1 - p)
            else:
                ll_new[k] += math.log(0.03 if seen else 0.97)
    mx = max(ll_new)
    ll_mod = mx + math.log(sum(math.exp(x - mx) for x in ll_new) / len(ll_new))
    return max(-3.0, min(3.0, ll_mod - ll_old))


def score(res, info, opts=None, bias_override=None, ped_scale=1.0):
    """List of (channel, test, llr_vec, note). `opts` applies trap counterfactuals."""
    o = opts or {}
    it = []

    def add(ch, test, vec, note):
        it.append((ch, test, vec, note))

    # records: a matching record of a recent work refutes the claim (favours recent);
    # no match is weak support for not-recent.
    if "records" in res:
        m = res["records"].get("match")
        if m:
            ov = float(res["records"].get("overlap") or 0.0)
            w = 2.0 if ov >= 0.5 else 1.0
            add("records", "records", _v(-w / 2, w, -w / 2), f"record {m}")
        else:
            add("records", "records", _v(0.25, -0.5, 0.25), "no record")

    # archive: present early favours long-standing (claim, or natural) over modern works;
    # appearing late refutes the claim (modern work).
    if "archive" in res:
        imgs = res["archive"].get("images") or []
        if o.get("archive_lowpower_null") == "drop":
            imgs = [im for im in imgs if im.get("seen") or
                    float(im.get("control_detect_rate") or 0) >= trapmod.LOW_POWER]
            if trapmod.EXTENDED:
                # sand cover: any image can miss a feature; drop the SAND_NULLS strongest nulls
                nulls = sorted((im for im in imgs if not im.get("seen")),
                               key=lambda im: -float(im.get("control_detect_rate") or 0))
                drop = {id(im) for im in nulls[:trapmod.SAND_NULLS]}
                imgs = [im for im in imgs if id(im) not in drop]
        if imgs:
            d = _archive_llr(imgs)
            if d > 0:
                add("archive", "archive", _v(-d / 2, d, -d / 2), f"archive late ({d:.2f})")
            else:
                add("archive", "archive", _v(0.0, 0.4 * d, 0.0), f"archive early ({d:.2f})")
        allimgs = res["archive"].get("images") or []
        big = [im for im in allimgs if im.get("seen") and im.get("offset_m") is not None
               and im["offset_m"] > max(8.0, 2.5 * float(im.get("georef_error_m") or 0))]
        # mobility: repeated large offsets -> moved by present storms (refutes in-place
        # ancient, favours storm boulders); no such moves is neutral.
        if len(big) >= 2:
            add("mobility", "archive", _v(-0.8, 0.0, 0.8), "archive: mobile")

    builtlook_zero = o.get("builtlook") == "zero"
    notbuilt_neutral = o.get("notbuilt") == "neutral_AN"

    def surf(test, vec, note, built):
        if built and builtlook_zero:
            return
        if (not built) and notbuilt_neutral:
            vec = _neutral_an(vec)
        add("surface", test, vec, note)

    # expert look: built-looking favours built, natural-looking refutes (weak, unblinded).
    if "expert_look" in res:
        if res["expert_look"].get("looks_built"):
            surf("expert_look", _v(0.1, 0.3, -0.4), "expert: built", True)
        else:
            surf("expert_look", _v(-0.1, -0.3, 0.4), "expert: natural", False)

    # survey: interlocked blocks favour built; no interlocking favours natural;
    # attached (joint-bounded) read at face value as natural.
    if "survey" in res:
        bl = res["survey"].get("blocks") or []
        nb = max(1, len(bl))
        fi = sum(1 for b in bl if b.get("contact") == "interlocked") / nb
        if fi >= 0.3:
            surf("survey", _v(0.4, 0.4, -0.8), f"interlocked {fi:.2f}", True)
        elif fi == 0:
            surf("survey", _v(-0.2, 0.0, 0.2), "no interlocking", False)
        fj = trapmod.attached_fraction(res)
        if fj >= 0.2:
            vec = _v(-0.6, -0.4, 1.0)
            if o.get("attached") == "neutral_AN":
                vec = _neutral_an(vec)
            add("attached", "survey", vec, f"attached {fj:.2f}")

    # subbottom: resting on sediment favours placed; continuous with bedrock refutes;
    # past burial favours an ancient site shielded during the rise, none is weak refutation.
    if "subbottom" in res:
        sub = res["subbottom"].get("contact")
        if sub == "rests_on_sediment":
            add("substrate", "subbottom", _v(0.6, 0.6, -0.6), "rests on sediment")
        elif sub == "continuous_with_bedrock":
            add("substrate", "subbottom", _v(-0.6, -0.6, 0.6), "continuous with bedrock")
        if res["subbottom"].get("past_burial_evidence"):
            add("burial", "subbottom", _v(0.4, -0.2, -0.2), "past burial")
        else:
            add("burial", "subbottom", _v(-0.2, 0.1, 0.1), "no past burial")

    # hydro: corrected thresholds (validated bias, else uncorrected) below the 50-yr storm or
    # the breaker-zone forcing of the claimed age refute survival in place (natural/recent);
    # thresholds above it favour a placed structure that survived.
    if "hydro" in res:
        h = res["hydro"]
        if bias_override is not None:
            bias = bias_override
        elif "hydro_validate" in res:
            bias = float(res["hydro_validate"].get("bias_estimate") or 1.0) or 1.0
        else:
            bias = 1.0
        us = [float(u) / bias for u in (h.get("u_crit_est_m_s") or [])]
        if us:
            ub = float(h.get("u_breaker_est_m_s") or 0.0)
            u50 = float(h.get("u_storm50_est_m_s") or 0.0)
            fb = sum(1 for u in us if u < ub) / len(us)
            fs = sum(1 for u in us if u < u50) / len(us)
            if fs >= 0.5:
                add("transport", "hydro", _v(-1.0, 0.3, 0.7), f"mobile in 50-yr storm {fs:.2f}")
            elif fb >= 0.6:
                add("transport", "hydro", _v(-0.8, 0.4, 0.4), f"below breaker {fb:.2f}")
            elif fb <= 0.3:
                add("transport", "hydro", _v(0.6, -0.2, -0.4), f"survives breaker {fb:.2f}")

    # pedestal: exposure age = median pedestal / wear rate (measured, else nominal mid-range
    # for the depth). Long exposure favours the claim; short exposure refutes it.
    if "pedestal" in res:
        ps = sorted(float(p) for p in (res["pedestal"].get("pedestal_mm") or [])
                    if p is not None)
        wr = 0.0
        if "pedestal_cal" in res:
            wr = float(res["pedestal_cal"].get("wear_rate_mm_per_yr") or 0.0)
        else:
            depth = info.get("depth_m")
            rng = (info.get("nominal") or {}).get("wear_rate_mm_per_yr", {})
            key = None if depth is None else str(int(round(float(depth))))
            if key in rng:
                lo, hi = rng[key]
                wr = math.sqrt(lo * hi)
        if ps and wr > 0:
            T = ps[len(ps) // 2] / wr * ped_scale
            if T < 300:
                vec = _v(-1.5, 1.0, 0.5)
            elif T < 1300:
                vec = _v(-1.2, 1.2, 0.0)
            elif T < 3200:
                vec = _v(-0.6, 0.6, 0.0)
            elif T < 4500:
                vec = _v(0.4, -0.8, 0.4)
            else:
                vec = _v(1.0, -2.0, 1.0)
            if "pedestal_cal" not in res:
                vec = [0.6 * x for x in vec]   # nominal wear rate spans 4x
            add("pedestal", "pedestal", vec, f"exposure {T:.0f} yr")

    # bedding: dip and strike both matching bedrock -> cracked in place (refutes); dip
    # matching with random strike -> laid slabs (favours built); both random -> transported
    # or exhumed (refutes placement mildly).
    if "bedding" in res:
        bl = res["bedding"].get("blocks") or []
        nb = max(1, len(bl))
        fbd = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] < 15) / nb
        fl = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] >= 15) / nb
        if fbd >= 0.5:
            add("bedding", "bedding", _v(-1.2, -1.2, 1.2), f"bedding concordant {fbd:.2f}")
        elif fl >= 0.4:
            add("bedding", "bedding", _v(0.6, 0.3, -0.9), f"laid slabs {fl:.2f}")
        elif fl + fbd <= 0.25:
            add("bedding", "bedding", _v(-0.5, 0.1, 0.4), "bedding random")

    # refit: far along the wave approach -> wave transport (refutes); ~0 -> cracked in place
    # (refutes); near and downslope -> collapse of a placed structure (favours built).
    if "refit" in res:
        ds = [d for d in (res["refit"].get("displaced") or []) if d.get("matched")]
        if ds:
            k = len(ds)
            wave = sum(1 for d in ds if d["distance_m"] > 5 and
                       (d["angle_to_wave_approach_deg"] < 30 or d["angle_to_wave_approach_deg"] > 150))
            inpl = sum(1 for d in ds if d["distance_m"] < 0.5)
            coll = sum(1 for d in ds if 0.5 <= d["distance_m"] <= 5 and d.get("downslope"))
            if wave / k >= 0.5:
                add("refit", "refit", _v(-0.8, -0.2, 1.0), "refit: wave transport")
            elif inpl / k >= 0.5:
                add("refit", "refit", _v(-0.4, -0.4, 0.8), "refit: in place")
            elif coll / k >= 0.5:
                add("refit", "refit", _v(0.3, 0.3, -0.6), "refit: collapse")

    # parade: blind call rate relative to the raters' own foils (built-looking favours built,
    # natural-looking refutes); type votes split ancient vs recent.
    if "parade" in res:
        p = res["parade"]
        z = trapmod.parade_z(p)
        if z >= 0.6:
            surf("parade", _v(0.2, 0.6, -0.8), f"parade built z={z:.2f}", True)
        elif z <= 0.2:
            surf("parade", _v(-0.2, -0.6, 0.8), f"parade natural z={z:.2f}", False)
        tv = p.get("type_votes") or {}
        anc = tv.get("ancient_unknown", 0)
        rec = tv.get("roman", 0) + tv.get("corral", 0) + tv.get("modern", 0)
        if anc >= 4:
            add("parade_type", "parade", _v(0.5, -0.5, 0.0), "parade votes ancient")
        elif rec >= 5:
            add("parade_type", "parade", _v(-0.5, 0.5, 0.0), "parade votes recent")

    # lab: authigenic concretion refutes strongly; exotic stone favours a recent work over
    # ancient (local stone) and natural; tool marks favour built.
    if "lab_sample" in res:
        lb = res["lab_sample"]
        mn = lb.get("mineralogy")
        if mn == "authigenic_concretion":
            add("lab", "lab_sample", _v(-2.0, -2.0, 2.0), "concretion")
        elif mn == "exotic_stone":
            add("lab", "lab_sample", _v(0.0, 1.0, -1.0), "exotic stone")
        if lb.get("tool_marks"):
            add("lab", "lab_sample", _v(0.6, 0.6, -1.2), "tool marks")

    # artefacts: prehistoric finds favour the claim, later-period finds refute it (recent);
    # an old date favours the claim, a young one refutes it. Read at face value here; finds
    # not in a cluster (stray) are what trap T3 discounts. No finds: mild refutation.
    if "artefact_search" in res:
        a = res["artefact_search"]
        n = int(a.get("diagnostic_artefacts") or 0)
        per = a.get("period")
        dt = a.get("dated_organic_years")
        stray = n < 3
        zero = stray and o.get("stray") == "zero"
        if n > 0 and per and not zero:
            w = 0.6 if n < 3 else (1.0 if n < 8 else 1.4)
            if per == "prehistoric":
                add("artefact", "artefact_search", _v(w, -w / 2, -w / 2), f"{n} prehistoric finds")
            else:
                add("artefact", "artefact_search", _v(-w / 2, w, -w / 2), f"{n} {per} finds")
        if dt is not None and not zero:
            dt = float(dt)
            if dt > 4500:
                add("artefact", "artefact_search", _v(0.6, -0.6, 0.0), f"dated {dt:.0f}")
            elif dt < 2500:
                add("artefact", "artefact_search", _v(-0.6, 0.6, 0.0), f"dated {dt:.0f}")
        if n == 0 and dt is None:
            add("artefact", "artefact_search", _v(-0.2, 0.0, 0.2), "no finds")

    # bracket: emplacement older than ~4.5 ka favours the claim, younger than ~2.6 ka refutes
    # it (recent); no foundation contact favours natural.
    if "bracket" in res:
        b = res["bracket"]
        rr = b.get("result")
        if rr == "bracket" and b.get("earliest_years") is not None:
            e = float(b["earliest_years"])
            l = float(b.get("latest_years") or e)
            mid = math.sqrt(max(e, 1) * max(l, 1))
            if mid > 4500:
                add("bracket", "bracket", _v(2.0, -1.5, -0.5), f"bracket {l:.0f}-{e:.0f}")
            elif mid < 2600:
                add("bracket", "bracket", _v(-1.5, 2.0, -0.5), f"bracket {l:.0f}-{e:.0f}")
            else:
                add("bracket", "bracket", _v(0.3, 0.3, -0.6), f"bracket {l:.0f}-{e:.0f}")
        elif rr == "no_foundation_contact":
            add("bracket", "bracket", _v(-0.6, -0.6, 1.2), "no foundation contact")

    # crust, read at face value: a young crust says recent work (refutes the claim), an old
    # crust rules a recent work out (favours the claim and natural alike).
    if "encrust_c14" in res and o.get("crust") != "zero":
        c = float(res["encrust_c14"].get("crust_age_years") or 0)
        if c >= trapmod.YOUNG_CRUST_YEARS:
            add("crust", "encrust_c14", _v(0.5, -1.0, 0.5), f"crust {c:.0f}")
        else:
            add("crust", "encrust_c14", _v(-0.5, 1.0, -0.5), f"crust {c:.0f}")
    return it


def totals(items, drop_tests=()):
    t = [0.0, 0.0, 0.0]
    for _, test, vec, _ in items:
        if test in drop_tests:
            continue
        for k in range(3):
            t[k] += vec[k]
    return t


def margin_of(t, v):
    rival = max((k for k in range(3) if k != v), key=lambda k: t[k])
    return t[v] - t[rival], rival


# ===================================================================== investigator
class Investigator:
    def __init__(self, info: dict):
        self.info = info
        self.costs = dict(info.get("costs", {}))
        self.budget = float(info.get("budget_usd", 60000.0))
        self.limit = min(self.budget, CAP) if CAP > 0 else self.budget
        self.located = bool(info.get("located", True))
        self.spent = 0.0
        self.res: dict[str, dict] = {}
        self.mult: dict[str, float] = {}
        self.queue: list[str] = []
        self.pending = None
        self.verdict = "undetermined"
        self.reason = "no decision"
        # Withheld location/footage removes claimant surface evidence only; open on an
        # independent path (records, then archive, then the diver survey).
        withheld = (not self.located) or (not info.get("footage", True))
        self.forced = ["records", "archive", "survey"] if withheld else ["records"]
        self.traps = trapmod.TRAPS
        if MODE == "scrambled":
            self.traps = trapmod.scrambled(trapmod.TRAPS)
        # Control (b): families assigned round-robin over a fixed shuffle of the tests.
        tests = sorted(POWER)
        random.Random(12345).shuffle(tests)
        self.shuf_family = {t: i % 5 for i, t in enumerate(tests)}

    # ------------------------------------------------------------ costs and plans
    def _cost(self, t):
        base = float(self.costs.get(t, 1e9))
        if t in self.mult:
            return base * self.mult[t]
        if not self.located and t not in DESK:
            return base * 3.0
        return base

    def _plan(self, key):
        """Tests to buy for this option (prerequisites first), or None if impossible."""
        if key in self.res:
            return None
        if key in CAL_OF and CAL_OF[key] not in self.res:
            return None
        if key == "parade" and not self.info.get("footage"):
            return None
        pre = []
        if key in NEEDS_SURVEY and "survey" not in self.res:
            pre = ["survey"]
        if key == "hydro" and "survey" not in self.res and "footage_geometry" not in self.res:
            pre = ["footage_geometry"] if (self.info.get("footage_scaled") and self.located) \
                else ["survey"]
        return pre + [key]

    def _affordable(self, plan):
        cost = sum(self._cost(t) for t in plan)
        return cost if self.spent + cost <= self.limit else None

    # ------------------------------------------------------------ commit check
    def _cf_margin(self, v, opts):
        """Margin of v under a counterfactual; 'worst' options take the worst case for v."""
        biases = [None]
        if opts.get("transport") == "worst" and "hydro" in self.res:
            if "hydro_validate" in self.res:
                b = float(self.res["hydro_validate"].get("bias_estimate") or 1.0) or 1.0
                biases = [b * 0.85, b * 1.15]
            else:
                lo, hi = (self.info.get("nominal") or {}).get("equation_bias_factor", [0.4, 2.0])
                biases = [float(lo), float(hi)]
        scales = [1.0]
        if opts.get("pedestal") == "worst" and "pedestal" in self.res:
            scales = [1.0 / trapmod.SCOUR_FACTOR, trapmod.SCOUR_FACTOR]
        best = None
        for bb in biases:
            for sc in scales:
                m = margin_of(totals(score(self.res, self.info, opts, bias_override=bb,
                                           ped_scale=sc)), v)
                if best is None or m[0] < best[0]:
                    best = m
        return best

    def _check(self):
        """(V, margin, rival, breaking) where breaking = (trap, cf_margin, cf_rival) or None
        when the commit rule holds."""
        items = score(self.res, self.info)
        t = totals(items)
        v = max(range(3), key=lambda k: t[k])
        m, rival = margin_of(t, v)
        self.items = items
        if m < TAU:
            return v, m, rival, ("base", m, rival)
        if MODE in ("margin", "trap_off_all"):
            return v, m, rival, None
        if MODE == "shuffled_loo":
            worst = None
            for f in range(5):
                drop = [k for k, ff in self.shuf_family.items() if ff == f]
                mm, rr = margin_of(totals(items, drop), v)
                if worst is None or mm < worst[1]:
                    worst = (f"family{f}", mm, rr)
            return v, m, rival, (worst if worst[1] < TAU else None)
        active = [tr for tr in self.traps if tr["trigger"](self.res)
                  and (v in tr["fakes"] or rival in tr["against"])]
        worst = None
        for tr in active:
            mm, rr = self._cf_margin(v, tr["cf"])
            if mm < TAU and (worst is None or mm < worst[1]):
                worst = (tr, mm, rr)
        if worst is None and len(active) > 1 and MODE != "trap_nojoint":
            joint = {}
            for tr in active:
                joint.update(tr["cf"])
            mm, rr = self._cf_margin(v, joint)
            if mm < TAU:
                # attribute the joint failure to the trap whose unmaskers are cheapest to try
                worst = ({"name": "joint", "unmaskers": {
                    k: p for tr in active for k, p in tr["unmaskers"].items()}}, mm, rr)
        return v, m, rival, worst

    # ------------------------------------------------------------ choice
    def _plain_buy(self, v, rival):
        pair = _pair_index(v, rival)
        best, best_val = None, 0.0
        for key in POWER:
            plan = self._plan(key)
            if not plan:
                continue
            cost = self._affordable(plan)
            if cost is None:
                continue
            val = POWER[key][pair] / (cost / 10000.0)
            if val > best_val:
                best, best_val = plan, val
        return best, best_val

    def _unmask_buy(self, unmaskers):
        best, best_val = None, 0.0
        for key, pw in unmaskers.items():
            plan = self._plan(key)
            if not plan:
                continue
            cost = self._affordable(plan)
            if cost is None:
                continue
            val = pw / (cost / 10000.0)
            if val > best_val:
                best, best_val = plan, val
        return best, best_val

    def _choose(self):
        if self.queue:
            return self.queue.pop(0)
        while self.forced:
            t = self.forced.pop(0)
            if t not in self.res and self.spent + self._cost(t) <= self.limit:
                return t
        v, m, rival, breaking = self._check()
        notes = "; ".join(n for _, _, _, n in self.items)
        if breaking is None:
            self.verdict = CLASSES[v]
            self.reason = f"margin {m:.2f} survives triggered traps; {notes}"
            return None
        trap, cf_m, cf_rival = breaking
        best = None
        if isinstance(trap, dict) and MODE != "trap_nobuy":
            best, val = self._unmask_buy(trap["unmaskers"])
            if best is not None and val < VALUE_CAP:
                best = None
        if best is None:
            best, val = self._plain_buy(v, cf_rival)
            if best is not None and val < VALUE_CAP:
                best = None
        if best is None:
            name = trap["name"] if isinstance(trap, dict) else trap
            self.verdict = "undetermined"
            self.reason = (f"leader {CLASSES[v]} margin {m:.2f}; {name} leaves {cf_m:.2f} vs "
                           f"{CLASSES[cf_rival]}; nothing affordable worth buying; {notes}")
            return None
        self.queue = best[1:]
        return best[0]

    def next_test(self, data):
        if data is not None:
            t = data.get("test", self.pending)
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
        if nxt is not None and self.spent + self._cost(nxt) > self.limit:
            self.queue = []
            nxt = None
            try:
                v, m, rival, breaking = self._check()
                if breaking is None:
                    self.verdict = CLASSES[v]
            except Exception:
                pass
        self.pending = nxt
        return {"test": nxt} if nxt else None

    def conclude(self) -> dict:
        return {"verdict": self.verdict, "reason": self.reason}
