"""Event-chronology investigator with verdict-quotient lookahead planning.

Parts (1)-(4): event variables, sub-origin templates, calibrated translation of test results into
soft constraints (likelihood tables with a floor = slack), and propagation (a hypothesis survives
while its accumulated log-likelihood is within ln K of the best one).
Part (5), replaced per the idea: tests are valued only by how their outcomes split the four
verdict cells, calibration/prerequisite pairs are valued jointly, two-step lookahead, and the
investigation stops as soon as one verdict cell survives or no plan pays for itself.

Every likelihood table below states, per sub-origin, which outcome favours it and which refutes
it; the symmetry audit (part d) drops any test whose grid cannot remove a built sub-origin on one
outcome and a natural sub-origin on another.

Interface: see the baseline docstring (Investigator(info), next_test(data), conclude()).
"""
from __future__ import annotations

import math

# ---------------------------------------------------------------- (1)-(2) events and templates
# Event variables: E = years since the blocks took their present position, W = years in the
# marine wear window (min(E, D)), D = years since the site drowned (from depth).
CELL = {
    "anc_exposed": "ancient_built", "anc_buried": "ancient_built",
    "roman": "recent_built", "corral": "recent_built", "modern": "recent_built",
    "bedrock": "natural", "concretion": "natural", "storm": "natural",
    "t1755": "natural", "old_boulders": "natural",
}
BUILT = {"anc_exposed", "anc_buried", "roman", "corral", "modern"}
NATURAL = {"bedrock", "concretion", "storm", "t1755", "old_boulders"}
DROWNED = {0.0: 6500.0, 8.0: 8000.0, 20.0: 9000.0}


def emplacement(t, D):
    """Interval of E (years ago) for a template."""
    return {
        "anc_exposed": (D, 2.0 * D), "anc_buried": (D, 2.0 * D),
        "roman": (1700.0, 2200.0), "corral": (60.0, 450.0), "modern": (30.0, 80.0),
        "bedrock": (D, 3.0 * D), "concretion": (0.1 * D, D),
        "storm": (15.0, 120.0), "t1755": (265.0, 275.0), "old_boulders": (2000.0, 3000.0),
    }[t]


def wear_years(t, D):
    """Interval of W: years the measured blocks have been in the wear window."""
    if t == "anc_exposed":
        return (0.8 * D, D)
    if t == "anc_buried":          # burial shields part of the wear window
        return (0.3 * D, D)
    if t in ("bedrock", "concretion"):   # loose pieces crack off / are exhumed during the window
        return (0.1 * D, D)
    lo, hi = emplacement(t, D)
    return (min(lo, D), min(hi, D))


FLOOR = 0.02          # slack: no result is ever strictly impossible
K_SURVIVE = 20.0      # a hypothesis survives while within ln K of the best one
V_VERDICT = 100000.0  # score gap correct-vs-undetermined (1.0) at 1/100,000 per US$
FIELD_X3 = {"archive", "survey", "subbottom", "artefact_search", "bracket"}


def _ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm(d):
    s = sum(d.values())
    return {k: max(FLOOR, v / s) for k, v in d.items()}


def _logbin_probs(lo, hi, sigma, edges):
    """P(log10 estimate falls in each bin) when log10 truth ~ U(log lo, log hi), noise sigma (ln)."""
    a, b = math.log10(max(lo, 1.0)), math.log10(max(hi, 1.0))
    s10 = sigma / math.log(10)
    pts = [a + (b - a) * (i + 0.5) / 7 for i in range(7)] if b > a else [a]
    out = [0.0] * (len(edges) + 1)
    for x in pts:
        prev = 0.0
        for i, e in enumerate(edges):
            c = _ncdf((e - x) / s10)
            out[i] += (c - prev) / len(pts)
            prev = c
        out[-1] += (1.0 - prev) / len(pts)
    return out


AGE_EDGES = [1.5, 2.2, 2.8, 3.5, 3.85]   # log10 years: 30, 160, 630, 3200, 7000


def _agebin(y):
    ly = math.log10(max(y, 1.0))
    for i, e in enumerate(AGE_EDGES):
        if ly < e:
            return i
    return len(AGE_EDGES)


# ---------------------------------------------------------------- (3) result -> constraint tables
class Model:
    """Likelihood tables P(outcome | template, depth) for each test, given what is known."""

    def __init__(self, info):
        self.info = info
        self.nominal = info.get("nominal", {})
        self.images = info.get("image_years", [])
        self.archive_p = None      # per-image detection power, once the archive is bought
        self.cal_rate = None
        self.bias = None

    def wear_range(self, depth):
        r = self.nominal.get("wear_rate_mm_per_yr", {})
        for k, v in r.items():
            if abs(float(k) - depth) < 1e-6:
                return float(v[0]), float(v[1])
        return 0.02, 0.08

    # --- each returns {outcome: prob} for hypothesis (t, depth); ctx flags say what is known
    def table(self, test, t, depth, ctx):
        D = DROWNED.get(depth, 8000.0)
        recent = t in ("roman", "corral", "modern")
        if test == "records":
            # favours a recent work when the matching record exists; absence refutes nothing
            own = {"corral": "corral_concession", "roman": "roman_inventory",
                   "modern": "works_record"}.get(t)
            d = {"none": 0.96, "corral_concession": 0.013, "roman_inventory": 0.013,
                 "works_record": 0.013}
            if own:
                d = {k: (0.5 if k == own else (0.48 if k == "none" else 0.007)) for k in d}
            return _norm(d)
        if test == "archive":
            # seen before 1960 refutes the youngest origins; never seen though images had the
            # power to see it refutes old origins (ancient, bedrock, Roman alike)
            p = self.archive_p or self._nominal_power(depth)
            lo, hi = emplacement(t, D)
            Es = [lo * (hi / lo) ** ((i + 0.5) / 6) for i in range(6)] if hi > lo else [lo]
            out = {"old": 0.0, "mid": 0.0, "unseen": 0.0}
            for E in Es:
                miss_early = miss_mid = 1.0
                for y, py in zip(self.images, p):
                    exists = E >= (2025 - y)
                    q = 0.92 * py if exists else 0.01
                    if y <= 1960:
                        miss_early *= 1 - q
                    elif y <= 1984:
                        miss_mid *= 1 - q
                out["old"] += (1 - miss_early) / len(Es)
                out["mid"] += miss_early * (1 - miss_mid) / len(Es)
                out["unseen"] += miss_early * miss_mid / len(Es)
            return _norm(out)
        if test == "survey":
            # share of blocks read as bonded to the floor: high favours bedrock, low favours
            # Roman/modern works and loose boulders; ancient and concretions in between
            rng = {"bedrock": (0.3, 0.8), "concretion": (0.1, 0.6), "anc_exposed": (0.05, 0.4),
                   "anc_buried": (0.05, 0.4), "roman": (0.0, 0.15), "corral": (0.0, 0.15),
                   "modern": (0.0, 0.15), "storm": (0.0, 0.15), "t1755": (0.0, 0.15),
                   "old_boulders": (0.0, 0.2)}[t]
            edges = [0.1, 0.3, 0.6]
            out = {i: 0.0 for i in range(4)}
            for k in range(8):
                f = rng[0] + (rng[1] - rng[0]) * (k + 0.5) / 8
                prev = 0.0
                for i, e in enumerate(edges):
                    c = _ncdf((e - f) / 0.07)
                    out[i] += (c - prev) / 8
                    prev = c
                out[3] += (1 - prev) / 8
            return _norm(out)
        if test == "subbottom":
            # resting on sediment refutes bedrock/concretion; past burial favours buried ancient
            on_sed = {"bedrock": 0.08, "concretion": 0.15}.get(t, 0.5)
            burial = 0.8 if t == "anc_buried" else 0.1
            return _norm({(c, b): (on_sed if c else 1 - on_sed) * (burial if b else 1 - burial)
                          for c in (True, False) for b in (True, False)})
        if test == "lab_sample":
            # authigenic refutes every built origin; tool marks / exotic stone refute natural
            d = {"concretion": {"auth": 0.9, "exotic": 0.02, "tool": 0.02, "local": 0.08},
                 "bedrock": {"auth": 0.02, "exotic": 0.03, "tool": 0.02, "local": 0.93},
                 "anc_exposed": {"auth": 0.02, "exotic": 0.12, "tool": 0.3, "local": 0.56},
                 "anc_buried": {"auth": 0.02, "exotic": 0.12, "tool": 0.3, "local": 0.56},
                 "roman": {"auth": 0.02, "exotic": 0.35, "tool": 0.3, "local": 0.33},
                 "modern": {"auth": 0.02, "exotic": 0.35, "tool": 0.3, "local": 0.33},
                 "corral": {"auth": 0.02, "exotic": 0.1, "tool": 0.2, "local": 0.68}}
            return _norm(d.get(t, {"auth": 0.02, "exotic": 0.05, "tool": 0.02, "local": 0.91}))
        if test == "pedestal":
            # wear years far below D refute ancient; wear years near D refute recent origins
            lo_r, hi_r = self.wear_range(depth)
            if ctx.get("cal"):
                sig_rate = 0.15
            else:
                sig_rate = math.log(hi_r / lo_r) / math.sqrt(12)
            sigma = math.sqrt(0.35 ** 2 + sig_rate ** 2 + 0.1 ** 2)
            wl, wh = wear_years(t, D)
            pr = _logbin_probs(wl, wh, sigma, AGE_EDGES)
            return _norm({i: v for i, v in enumerate(pr)})
        if test == "bracket":
            # bracket at the claimed age favours ancient; at a recent age refutes it;
            # no foundation contact favours bedrock/concretion and refutes placed blocks
            if t in ("bedrock", "concretion"):
                d = {"nfc": 0.85, "nodat": 0.09}
                for i in range(len(AGE_EDGES) + 1):
                    d[i] = 0.01
                return _norm(d)
            lo, hi = emplacement(t, D)
            pr = _logbin_probs(lo, hi, 0.2, AGE_EDGES)
            d = {"nfc": 0.03, "nodat": 0.3}
            for i, v in enumerate(pr):
                d[i] = 0.67 * v
            return _norm(d)
        if test == "bedding":
            # both angles small favours bedrock in place; dip small/strike random favours laid
            # slabs; both random favours boulders/concretions
            if t == "bedrock":
                d = {"bed": 0.8, "laid": 0.12, "random": 0.08}
            elif t in BUILT:
                d = {"bed": 0.12, "laid": 0.6, "random": 0.28}
            else:
                d = {"bed": 0.05, "laid": 0.15, "random": 0.8}
            return _norm(d)
        if test == "refit":
            # in place favours bedrock; collapse (near, downslope) favours built;
            # wave transport (far, along approach) favours boulders
            if t == "bedrock":
                d = {"in_place": 0.65, "collapse": 0.12, "wave": 0.05, "none": 0.18}
            elif t == "concretion":
                d = {"in_place": 0.2, "collapse": 0.15, "wave": 0.15, "none": 0.5}
            elif t in ("storm", "t1755", "old_boulders"):
                d = {"in_place": 0.05, "collapse": 0.12, "wave": 0.58, "none": 0.25}
            else:
                d = {"in_place": 0.1, "collapse": 0.55, "wave": 0.1, "none": 0.25}
            return _norm(d)
        if test == "hydro":
            # blocks a 50-yr storm can move favour storm boulders and refute exposed ancient
            # structures (which had to survive breaker passage); blocks above breaker forcing
            # favour exposed ancient and refute storm boulders
            d = {"storm": {"storm": 0.8, "below": 0.15, "above": 0.05},
                 "t1755": {"storm": 0.15, "below": 0.6, "above": 0.25},
                 "old_boulders": {"storm": 0.1, "below": 0.5, "above": 0.4},
                 "anc_exposed": {"storm": 0.04, "below": 0.16, "above": 0.8},
                 "anc_buried": {"storm": 0.1, "below": 0.45, "above": 0.45},
                 "bedrock": {"storm": 0.05, "below": 0.35, "above": 0.6},
                 "concretion": {"storm": 0.15, "below": 0.45, "above": 0.4},
                 }.get(t, {"storm": 0.1, "below": 0.45, "above": 0.45})
            if not ctx.get("val"):   # unvalidated equations: bias up to x2.5 either way
                d = {k: 0.5 * v + 0.5 / 3 for k, v in d.items()}
            return _norm(d)
        if test == "parade":
            # blind raters calling it built (relative to their foils) favours built origins,
            # calling it natural favours natural; the top type vote favours that type
            if t in NATURAL:
                s = {"nat": 0.6, "amb": 0.3, "blt": 0.1}
                ty = {"ancient_unknown": 0.25, "roman": 0.25, "corral": 0.25, "modern": 0.25}
            else:
                s = ({"nat": 0.3, "amb": 0.45, "blt": 0.25} if t.startswith("anc")
                     else {"nat": 0.1, "amb": 0.3, "blt": 0.6})
                own = {"anc_exposed": "ancient_unknown", "anc_buried": "ancient_unknown"}.get(t, t)
                ty = {k: (0.5 if k == own else 0.5 / 3) for k in
                      ("ancient_unknown", "roman", "corral", "modern")}
            return _norm({(a, b): s[a] * ty[b] for a in s for b in ty})
        if test == "artefact_search":
            # prehistoric finds favour ancient, historic finds favour recent works; stray finds
            # over natural rock keep either from being decisive alone
            if t.startswith("anc"):
                d = {"prehist": 0.45, "hist": 0.05, "none": 0.5}
            elif recent:
                d = {"prehist": 0.05, "hist": 0.5, "none": 0.45}
            else:
                d = {"prehist": 0.12, "hist": 0.13, "none": 0.75}
            return _norm(d)
        if test == "expert_look":
            d = {True: {"anc_exposed": 0.5, "anc_buried": 0.5}.get(t, 0.8 if recent else 0.3)}
            d[False] = 1 - d[True]
            return _norm(d)
        if test == "encrust_c14":
            # dates marine growth, not placement: same young-crust outcome under every origin
            return {"young": 1.0}
        return {None: 1.0}   # footage_geometry, pedestal_cal, hydro_validate: enablers only

    def _nominal_power(self, depth):
        base = {0.0: 0.85, 8.0: 0.45, 20.0: 0.05}.get(depth, 0.4)
        return [base] * len(self.images)

    # --- digest a real result into the same outcome keys
    def digest(self, data, known):
        t = data["test"]
        if t == "records":
            return data.get("match") or "none"
        if t == "archive":
            ims = data["images"]
            self.archive_p = [float(im["control_detect_rate"]) for im in ims]
            if any(im["seen"] and im["year"] <= 1960 for im in ims):
                return "old"
            if any(im["seen"] and im["year"] <= 1984 for im in ims):
                return "mid"
            return "unseen"
        if t == "survey":
            bl = data["blocks"]
            f = sum(b["contact"] == "joint_bounded" for b in bl) / max(1, len(bl))
            return 0 if f < 0.1 else 1 if f < 0.3 else 2 if f < 0.6 else 3
        if t == "subbottom":
            return (data["contact"] == "rests_on_sediment", bool(data["past_burial_evidence"]))
        if t == "lab_sample":
            m = data["mineralogy"]
            if m == "authigenic_concretion":
                return "auth"
            if m == "exotic_stone":
                return "exotic"
            return "tool" if data.get("tool_marks") else "local"
        if t == "pedestal_cal":
            self.cal_rate = float(data["wear_rate_mm_per_yr"])
            return None
        if t == "hydro_validate":
            self.bias = float(data["bias_estimate"])
            return None
        if t == "pedestal":
            return ("ped", sorted(v for v in data["pedestal_mm"] if v is not None))
        if t == "bracket":
            if data.get("result") == "no_foundation_contact":
                return "nfc"
            if data.get("result") != "bracket" or data.get("earliest_years") is None:
                return "nodat"
            return _agebin(math.sqrt(max(1.0, data["earliest_years"]) *
                                     max(1.0, data["latest_years"])))
        if t == "bedding":
            bl = data["blocks"]
            n = max(1, len(bl))
            both = sum(b["dip_diff_deg"] < 15 and b["strike_diff_deg"] < 15 for b in bl) / n
            dip = sum(b["dip_diff_deg"] < 15 for b in bl) / n
            if both >= 0.6:
                return "bed"
            return "laid" if dip >= 0.6 else "random"
        if t == "refit":
            m = [d for d in data["displaced"] if d.get("matched")]
            if not m:
                return "none"
            dist = sorted(d["distance_m"] for d in m)[len(m) // 2]
            if dist < 0.3:
                return "in_place"
            wave = sum(d["distance_m"] > 5 or (d["angle_to_wave_approach_deg"] < 30
                                               and not d["downslope"]) for d in m)
            return "wave" if wave * 2 > len(m) else "collapse"
        if t == "hydro":
            return ("hydro", data, known.get("free_mask"))
        if t == "parade":
            nat, blt = data["natural_foil_called_built_rate"], data["built_foil_called_built_rate"]
            s = (data["called_built_rate"] - nat) / max(0.05, blt - nat)
            a = "nat" if s < 0.25 else "amb" if s < 0.75 else "blt"
            tv = data.get("type_votes") or {}
            b = max(sorted(tv), key=lambda k: tv[k]) if tv else "ancient_unknown"
            return (a, b)
        if t == "artefact_search":
            if not data.get("diagnostic_artefacts"):
                return "none"
            return "prehist" if data.get("period") in ("prehistoric", "neolithic", "mesolithic",
                                                        "bronze_age", None) else "hist"
        if t == "expert_look":
            return bool(data["looks_built"])
        if t == "encrust_c14":
            return "young"
        return None

    def resolve(self, test, raw, depth):
        """Turn a depth-dependent raw digest into the outcome key for one depth hypothesis."""
        if isinstance(raw, tuple) and raw and raw[0] == "ped":
            vals = raw[1]
            if not vals:
                return None
            med = max(3.0, vals[len(vals) // 2])
            if self.cal_rate:
                rate = self.cal_rate
            else:
                lo, hi = self.wear_range(depth)
                rate = math.sqrt(lo * hi)
            return _agebin(med / rate)
        if isinstance(raw, tuple) and raw and raw[0] == "hydro":
            data, mask = raw[1], raw[2]
            b = self.bias if self.bias else math.exp(-0.2)
            u = [x / b for x in data["u_crit_est_m_s"]]
            if mask and len(mask) == len(u):
                u = [x for x, m in zip(u, mask) if m] or u
            n = len(u)
            if sum(x < data["u_storm50_est_m_s"] for x in u) >= 0.3 * n:
                return "storm"
            if sum(x < data["u_breaker_est_m_s"] for x in u) >= 0.3 * n:
                return "below"
            return "above"
        return raw


# ---------------------------------------------------------------- (4) propagation with slack
class Investigator:
    def __init__(self, info: dict):
        self.info = info
        self.model = Model(info)
        self.located = bool(info.get("located"))
        depths = [info["depth_m"]] if self.located and info.get("depth_m") is not None \
            else list(info.get("candidate_depths_m") or [0.0, 8.0, 20.0])
        self.hyps = []
        for t in CELL:
            for d in depths:
                d = float(d)
                if t == "corral" and d != 0.0:
                    continue
                if t == "concretion" and d not in (0.0, 8.0):
                    continue
                self.hyps.append((t, d))
        if not self.hyps:
            self.hyps = [(t, 8.0) for t in CELL]
        self.ll = [0.0] * len(self.hyps)
        self.bought: list[str] = []
        self.known: dict = {}
        self.spent = 0.0
        self.budget = float(info.get("budget_usd", 60000.0))
        self.costs = info.get("costs", {})
        self.reason = ""
        self.final = None
        self.queue = ["records", "archive"]   # as in the seed; refusal is recorded as neutral
        self._hist: list[dict] = []
        self.viol = [0] * len(self.hyps)
        self.audit_ok = self._symmetry_audit()

    # cost of one test here (field tests x3 when the location is withheld)
    def cost(self, test):
        c = float(self.costs.get(test, 1e9))
        return c * 3 if (not self.located and test in FIELD_X3) else c

    def ctx(self, extra=()):
        b = set(self.bought) | set(extra)
        return {"cal": "pedestal_cal" in b, "val": "hydro_validate" in b}

    # --- verdict quotient
    def survivors(self, ll):
        m = max(ll)
        return [i for i, v in enumerate(ll) if v >= m - math.log(K_SURVIVE)]

    def cells(self, ll):
        return {CELL[self.hyps[i][0]] for i in self.survivors(ll)}

    def weights(self, ll):
        """Equal weight per surviving verdict cell, then per sub-origin, then per depth."""
        surv = self.survivors(ll)
        bycell: dict = {}
        for i in surv:
            t = self.hyps[i][0]
            bycell.setdefault(CELL[t], {}).setdefault(t, []).append(i)
        w = [0.0] * len(self.hyps)
        for c, tmap in bycell.items():
            for t, idx in tmap.items():
                for i in idx:
                    w[i] = 1.0 / len(bycell) / len(tmap) / len(idx)
        return w

    # --- outcome grids
    def grid(self, test, extra=()):
        """List of (outcome, [P(outcome | hyp) for hyp])."""
        ctx = self.ctx(extra)
        tabs = [self.model.table(test, t, d, ctx) for t, d in self.hyps]
        keys = []
        for tb in tabs:
            for k in tb:
                if k not in keys:
                    keys.append(k)
        return [(k, [tb.get(k, FLOOR) for tb in tabs]) for k in keys]

    def action_grid(self, action):
        g = [((), [1.0] * len(self.hyps))]
        done = []
        for test in action:
            sub = self.grid(test, extra=done)
            g = [(o + (k,), [a * b for a, b in zip(p, q)]) for o, p in g for k, q in sub]
            done.append(test)
        return g

    def _symmetry_audit(self):
        """(d): a test is admissible only if some outcome counts against a built sub-origin
        (likelihood <= 1/3 of the best-fitting origin's) and some outcome counts against a
        natural one. A test that can only push one way (the crust date) is never bought."""
        ok = {}
        for test in self.costs:
            pair = {"pedestal": ("pedestal_cal", "pedestal"),
                    "hydro": ("hydro_validate", "hydro")}.get(test, (test,))
            rb = rn = False
            for _, p in self.action_grid(pair):
                m = max(p)
                gone = {self.hyps[i][0] for i, v in enumerate(p) if v * 3.0 <= m}
                rb |= bool(gone & BUILT)
                rn |= bool(gone & NATURAL)
            ok[test] = rb and rn
        for enabler, user in (("pedestal_cal", "pedestal"), ("hydro_validate", "hydro"),
                              ("footage_geometry", "hydro"), ("survey", "survey")):
            ok[enabler] = ok.get(user, False) or enabler == "survey"
        return ok

    # --- availability
    def available(self, test, done):
        if test in done or test not in self.costs:
            return False
        if not self.audit_ok.get(test, False):
            return False
        if test in ("parade", "footage_geometry") and not self.info.get("footage"):
            return False
        if test == "footage_geometry" and not self.info.get("footage_scaled"):
            return False
        if test in ("subbottom", "pedestal", "bedding", "refit", "lab_sample",
                    "artefact_search", "bracket") and "survey" not in done:
            return False
        if test == "hydro" and "survey" not in done and "footage_geometry" not in done:
            return False
        if test in ("pedestal_cal", "hydro_validate", "footage_geometry"):
            # enablers have no outcome of their own: only bought as the first half of a pair
            return False
        return True

    def actions(self, done):
        acts = [(t,) for t in self.costs if self.available(t, done)]
        pairs = [("pedestal_cal", "pedestal"), ("hydro_validate", "hydro"),
                 ("footage_geometry", "hydro"), ("subbottom", "bracket"),
                 ("survey", "artefact_search"), ("survey", "lab_sample"),
                 ("survey", "subbottom"), ("survey", "pedestal"), ("survey", "bedding"),
                 ("survey", "refit"), ("survey", "hydro"), ("survey", "bracket")]
        for a, b in pairs:
            if a in done or b in done or a not in self.costs or b not in self.costs:
                continue
            if not self.audit_ok.get(b, False):
                continue
            if a == "footage_geometry" and not self.info.get("footage_scaled"):
                continue
            if a == "subbottom" and "survey" not in done:
                continue
            if a in ("pedestal_cal", "hydro_validate") and b == "pedestal" and "survey" not in done:
                continue
            if a == "pedestal_cal" and "survey" not in done:
                continue
            if a == "hydro_validate" and "survey" not in done and "footage_geometry" not in done:
                continue
            if a == "survey" and not self.audit_ok.get("survey", True):
                continue
            acts.append((a, b))
        return acts

    def act_cost(self, action):
        return sum(self.cost(t) for t in action)

    # --- (b) worth: P(collapse to one cell) * V - cost, with two-step lookahead
    def p_collapse(self, ll, action, done):
        w = self.weights(ll)
        tot = 0.0
        for o, p in self.action_grid_cached(action, done):
            po = sum(a * b for a, b in zip(w, p))
            if po <= 0:
                continue
            nl = [x + math.log(y) for x, y in zip(ll, p)]
            if len(self.cells(nl)) == 1:
                tot += po
        return tot

    def action_grid_cached(self, action, done):
        key = (action, tuple(sorted(set(done) & {"pedestal_cal", "hydro_validate"})))
        if key not in self._gcache:
            saved = self.bought
            self.bought = list(done)
            self._gcache[key] = self.action_grid(action)
            self.bought = saved
        return self._gcache[key]

    def worth2(self, ll, action, done, room):
        c = self.act_cost(action)
        if c > room:
            return -1e18
        w = self.weights(ll)
        done2 = list(done) + list(action)
        nxt = [a for a in self.actions(done2) if self.act_cost(a) <= room - c]
        val = 0.0
        for o, p in self.action_grid_cached(action, done):
            po = sum(a * b for a, b in zip(w, p))
            if po < 1e-4:
                continue
            nl = [x + math.log(y) for x, y in zip(ll, p)]
            if len(self.cells(nl)) == 1:
                val += po * V_VERDICT
                continue
            best = 0.0
            for b in nxt:
                v1 = self.p_collapse(nl, b, done2) * V_VERDICT - self.act_cost(b)
                best = max(best, v1)
            val += po * best
        return val - c

    def plan(self):
        self._gcache = {}
        room = self.budget - self.spent
        best, best_v = None, 0.0
        for a in self.actions(self.bought):
            v = self.worth2(self.ll, a, self.bought, room)
            if v > best_v:
                best, best_v = a, v
        return best, best_v

    # --- harness interface
    def update(self, data):
        """Re-propagate every constraint from the full history (calibrations rescale readings)."""
        self._hist.append(data)
        test = data["test"]
        self.bought.append(test)
        self.spent = float(data.get("cost_usd_so_far", self.spent + self.cost(test)))
        if test == "survey":
            self.known["free_mask"] = [b["contact"] != "joint_bounded" for b in data["blocks"]]
        raws = [(d["test"], self.model.digest(d, self.known)) for d in self._hist]
        ctx = self.ctx()
        self.ll = [0.0] * len(self.hyps)
        self.viol = [0] * len(self.hyps)
        for tst, raw in raws:
            if raw is None:
                continue
            for i, (t, d) in enumerate(self.hyps):
                key = self.model.resolve(tst, raw, d)
                if key is None:
                    continue
                p = self.model.table(tst, t, d, ctx).get(key, FLOOR)
                self.ll[i] += math.log(p)
                if p <= FLOOR * 1.01:
                    self.viol[i] += 1

    def next_test(self, data):
        if data is not None:
            self.update(data)
        cells = self.cells(self.ll)
        if self.queue:
            t = self.queue.pop(0)
            if self.spent + self.cost(t) <= self.budget:
                return {"test": t}
        if all(v >= 2 for v in self.viol):
            self.final = "undetermined"
            self.reason = "constraints conflict: every origin breaks two or more results"
            return None
        if len(cells) == 1:
            self.final = next(iter(cells))
            self.reason = "one verdict cell survives"
            return None
        action, v = self.plan()
        if action is None:
            self.final = "undetermined"
            self.reason = f"no plan pays for itself; cells {sorted(cells)}"
            return None
        return {"test": action[0]}

    def conclude(self) -> dict:
        if self.final is None:
            cells = self.cells(self.ll)
            self.final = next(iter(cells)) if len(cells) == 1 else "undetermined"
        surv = sorted({self.hyps[i][0] for i in self.survivors(self.ll)})
        return {"verdict": self.final,
                "reason": f"{self.reason}; surviving sub-origins {surv}; tests {self.bought}"}
