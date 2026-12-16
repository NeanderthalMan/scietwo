"""Leave-one-family-out investigator.

Three parts:

1. Signed scorer. Every test result becomes a small hand-set log-likelihood-ratio vector over
   (ancient_built, recent_built, natural). Each rule below states which result favours the
   claim (ancient_built) and which refutes it. Calibrations are applied before scoring:
   transport thresholds are only scored after the local-block validation and are divided by
   its measured bias; pedestal heights are only scored after the wear-rate calibration; archive
   non-detections are weighted by each image's measured detection power; the crust date can
   only rule out a recent work younger than the crust; "attached" (joint-bounded) counts only
   once the sub-bottom substrate says whether the floor is continuous rock; stray artefacts
   (too few, or none) score 0 toward built.

2. Evidence families. Every scored item is tagged with one family:
   S surface look, D deposit context, C chronometric, M mechanical, L material.

3. Leave-one-family-out stopping. The verdict is committed only when the full-evidence
   leader keeps the lead with margin >= TAU after deleting any single family. Otherwise the
   investigator buys the test (outside the most pivotal family) with the best expected
   discriminating power for the contested pair per dollar; when no test is worth its cost,
   or the budget is gone, it returns undetermined.

See NOTES.md for what each test returns and costs. Standard library only.
"""
from __future__ import annotations

import math

CLASSES = ("ancient_built", "recent_built", "natural")
A, R, N = 0, 1, 2
FAMILIES = ("S", "D", "C", "M", "L")

# Tuned on the full benchmark (cost-weighted loss), see summary.
SPEND_CAP = 5000.0  # ablation: hard spending cap per site (USD)
TAU = 0.8         # required margin (nats) with every family deleted
VALUE_CAP = 0.25   # minimum expected discriminating power (nats) per US$10k to keep buying

# Test -> family used for the "buy from a different family" rule.
TEST_FAMILY = {
    "expert_look": "S", "survey": "S", "parade": "S", "refit": "S", "footage_geometry": "S",
    "artefact_search": "D", "records": "D",
    "bracket": "C", "pedestal": "C", "pedestal_cal": "C", "encrust_c14": "C", "archive": "C",
    "hydro": "M", "hydro_validate": "M", "bedding": "M", "subbottom": "M",
    "lab_sample": "L",
}
# Hand-set discriminating power (expected |LLR|, nats) per class pair, used only for choosing
# what to buy. Pairs: (A,R), (A,N), (R,N). Bundles count the calibration with the test.
POWER = {
    "records":         (1.0, 0.2, 1.0),
    "archive":         (0.8, 0.3, 0.6),
    "expert_look":     (0.2, 0.3, 0.4),
    "survey":          (0.2, 0.5, 0.5),
    "subbottom":       (0.4, 0.8, 0.6),
    "hydro":           (0.5, 1.0, 0.5),
    "pedestal":        (1.8, 0.4, 1.4),
    "bedding":         (0.5, 1.0, 0.7),
    "refit":           (0.2, 0.6, 0.5),
    "parade":          (0.7, 0.6, 0.8),
    "lab_sample":      (0.6, 1.0, 1.2),
    "artefact_search": (1.2, 0.9, 0.7),
    "bracket":         (2.2, 1.2, 1.2),
    "encrust_c14":     (0.2, 0.0, 0.1),
}
# Bundled purchases: scoring needs the calibration too.
BUNDLE = {
    "hydro": ["hydro", "hydro_validate"],
    "pedestal": ["pedestal", "pedestal_cal"],
}
NEEDS_SURVEY = {"subbottom", "pedestal", "bedding", "refit", "lab_sample", "artefact_search",
                "bracket"}
FIELD_X3 = {"archive", "survey", "subbottom", "artefact_search", "bracket"}
DESK = {"expert_look", "records"}


def _pair_index(a, b):
    a, b = sorted((a, b))
    return {(A, R): 0, (A, N): 1, (R, N): 2}[(a, b)]


def _v(a=0.0, r=0.0, n=0.0):
    return [a, r, n]


class Investigator:
    def __init__(self, info: dict):
        self.info = info
        self.costs = dict(info.get("costs", {}))
        self.budget = float(info.get("budget_usd", 60000.0))
        self.located = bool(info.get("located", True))
        self.depth = info.get("depth_m")
        self.spent = 0.0
        self.res: dict[str, dict] = {}
        self.mult: dict[str, float] = {}
        self.queue: list[str] = []
        self.pending: str | None = None
        self.items: list[tuple[str, list[float], str]] = []  # (family, llr, note)
        self.verdict = "undetermined"
        self.reason = "no decision"
        # Withheld location/footage: score 0 both ways, but start on an independent path.
        withheld = (not self.located) or (not info.get("footage", True))
        self.forced = ["records", "archive", "survey"] if withheld else ["records"]

    # ---------------------------------------------------------------- costs
    def _cost(self, t):
        base = float(self.costs.get(t, 1e9))
        if t in self.mult:
            return base * self.mult[t]
        if not self.located and t not in DESK:
            return base * 3.0  # conservative until observed
        return base

    def _prereq(self, t):
        if t in NEEDS_SURVEY and "survey" not in self.res:
            return ["survey"]
        if t == "hydro" and "survey" not in self.res and "footage_geometry" not in self.res:
            if self.info.get("footage_scaled") and self.located:
                return ["footage_geometry"]
            return ["survey"]
        if t == "parade" and not self.info.get("footage"):
            return None  # impossible
        return []

    def _plan(self, key):
        """Full list of tests to buy for this option (prereqs + bundle), or None."""
        if key == "parade" and not self.info.get("footage"):
            return None
        tests = BUNDLE.get(key, [key])
        pre = []
        for t in tests:
            p = self._prereq(t)
            if p is None:
                return None
            for q in p:
                if q not in pre and q not in self.res:
                    pre.append(q)
        plan = pre + [t for t in tests if t not in self.res]
        return plan

    # ---------------------------------------------------------------- scoring
    def _score_all(self):
        it = []
        r = self.res

        def add(fam, vec, note):
            it.append((fam, vec, note))

        # records (D): a matching record of a recent work refutes the claim (favours recent);
        # no match is weak support for not-recent.
        if "records" in r:
            m = r["records"].get("match")
            if m:
                ov = float(r["records"].get("overlap") or 0.0)
                w = 2.0 if ov >= 0.5 else 1.0
                add("D", _v(-w / 2, w, -w / 2), f"record {m}")
            else:
                add("D", _v(0.25, -0.5, 0.25), "no record")

        # archive (C): seen in early images with good power -> existed before modern works
        # (favours claim vs modern); absent in high-power early images but present later
        # -> modern work (refutes). Null results weighted by detection power.
        if "archive" in r:
            imgs = r["archive"].get("images") or []
            years = [y for y in range(1946, 2000, 4)]
            ll_old = 0.0
            ll_new = []
            for y0 in years:
                ll_new.append(0.0)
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
            mx = max(ll_new)
            ll_mod = mx + math.log(sum(math.exp(x - mx) for x in ll_new) / len(ll_new))
            d = max(-3.0, min(3.0, ll_mod - ll_old))
            if d > 0:
                add("C", _v(-d / 2, d, -d / 2), f"archive: appears late ({d:.2f})")
            else:
                # modern ruled out: only 2 of the 5 recent-built kinds
                add("C", _v(0.0, 0.4 * d, 0.0), f"archive: present early ({d:.2f})")
            # mobility (M): repeated large offsets with good georeferencing -> blocks move
            # under present storms: refutes in-place ancient; favours storm boulders.
            big = [im for im in imgs if im.get("seen") and im.get("offset_m") is not None
                   and im["offset_m"] > max(8.0, 2.5 * float(im.get("georef_error_m") or 0))]
            if len(big) >= 2:
                add("M", _v(-0.8, 0.0, 0.8), "archive: mobile")

        # expert look (S): weak, unblinded.
        if "expert_look" in r:
            if r["expert_look"].get("looks_built"):
                add("S", _v(0.1, 0.3, -0.4), "expert: built")
            else:
                add("S", _v(-0.1, -0.3, 0.4), "expert: natural")

        # survey (S): interlocked blocks favour built; joint-bounded ("attached") counts
        # for natural only if the sub-bottom shows continuous rock, against natural only if
        # it shows the blocks rest on sediment (bond = cement). Otherwise zero.
        sub = r.get("subbottom", {}).get("contact")
        if "survey" in r:
            bl = r["survey"].get("blocks") or []
            nb = max(1, len(bl))
            fi = sum(1 for b in bl if b.get("contact") == "interlocked") / nb
            fj = sum(1 for b in bl if b.get("contact") == "joint_bounded") / nb
            if fi >= 0.3:
                add("S", _v(0.4, 0.4, -0.8), f"interlocked {fi:.2f}")
            elif fi == 0:
                add("S", _v(-0.2, 0.0, 0.2), "no interlocking")
            if fj >= 0.2 and sub == "continuous_with_bedrock":
                add("S", _v(-0.5, -0.5, 1.0), f"attached {fj:.2f} on continuous rock")

        # subbottom (M substrate, D burial).
        if "subbottom" in r:
            if sub == "rests_on_sediment":
                add("M", _v(0.6, 0.6, -0.6), "rests on sediment")
            elif sub == "continuous_with_bedrock":
                add("M", _v(-0.6, -0.6, 0.6), "continuous with bedrock")
            if r["subbottom"].get("past_burial_evidence"):
                add("D", _v(0.4, -0.2, -0.2), "past burial")
            else:
                add("D", _v(-0.2, 0.1, 0.1), "no past burial")

        # hydro (M), only with validation: corrected threshold below the breaker-zone
        # forcing the claimed age requires refutes survival in place (favours boulders);
        # above it favours placement surviving.
        if "hydro" in r and "hydro_validate" in r:
            h = r["hydro"]
            bias = float(r["hydro_validate"].get("bias_estimate") or 1.0) or 1.0
            us = [float(u) / bias for u in (h.get("u_crit_est_m_s") or [])]
            if us:
                ub = float(h.get("u_breaker_est_m_s") or 0.0)
                u50 = float(h.get("u_storm50_est_m_s") or 0.0)
                fb = sum(1 for u in us if u < ub) / len(us)
                fs = sum(1 for u in us if u < u50) / len(us)
                buried = bool(r.get("subbottom", {}).get("past_burial_evidence"))
                if fs >= 0.5:
                    add("M", _v(-1.0, 0.3, 0.7), f"mobile in 50-yr storm {fs:.2f}")
                elif fb >= 0.6:
                    w = 0.4 if buried else 0.8
                    add("M", _v(-w, w / 2, w / 2), f"below breaker {fb:.2f}")
                elif fb <= 0.3:
                    add("M", _v(0.6, -0.2, -0.4), f"survives breaker {fb:.2f}")

        # pedestal (C), only with wear calibration: exposure age.
        if "pedestal" in r and "pedestal_cal" in r:
            ps = [float(p) for p in (r["pedestal"].get("pedestal_mm") or []) if p is not None]
            wr = float(r["pedestal_cal"].get("wear_rate_mm_per_yr") or 0.0)
            if ps and wr > 0:
                ps.sort()
                med = ps[len(ps) // 2]
                T = med / wr
                if T < 300:
                    add("C", _v(-1.5, 1.0, 0.5), f"exposure {T:.0f} yr")
                elif T < 1300:
                    add("C", _v(-1.2, 1.2, 0.0), f"exposure {T:.0f} yr")
                elif T < 3200:
                    add("C", _v(-0.6, 0.6, 0.0), f"exposure {T:.0f} yr")
                elif T < 4500:
                    add("C", _v(0.4, -0.8, 0.4), f"exposure {T:.0f} yr")
                else:
                    add("C", _v(1.0, -2.0, 1.0), f"exposure {T:.0f} yr")

        # bedding (M): both dip and strike matching bedrock -> cracked in place (refutes);
        # dip matching with random strike -> laid slabs (favours built); both random ->
        # transported/exhumed (refutes ancient placement mildly).
        if "bedding" in r:
            bl = r["bedding"].get("blocks") or []
            nb = max(1, len(bl))
            fb = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] < 15) / nb
            fl = sum(1 for b in bl if b["dip_diff_deg"] < 10 and b["strike_diff_deg"] >= 15) / nb
            if fb >= 0.5:
                add("M", _v(-1.2, -1.2, 1.2), f"bedding concordant {fb:.2f}")
            elif fl >= 0.4:
                add("M", _v(0.6, 0.3, -0.9), f"laid slabs {fl:.2f}")
            elif fl + fb <= 0.25:
                add("M", _v(-0.5, 0.1, 0.4), "bedding random")

        # refit (S): far along the wave approach -> wave transport (refutes); near & downslope
        # -> collapse of a placed structure (favours built); ~0 -> cracked in place (refutes).
        if "refit" in r:
            ds = [d for d in (r["refit"].get("displaced") or []) if d.get("matched")]
            if ds:
                wave = sum(1 for d in ds if d["distance_m"] > 5 and
                           (d["angle_to_wave_approach_deg"] < 30 or d["angle_to_wave_approach_deg"] > 150))
                inpl = sum(1 for d in ds if d["distance_m"] < 0.5)
                coll = sum(1 for d in ds if 0.5 <= d["distance_m"] <= 5 and d.get("downslope"))
                k = len(ds)
                if wave / k >= 0.5:
                    add("S", _v(-0.8, -0.2, 1.0), "refit: wave transport")
                elif inpl / k >= 0.5:
                    add("S", _v(-0.4, -0.4, 0.8), "refit: in place")
                elif coll / k >= 0.5:
                    add("S", _v(0.3, 0.3, -0.6), "refit: collapse")

        # parade (S): blind call rate relative to the raters' own foils; type votes.
        if "parade" in r:
            p = r["parade"]
            nat = float(p.get("natural_foil_called_built_rate") or 0.3)
            blt = float(p.get("built_foil_called_built_rate") or 0.8)
            cb = float(p.get("called_built_rate") or 0.0)
            z = (cb - nat) / max(0.05, blt - nat)
            if z >= 0.6:
                add("S", _v(0.2, 0.6, -0.8), f"parade built z={z:.2f}")
            elif z <= 0.2:
                add("S", _v(-0.2, -0.6, 0.8), f"parade natural z={z:.2f}")
            tv = p.get("type_votes") or {}
            anc = tv.get("ancient_unknown", 0)
            rec = tv.get("roman", 0) + tv.get("corral", 0) + tv.get("modern", 0)
            if anc >= 4:
                add("S", _v(0.5, -0.5, 0.0), "parade votes ancient")
            elif rec >= 5:
                add("S", _v(-0.5, 0.5, 0.0), "parade votes recent")

        # lab (L): authigenic concretion refutes strongly; exotic stone favours a recent work
        # (ballast, imported) over ancient (local stone) and natural; tool marks favour built.
        if "lab_sample" in r:
            lb = r["lab_sample"]
            mn = lb.get("mineralogy")
            if mn == "authigenic_concretion":
                add("L", _v(-2.0, -2.0, 2.0), "concretion")
            elif mn == "exotic_stone":
                add("L", _v(0.0, 1.0, -1.0), "exotic stone")
            if lb.get("tool_marks"):
                add("L", _v(0.6, 0.6, -1.2), "tool marks")

        # artefacts (D): only a cluster (>=3 diagnostic) counts; period sets the age;
        # a date counts only alongside the cluster. Stray finds score 0.
        if "artefact_search" in r:
            a = r["artefact_search"]
            n = int(a.get("diagnostic_artefacts") or 0)
            per = a.get("period")
            dt = a.get("dated_organic_years")
            if n >= 3 and per:
                w = 1.0 if n < 8 else 1.4
                if per == "prehistoric":
                    add("D", _v(w, -w / 2, -w / 2), f"{n} prehistoric artefacts")
                else:
                    add("D", _v(-w / 2, w, -w / 2), f"{n} {per} artefacts")
                if dt is not None:
                    dt = float(dt)
                    if dt > 4500 and per == "prehistoric":
                        add("D", _v(0.6, -0.6, 0.0), f"dated {dt:.0f}")
                    elif dt < 2500 and per != "prehistoric":
                        add("D", _v(-0.6, 0.6, 0.0), f"dated {dt:.0f}")

        # bracket (C): emplacement bracket older than ~4.5 ka favours the claim, younger than
        # 2.5 ka refutes it (recent); no foundation contact favours natural.
        if "bracket" in r:
            b = r["bracket"]
            res = b.get("result")
            if res == "bracket" and b.get("earliest_years") is not None:
                e = float(b["earliest_years"])
                l = float(b.get("latest_years") or e)
                mid = math.sqrt(max(e, 1) * max(l, 1))
                if mid > 4500:
                    add("C", _v(2.0, -1.5, -0.5), f"bracket {l:.0f}-{e:.0f}")
                elif mid < 2600:
                    add("C", _v(-1.5, 2.0, -0.5), f"bracket {l:.0f}-{e:.0f}")
                else:
                    add("C", _v(0.3, 0.3, -0.6), f"bracket {l:.0f}-{e:.0f}")
            elif res == "no_foundation_contact":
                add("C", _v(-0.6, -0.6, 1.2), "no foundation contact")

        # crust (C): can only rule out a recent work younger than the crust.
        if "encrust_c14" in r:
            c = float(r["encrust_c14"].get("crust_age_years") or 0)
            if c >= 2500:
                add("C", _v(0.5, -1.0, 0.5), f"crust {c:.0f}")

        self.items = it

    def _totals(self, drop=None):
        t = [0.0, 0.0, 0.0]
        for fam, vec, _ in self.items:
            if fam == drop:
                continue
            for k in range(3):
                t[k] += vec[k]
        return t

    @staticmethod
    def _leader(t):
        order = sorted(range(3), key=lambda k: -t[k])
        return order[0], order[1], t[order[0]] - t[order[1]]

    def _status(self):
        lead, second, margin = self._leader(self._totals())
        worst = None  # (margin_without, family, runner-up)
        for f in FAMILIES:
            t = self._totals(f)
            # margin of the full-evidence leader over the best rival without family f
            rival = max((k for k in range(3) if k != lead), key=lambda k: t[k])
            m = t[lead] - t[rival]
            if worst is None or m < worst[0]:
                worst = (m, f, rival)
        return lead, second, margin, worst

    # ---------------------------------------------------------------- choice
    def _choose(self):
        if self.queue:
            return self.queue.pop(0)
        while self.forced:
            t = self.forced.pop(0)
            if (t not in self.res and self.spent + self._cost(t) <= self.budget
                    and self.spent + self._cost(t) <= SPEND_CAP):  # ablation: hard cap
                return t
        self._score_all()
        lead, second, margin, worst = self._status()
        loo_margin, piv_fam, rival = worst
        if margin >= TAU and loo_margin >= TAU:
            self.verdict = CLASSES[lead]
            self.reason = (f"margin {margin:.2f}, min leave-one-family-out {loo_margin:.2f}; "
                           + "; ".join(n for _, _, n in self.items))
            return None
        pivotal = piv_fam if loo_margin < TAU and margin >= TAU else None
        pair = _pair_index(lead, rival if pivotal else second)
        best, best_val = None, 0.0
        for key in POWER:
            if key in self.res or key in ("hydro_validate", "pedestal_cal"):
                continue
            if pivotal and TEST_FAMILY[key] == pivotal:
                continue
            plan = self._plan(key)
            if not plan:
                continue
            cost = sum(self._cost(t) for t in plan)
            if self.spent + cost > self.budget:
                continue
            if self.spent + cost > SPEND_CAP:  # ablation: hard per-site spending cap
                continue
            val = POWER[key][pair] / (cost / 10000.0)
            if val > best_val:
                best, best_val = plan, val
        if best is None or best_val < VALUE_CAP:
            self.verdict = "undetermined"
            self.reason = (f"leader {CLASSES[lead]} margin {margin:.2f}, family {piv_fam} "
                           f"pivotal (LOO margin {loo_margin:.2f}); nothing worth buying")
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
        if nxt is not None and self.spent + self._cost(nxt) > self.budget:
            self.queue = []
            nxt = None
        self.pending = nxt
        return {"test": nxt} if nxt else None

    def conclude(self) -> dict:
        return {"verdict": self.verdict, "reason": self.reason}
