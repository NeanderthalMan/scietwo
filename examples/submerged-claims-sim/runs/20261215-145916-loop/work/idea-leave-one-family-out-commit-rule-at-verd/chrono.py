"""Event-chronology constraint parts (1)-(4), reused from the event-chronology solver.

Only the translation of results into sub-origin constraints and the propagation with one
conflict recheck are kept; its planning and interface are not used (solver.py plans).
"""
from __future__ import annotations

import math
import statistics

ANC, ROM, COR, MOD, BED, CON, BST, BTS, BOL = "A", "R", "K", "M", "BR", "CO", "BS", "BT", "BO"
SUB = [ANC, ROM, COR, MOD, BED, CON, BST, BTS, BOL]
VERDICT = {ANC: "ancient_built", ROM: "recent_built", COR: "recent_built", MOD: "recent_built",
           BED: "natural", CON: "natural", BST: "natural", BTS: "natural", BOL: "natural"}
BUILT = {ANC, ROM, COR, MOD}
NATURAL = {BED, CON, BST, BTS, BOL}
IN_PLACE = {BED, CON}          # P undefined: never moved
BOULDERS = {BST, BTS, BOL}     # P = a transport event
THRESH = 2.0
TRIPLE = {"archive", "survey", "subbottom", "artefact_search", "bracket"}
NEEDS_SURVEY = {"subbottom", "pedestal", "bedding", "refit", "lab_sample", "artefact_search",
                "bracket"}


class Chrono:
    def __init__(self, info: dict):
        self.info = info
        self.now = info.get("now", 2025)
        self.located = info["located"]
        depths = [info["depth_m"]] if info.get("depth_m") is not None else info["candidate_depths_m"]
        nom = info["nominal"]
        dro = [nom["drowned_years_ago"][self._dk(d)] for d in depths]
        self.D_lo, self.D_hi = min(dro), max(dro)
        wr = [nom["wear_rate_mm_per_yr"][self._dk(d)] for d in depths]
        self.wear_nom = (min(w[0] for w in wr), max(w[1] for w in wr))
        self.bias_nom = tuple(nom["equation_bias_factor"])
        self.budget = info["budget_usd"]
        self.spent = 0.0
        self.data: dict[str, dict] = {}
        self.bought: set[str] = set()
        self.dropped = None

    @staticmethod
    def _dk(d):
        return str(int(round(float(d))))

    # ---------------------------------------------------------------- windows (years BP)
    def p_window(self, c):
        """When the blocks reached their present spot, per sub-origin (None: never moved)."""
        return {ANC: (self.D_lo, 40000.0),   # placed before drowning: P >= D
                ROM: (1700.0, 2200.0), COR: (60.0, 450.0), MOD: (30.0, 80.0),
                BST: (15.0, 120.0), BTS: (260.0, 280.0), BOL: (2000.0, 3000.0),
                BED: None, CON: None}[c]

    def exist_lo(self, c):
        """Earliest age at which the feature must already have existed at the site."""
        return {ANC: self.D_lo, ROM: 1700.0, COR: 60.0, MOD: 30.0, BST: 15.0, BTS: 260.0,
                BOL: 2000.0, BED: self.D_lo, CON: 0.0}[c]

    def e_window(self, c, burial_ruled_out):
        """Exposure (wear-window) years. Upper bound always; lower bound only if burial ruled out."""
        hi = {ANC: self.D_hi, ROM: 2200.0, COR: 450.0, MOD: 80.0, BST: 120.0, BTS: 280.0,
              BOL: 3000.0, BED: self.D_hi, CON: self.D_hi}[c]
        lo = 0.0
        if burial_ruled_out:
            lo = {ANC: self.D_lo, ROM: 1700.0, COR: 60.0, MOD: 30.0}.get(c, 0.0)
        return lo, hi

    # ---------------------------------------------------------------- cost / prerequisites
    def cost(self, t):
        c = float(self.info["costs"][t])
        return c * 3 if (not self.located and t in TRIPLE) else c

    def seq_for(self, tests):
        """Prerequisite-complete purchase sequence for a bundle of tests (unbought ones only)."""
        seq = []
        for t in tests:
            if t in NEEDS_SURVEY and "survey" not in self.bought and "survey" not in seq:
                seq.append("survey")
            if t == "hydro" and "survey" not in self.bought and "survey" not in seq \
                    and "footage_geometry" not in self.bought:
                seq.append("footage_geometry" if self.info.get("footage_scaled") else "survey")
            if t == "parade" and "footage_geometry" not in self.bought and False:
                pass
            if t not in self.bought:
                seq.append(t)
        return seq

    # ---------------------------------------------------------------- translation
    def burial_ruled_out(self):
        sb = self.data.get("subbottom")
        return sb is not None and sb.get("past_burial_evidence") is False

    def constraints(self):
        """One constraint per test result: (name, {sub-origin: weight})."""
        out = []
        for t, d in self.data.items():
            f = getattr(self, "_c_" + t, None)
            if f is None:
                continue
            w = f(d)
            if w:
                out.append((t, w))
        return out

    def _c_records(self, d):
        # A dated construction record bounds P inside its period: it refutes the claim (and
        # natural origins). No match adds nothing (absence of a record favours no side).
        m = d.get("match")
        if not m:
            return {}
        keep = {"corral_concession": COR, "roman_inventory": ROM, "works_record": MOD}.get(m)
        if keep is None:
            return {}
        w = 1.5 if (d.get("overlap") or 0) >= 0.5 else 1.0     # 4% false matches -> not decisive
        return {c: w for c in SUB if c != keep}

    def _c_archive(self, d):
        # Non-detection in an image of measured power >= 0.8 at year Y => feature absent then
        # => P younger than now-Y: refutes the claim and every old/in-place origin. Each image is
        # one reading (sand hides 8%), so each counts weight 1 and two are needed.
        # Seen in year Y => existed then: refutes origins younger than now-Y (favours the claim).
        # Large offsets between images (>3x georef error) => blocks still mobile: refutes
        # every origin except mobile storm boulders and modern debris.
        imgs = d.get("images") or []
        w = {}
        for im in imgs:
            age = self.now - im["year"]
            if not im.get("seen") and (im.get("control_detect_rate") or 0) >= 0.8:
                for c in SUB:
                    if self.exist_lo(c) > age + 5:
                        w[c] = min(2.0, w.get(c, 0) + 1.0)
        seen = [im for im in imgs if im.get("seen")]
        if seen:
            oldest = self.now - min(im["year"] for im in seen)
            for c in SUB:
                pw = self.p_window(c)
                if pw is not None and pw[1] + 5 < oldest and c != BST:
                    w[c] = max(w.get(c, 0), 1.0)
        moved = [im for im in seen if im.get("offset_m") is not None
                 and im["offset_m"] > 3 * (im.get("georef_error_m") or 0) + 1.0]
        if len(moved) >= 2:
            for c in SUB:
                if c not in (BST, MOD):
                    w[c] = max(w.get(c, 0), 1.0)
        return w

    def _c_subbottom(self, d):
        # Blocks resting on sediment => P exists: refutes in-place natural origins (bedrock,
        # concretion), favours placed/transported ones. 'Continuous with bedrock' is neutral
        # (old placed blocks can be cemented to the floor). Burial evidence only adjusts other
        # tests' slack (see e_window / hydro), it is not a constraint itself.
        if d.get("contact") == "rests_on_sediment":
            return {BED: 1.0, CON: 1.0}
        return {}

    def _bias_range(self):
        v = self.data.get("hydro_validate")
        if v and v.get("bias_estimate"):
            b = float(v["bias_estimate"])
            return b / 1.25, b * 1.25, True
        return self.bias_nom[0], self.bias_nom[1], False

    def _c_hydro(self, d):
        # Thresholds corrected by the equation bias (validated: +-25%; else the nominal range).
        # Storm (or 1755) forcing below every plausible threshold => that event could not have
        # placed the blocks: refutes storm/tsunami boulders (favours the claim).
        # 50-yr storms above every plausible threshold => blocks are mobile today, so an old
        # structure cannot still stand: refutes ancient and Roman.
        # Breaker-zone forcing above the threshold with burial ruled out => an ancient site could
        # not have survived the sea-level rise: refutes the claim.
        u = [x for x in (d.get("u_crit_est_m_s") or []) if x is not None]
        if not u:
            return {}
        b_lo, b_hi, val = self._bias_range()
        med = statistics.median(u)
        u_lo, u_hi = med / b_hi, med / b_lo
        wt = 2.0 if val else 1.0
        s = 1.2
        st, ts, br = d.get("u_storm50_est_m_s"), d.get("u_1755_est_m_s"), d.get("u_breaker_est_m_s")
        w = {}
        if st is not None and st * s < u_lo:
            w[BST] = wt
        if ts is not None and ts * s < u_lo:
            w[BTS] = wt
        if st is not None and ts is not None and max(st, ts) * 1.5 * s < u_lo:
            w[BOL] = wt
        if st is not None and st > u_hi * s:
            w[ANC] = max(w.get(ANC, 0), wt)
            w[ROM] = max(w.get(ROM, 0), wt)
        if br is not None and self.burial_ruled_out() and br > u_hi * s:
            w[ANC] = max(w.get(ANC, 0), 1.0)
        return w

    def _e_interval(self, d):
        ped = [x for x in (d.get("pedestal_mm") or []) if x is not None]
        if not ped:
            return None
        m = statistics.median(ped)
        cal = self.data.get("pedestal_cal")
        if cal and cal.get("wear_rate_mm_per_yr"):
            wc = float(cal["wear_rate_mm_per_yr"])
            w_lo, w_hi, calibrated = wc / 1.25, wc * 1.25, True
        else:
            w_lo, w_hi, calibrated = self.wear_nom[0], self.wear_nom[1], False
        scour_lo, scour_hi = 0.5, 2.0          # site scour/burial history, unseen by calibration
        e_lo = max(0.0, m - 20.0) / (w_hi * scour_hi)
        e_hi = (m + 20.0) / (w_lo * scour_lo)
        return e_lo, e_hi, calibrated

    def _c_pedestal(self, d):
        # Exposure interval E from pedestal / wear rate. E older than a class allows (E_lo > its
        # upper bound) refutes that class: an old exposure refutes recent works and favours the
        # claim; an exposure older than drowning would refute it. E younger than a class needs
        # (only when burial is ruled out) refutes it: a young exposure refutes the claim.
        r = self._e_interval(d)
        if r is None:
            return {}
        e_lo, e_hi, cal = r
        wt = 2.0 if cal else 1.0
        bro = self.burial_ruled_out()
        w = {}
        for c in SUB:
            lo, hi = self.e_window(c, bro)
            if e_lo > hi:
                w[c] = wt
            elif e_hi < lo:
                w[c] = 1.0 if c in (ANC, ROM) else wt   # scour can shorten pedestals
        return w

    def _c_bedding(self, d):
        # Bedding coherent with the floor (dip and strike both small on most blocks) => never
        # moved: refutes every moved origin, including the claim. Discordant on most blocks =>
        # P exists: refutes in-place bedrock (favours the claim and other moved origins).
        bl = d.get("blocks") or []
        if not bl:
            return {}
        conc = sum(1 for b in bl if (b.get("dip_diff_deg") if b.get("dip_diff_deg") is not None else 99) < 10
                   and (b.get("strike_diff_deg") if b.get("strike_diff_deg") is not None else 99) < 15)
        f = conc / len(bl)
        if f >= 0.7:
            return {c: 1.0 for c in SUB if c != BED}
        if f <= 0.3:
            return {BED: 1.0}
        return {}

    def _c_refit(self, d):
        # Refit at ~0 m => cracked in place: refutes moved origins (including the claim).
        # Far refit along the wave approach => wave transport: refutes in-place origins.
        # Near downslope refit => collapse of a standing structure: refutes in-place bedrock and
        # wave-transported boulders (favours built).
        m = [x for x in (d.get("displaced") or []) if x.get("matched")]
        if not m:
            return {}
        lab = []
        for x in m:
            dist = x.get("distance_m") or 0.0
            ang = x.get("angle_to_wave_approach_deg")
            ang = 90.0 if ang is None else ang
            if dist < 0.15:
                lab.append("inplace")
            elif dist > 5.0 and (ang < 30 or ang > 150):
                lab.append("wave")
            elif x.get("downslope"):
                lab.append("collapse")
            else:
                lab.append("other")
        top = max(sorted(set(lab)), key=lab.count)
        if lab.count(top) * 2 <= len(lab) or top == "other":
            return {}
        if top == "inplace":
            return {c: 1.0 for c in SUB if c not in IN_PLACE}
        if top == "wave":
            return {BED: 1.0, CON: 1.0}
        return {BED: 1.0, BST: 1.0, BTS: 1.0, BOL: 1.0}

    def _c_lab_sample(self, d):
        # Authigenic concretion fabric => diagenetic F: refutes every origin but concretion
        # (refutes the claim). Tool marks => worked stone: refutes all natural origins (favours
        # the claim and recent works alike). Exotic stone refutes in-place origins.
        # Local bedrock without marks is neutral (builders used local stone).
        w = {}
        if d.get("mineralogy") == "authigenic_concretion":
            for c in SUB:
                if c != CON:
                    w[c] = 2.0
        elif d.get("mineralogy") == "exotic_stone":
            w[BED] = w[CON] = 1.0
        if d.get("tool_marks"):
            for c in NATURAL:
                w[c] = 2.0
        return w

    def _period_window(self, p):
        return {"prehistoric": (self.D_lo * 0.7, 1e6), "roman": (1400.0, 2600.0),
                "post_medieval": (40.0, 550.0), "modern": (0.0, 130.0)}.get(p)

    def _c_artefact_search(self, d):
        # Only artefacts that look 'in context' (>=3 diagnostic finds, period and date agreeing)
        # bound P; loose/stray finds and contradictory dates add nothing. A prehistoric
        # in-context assemblage favours the claim (refutes recent works and in-place natural);
        # a Roman/post-medieval/modern one refutes the claim.
        n = d.get("diagnostic_artefacts") or 0
        if n < 3:
            return {}
        pw = self._period_window(d.get("period"))
        dt = d.get("dated_organic_years")
        if pw is None:
            return {}
        if dt is not None:
            if not (pw[0] / 1.3 <= dt <= pw[1] * 1.3):
                return {}
            win = (max(pw[0], dt / 1.5), min(pw[1], dt * 1.5))
        else:
            win = pw
        w = {}
        for c in BUILT:
            lo, hi = self.p_window(c)
            if hi < win[0] or lo > win[1]:
                w[c] = 1.0
        w[BED] = w[CON] = 1.0
        return w

    def _c_bracket(self, d):
        # Foundation bracketing bounds P directly (+-15%, widened to +-30%): any class whose P
        # window misses it is refuted (an old bracket favours the claim, a young one refutes it).
        # A datable foundation contact refutes in-place origins (weakly: 'usually').
        # No foundation contact refutes built origins weakly (bedrock/concretion usually give it).
        r = d.get("result")
        if r == "no_foundation_contact":
            return {c: 1.0 for c in BUILT}
        if r == "no_datable_material":
            return {BED: 1.0, CON: 1.0}
        e, l = d.get("earliest_years"), d.get("latest_years")
        if e is None or l is None:
            return {}
        lo, hi = min(e, l) / 1.3, max(e, l) * 1.3
        w = {BED: 1.0, CON: 1.0}
        for c in SUB:
            pw = self.p_window(c)
            if pw is not None and (pw[1] < lo or pw[0] > hi):
                w[c] = 2.0
        return w

    def _c_parade(self, d):
        # Soft tie-breaker on the built/natural split, weighted by the raters' own hit rate on
        # local foils: closer to the built foils refutes natural (favours built incl. the claim),
        # closer to the natural foils refutes built (refutes the claim). Never above weight 1.
        nat, blt = d.get("natural_foil_called_built_rate"), d.get("built_foil_called_built_rate")
        x = d.get("called_built_rate")
        if None in (nat, blt, x) or blt - nat < 0.3:
            return {}
        pos = (x - nat) / (blt - nat)
        wt = min(1.0, (blt - nat) / 0.5)
        if pos >= 0.75:
            return {c: wt for c in NATURAL}
        if pos <= 0.25:
            return {c: wt for c in BUILT}
        return {}

    # ---------------------------------------------------------------- consistency
    @staticmethod
    def weights(cons):
        W = {c: 0.0 for c in SUB}
        for _, w in cons:
            for c, x in w.items():
                W[c] += x
        return W

    def survivors(self):
        cons = self.constraints()
        W = self.weights(cons)
        alive = {c for c in SUB if W[c] < THRESH}
        self.dropped = None
        if not alive and cons:
            # conflict: drop the lowest-confidence constraint once and recheck
            weakest = min(cons, key=lambda cw: (max(cw[1].values()), sum(cw[1].values())))
            cons = [x for x in cons if x is not weakest]
            W = self.weights(cons)
            alive = {c for c in SUB if W[c] < THRESH}
            self.dropped = weakest[0]
        return alive, W

