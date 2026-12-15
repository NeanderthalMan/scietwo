"""Synthetic claimed submerged sites. Do not modify: bench.py trusts it.

A toy model for grading a protocol that tests claims of submerged ruins, not a model of any
real site. Each scenario hides what a claimed "walled" seabed feature really is, and the
investigator can only buy tests and read what they return. See NOTES.md for every model and
its ranges.

Truth, per scenario (never sent to the investigator):
  origin       ancient   placed by people before the site drowned (the claim is true)
               roman     a Roman-era work or ballast pile (~2 ka)
               corral    a stone tidal fish trap, 16th-20th c., kept up by people (intertidal only)
               modern    20th-century debris or works
               bedrock   jointed tabular outcrop or beachrock, cracked in place
               boulders  a storm or tsunami boulder field
               concretion  authigenic concretions exhumed from their host rock (Zakynthos type)
  verdict class: ancient -> "ancient_built"; roman, corral, modern -> "recent_built";
                 bedrock, boulders, concretion -> "natural"

Hidden nuisances: a scenario-wide bias in the boulder-transport equations (the Cox et al. 2020
critique), the local pedestal wear rate, burial of a deep site during the sea-level rise, sand
covering features in some images, the claimant withholding the location or the footage.
"""
from __future__ import annotations

import math
import random

BUDGET_USD = 60000.0
IMAGE_YEARS = (1946, 1957, 1977, 1984, 1997, 2004, 2008, 2011, 2014, 2017, 2020, 2023)
NOW = 2025
DEPTHS = (0.0, 8.0, 20.0)  # intertidal, shallow, deep (m below present low water)
ORIGINS = ("ancient", "roman", "corral", "modern", "bedrock", "boulders", "concretion")
VERDICT_OF = {"ancient": "ancient_built", "roman": "recent_built", "corral": "recent_built",
              "modern": "recent_built", "bedrock": "natural", "boulders": "natural",
              "concretion": "natural"}
BUILT = ("ancient", "roman", "corral", "modern")
VERDICTS = ("ancient_built", "recent_built", "natural", "undetermined")
# Years since the site entered the marine wear window (sea level reached it), by depth.
DROWNED_YEARS = {0.0: 6500, 8.0: 8000, 20.0: 9000}
COSTS = {
    "expert_look": 500.0,     # one expert views the claimant's images, unblinded
    "encrust_c14": 1500.0,    # radiocarbon on the encrustation of one block
    "records": 800.0,         # archive search: corral concessions, harbour and works records
    "archive": 2500.0,        # dated aerial/satellite stack with control-based detection power
    "footage_geometry": 500.0,  # block axes from the claimant's scaled footage
    "survey": 7000.0,         # diver photogrammetry survey of the listed blocks
    "subbottom": 3000.0,      # sub-bottom profile / probe check for past burial
    "hydro": 3000.0,          # boulder-transport thresholds vs forcing history
    "hydro_validate": 4000.0,  # the same model run on local blocks of known history
    "pedestal": 4000.0,       # pedestal heights under the listed blocks
    "pedestal_cal": 5000.0,   # local wear rate from blocks of known emplacement date
    "bedding": 2500.0,        # bedding dip/strike of each block vs adjacent bedrock
    "refit": 3000.0,          # digital refit of displaced blocks to their gaps
    "parade": 6000.0,         # blind identification parade with local foils
    "bracket": 12000.0,       # foundation-contact bracketing (permit, cores, OSL/14C)
    "lab_sample": 5000.0,     # sampled blocks: petrography, XRD, stable and Sr isotopes, tool marks
    "artefact_search": 10000.0,  # test pits / airlift at the structure's base, finds in context
}
TESTS = tuple(COSTS)
NEEDS_SURVEY = ("subbottom", "pedestal", "bedding", "refit", "bracket", "lab_sample",
                "artefact_search")
FIELD = ("archive", "survey", "subbottom", "bracket", "artefact_search")  # x3 if not located
NOMINAL = {  # what the literature says, given to the investigator (truth is drawn within)
    "wear_rate_mm_per_yr": {"0": [0.06, 0.25], "8": [0.02, 0.08], "20": [0.006, 0.025]},
    "drowned_years_ago": {"0": 6500, "8": 8000, "20": 9000},
    "equation_bias_factor": [0.4, 2.0],
}


def info_public() -> dict:
    return {"budget_usd": BUDGET_USD, "costs": dict(COSTS), "tests": list(TESTS),
            "verdicts": list(VERDICTS), "image_years": list(IMAGE_YEARS), "now": NOW,
            "nominal": NOMINAL}


def _ln(r: random.Random, med: float, sd: float) -> float:
    return med * math.exp(r.gauss(0, sd))


class Scenario:
    def __init__(self, seed: int, origin: str):
        r = random.Random(seed)
        self.seed, self.origin = seed, origin
        if origin == "corral":
            self.depth = 0.0
        elif origin == "concretion":  # snorkel-depth look-alikes (Zakynthos, 2-5 m)
            self.depth = r.choice((0.0, 8.0))
        else:
            self.depth = r.choice(DEPTHS)
        d = self.depth
        self.cooperates = r.random() < 0.75
        self.footage_scaled = self.cooperates and r.random() < 0.5
        # forcing at the site: near-bed flow (m/s) of the 50-yr storm, the 1755 tsunami, and
        # breaker-zone passage during the sea-level rise
        self.u_storm = {0.0: r.uniform(4, 6), 8.0: r.uniform(1.5, 2.5), 20.0: r.uniform(0.6, 1.2)}[d]
        self.u_1755 = {0.0: r.uniform(5, 9), 8.0: r.uniform(3, 6), 20.0: r.uniform(1.5, 3.5)}[d]
        self.u_breaker = r.uniform(4, 6)
        self.buried_transgression = origin == "ancient" and d > 0 and r.random() < 0.35
        self.bias = math.exp(r.gauss(-0.2, 0.4))  # equation bias, scenario-wide
        lo, hi = NOMINAL["wear_rate_mm_per_yr"][str(int(d))]
        self.wear = math.exp(r.uniform(math.log(lo), math.log(hi)))
        self.mobile = False
        # emplacement age (years before NOW) of the arrangement as it is now
        if origin == "ancient":
            self.age = r.uniform(DROWNED_YEARS[d] + 500, 13000)
        elif origin == "roman":
            self.age = r.uniform(1700, 2200)
        elif origin == "corral":
            self.age = r.uniform(60, 450)  # last rebuilt
        elif origin == "modern":
            self.age = r.uniform(30, 80)
        elif origin == "bedrock":
            self.age = r.uniform(2000, 20000)  # cracking in place; not an emplacement
        elif origin == "concretion":
            self.age = r.uniform(300, 5000)  # exhumed from its host rock by erosion
        else:
            kind = r.choices(["1755", "storm", "old"], [0.45, 0.35, 0.2])[0]
            self.age = {"1755": NOW - 1755, "storm": r.uniform(15, 120), "old": r.uniform(2000, 3000)}[kind]
            self.mobile = kind == "storm"
        # Share of blocks that a diver reads as bonded to the rock floor. Natural rock: joint-bounded
        # blocks. Placed blocks: cemented to the floor by beachrock or marine carbonate, more so the
        # older they are. The ranges overlap: "attached or placed?" is what real disputes argue.
        self.joint_frac = {"bedrock": r.uniform(0.3, 0.8), "concretion": r.uniform(0.1, 0.6)}.get(origin, 0.0)
        self.cement_frac = {"ancient": r.uniform(0.05, 0.4), "roman": r.uniform(0.0, 0.15)}.get(origin, 0.0)
        # Site-specific scour and burial history distort pedestal heights; local calibration on
        # known-age blocks elsewhere does not see it.
        self.ped_distort = math.exp(r.gauss(0, 0.35))
        self.n_blocks = r.randint(8, 18)
        self.n_displaced = r.randint(2, 4)
        self.blocks = [self._block(r) for _ in range(self.n_blocks)]
        self.noise_seed = r.randrange(1 << 30)

    def _required(self) -> float:
        """Flow the present arrangement must have survived since emplacement."""
        d, o = self.depth, self.origin
        if o == "ancient":
            need = [self.u_1755, self.u_storm]
            if not self.buried_transgression:
                need.append(self.u_breaker)
            return max(need)
        if o == "roman":
            return max(self.u_1755, self.u_storm)
        return 0.0

    def _block(self, r: random.Random) -> dict:
        o = self.origin
        joint = o in ("bedrock", "concretion") and r.random() < self.joint_frac
        cemented = r.random() < self.cement_frac
        if o == "concretion":
            u = 25.0 if joint else self.u_storm * r.uniform(1.2, 3.0)  # dense, partly rooted
        elif o in ("ancient", "roman"):
            u = self._required() * r.uniform(1.1, 3.0)
        elif o == "corral":
            u = _ln(r, self.u_storm * 1.0, 0.4)
        elif o == "modern":
            u = _ln(r, self.u_storm * 0.8, 0.5)
        elif o == "bedrock":
            u = 25.0 if joint else self.u_storm * r.uniform(0.9, 2.0)
        elif self.mobile:
            u = self.u_storm * r.uniform(0.4, 0.95)
        elif self.age > 1000:
            u = max(self.u_1755, self.u_storm) * r.uniform(1.0, 1.6)
        else:  # 1755 boulders: moved by 1755, survived storms since
            u = r.uniform(max(self.u_storm, 0.5 * self.u_1755), self.u_1755)
        a = _ln(r, 1.2, 0.35)
        return {"u_crit": u, "joint": joint, "cemented": cemented, "a": a, "b": a * r.uniform(0.5, 0.9),
                "c": a * r.uniform(0.2, 0.5), "rel": r.uniform(0.75, 1.3)}


class Site:
    """Answers one investigator's tests on one scenario."""

    def __init__(self, sc: Scenario):
        self.sc = sc
        self.r = random.Random(sc.noise_seed)
        self.cost = 0.0
        self.surveyed = False
        self.geometry = False

    def info(self) -> dict:
        sc = self.sc
        out = info_public()
        out.update({
            "located": sc.cooperates,
            "depth_m": sc.depth if sc.cooperates else None,
            "candidate_depths_m": [sc.depth] if sc.cooperates else list(DEPTHS),
            "footage": sc.cooperates,
            "footage_scaled": sc.footage_scaled,
            "n_blocks": sc.n_blocks,
            "n_displaced": sc.n_displaced,
        })
        return out

    def run(self, req: dict) -> dict:
        if not isinstance(req, dict) or req.get("test") not in COSTS:
            raise ValueError("unknown test")
        t = req["test"]
        sc = self.sc
        if t in NEEDS_SURVEY and not self.surveyed:
            raise ValueError(f"{t} needs a survey first")
        if t == "hydro" and not self.geometry:
            raise ValueError("hydro needs block geometry (survey or footage_geometry)")
        if t in ("parade", "footage_geometry") and not sc.cooperates:
            return self._charge(t, {"test": t, "available": False, "reason": "claimant withheld footage"}, 0)
        if t == "footage_geometry" and not sc.footage_scaled:
            return self._charge(t, {"test": t, "available": False, "reason": "footage has no scale"}, 0)
        mult = 3.0 if (t in FIELD and not sc.cooperates) else 1.0
        out = getattr(self, "_" + t)()
        out["test"] = t
        return self._charge(t, out, mult)

    def _charge(self, t, out, mult):
        self.cost += COSTS[t] * mult
        out["cost_usd_so_far"] = round(self.cost, 2)
        return out

    # --- tests ---------------------------------------------------------------------------
    def _expert_look(self):
        # Real early stone work is low and shape-ambiguous (Lake Constance mounds, drive lanes);
        # concretions can look like paving and column bases (Zakynthos).
        p = {"ancient": 0.65, "roman": 0.85, "corral": 0.85, "modern": 0.8,
             "bedrock": 0.6, "boulders": 0.3, "concretion": 0.85}[self.sc.origin]
        return {"looks_built": self.r.random() < p}

    def _encrust_c14(self):
        sc = self.sc
        natural_rock = sc.origin in ("bedrock", "concretion")
        submerged = DROWNED_YEARS[sc.depth] if natural_rock else min(sc.age, DROWNED_YEARS[sc.depth])
        crust = min(submerged, self.r.uniform(200, 1800))
        return {"crust_age_years": round(crust * math.exp(self.r.gauss(0, 0.1)))}

    def _records(self):
        o = self.sc.origin
        hit = {"corral": ("corral_concession", 0.75), "roman": ("roman_inventory", 0.35),
               "modern": ("works_record", 0.5)}.get(o)
        if hit and self.r.random() < hit[1]:
            return {"match": hit[0], "overlap": round(self.r.uniform(0.72, 0.95), 2)}
        if self.r.random() < 0.04:
            return {"match": "corral_concession", "overlap": round(self.r.uniform(0.71, 0.8), 2)}
        return {"match": None, "overlap": 0.0}

    def _archive(self):
        sc = self.sc
        lo, hi = {0.0: (0.75, 0.98), 8.0: (0.2, 0.6), 20.0: (0.0, 0.1)}[sc.depth]
        emerged = NOW - sc.age
        moves = sorted(self.r.uniform(1946, 2023) for _ in range(3)) if sc.mobile else []
        imgs = []
        for y in IMAGE_YEARS:
            p = self.r.uniform(lo, hi)
            controls = sum(self.r.random() < p for _ in range(10)) / 10
            exists = y >= emerged
            buried = self.r.random() < 0.08
            seen = (exists and not buried and self.r.random() < p) or self.r.random() < 0.02
            shift = sum(1 for m in moves if m > y) * self.r.uniform(4, 12) if sc.mobile else 0.0
            err = 8.0 if y < 1980 else 2.0
            off = abs(shift + self.r.gauss(0, err)) if seen else None
            imgs.append({"year": y, "control_detect_rate": controls, "seen": seen,
                         "offset_m": None if off is None else round(off, 1),
                         "georef_error_m": err})
        return {"images": imgs}

    def _geometry(self, noise):
        out = []
        for i, b in enumerate(self.sc.blocks):
            f = lambda v: round(v * math.exp(self.r.gauss(0, noise)), 3)
            contact = "joint_bounded" if b["joint"] or b["cemented"] else (
                "interlocked" if self.sc.origin in ("ancient", "roman", "corral") and self.r.random() < 0.5
                else "free")
            if b["joint"] and self.r.random() < 0.15:
                contact = "free"  # misread
            out.append({"id": i, "a_m": f(b["a"]), "b_m": f(b["b"]), "c_m": f(b["c"]),
                        "contact": contact})
        return out

    def _footage_geometry(self):
        self.geometry = True
        return {"blocks": self._geometry(0.2)}

    def _survey(self):
        self.surveyed = self.geometry = True
        return {"blocks": self._geometry(0.05),
                "displaced_ids": list(range(self.sc.n_blocks - self.sc.n_displaced, self.sc.n_blocks))}

    def _subbottom(self):
        sc = self.sc
        b = sc.buried_transgression
        # What the blocks stand on (the Lake Constance test: mounds resting on postglacial sediment)
        if sc.origin == "bedrock":
            on = "continuous_with_bedrock" if self.r.random() < 0.85 else "rests_on_sediment"
        elif sc.origin == "concretion":
            on = "continuous_with_bedrock" if self.r.random() < 0.6 else "rests_on_sediment"
        else:
            on = "rests_on_sediment" if self.r.random() < 0.8 else "continuous_with_bedrock"
        return {"past_burial_evidence": (self.r.random() < 0.8) if b else (self.r.random() < 0.1),
                "contact": on}

    def _lab_sample(self):
        """Petrography, XRD, stable and Sr isotopes on sampled blocks (the Zakynthos test)."""
        o, r = self.sc.origin, self.r
        if o == "concretion":
            min_ = "authigenic_concretion" if r.random() < 0.9 else "local_bedrock"
        elif o in ("bedrock", "boulders"):
            min_ = "local_bedrock" if r.random() < 0.9 else "authigenic_concretion"
        elif o == "roman":
            min_ = "exotic_stone" if r.random() < 0.3 else "local_bedrock"  # imported ballast
        elif o == "modern":
            min_ = "exotic_stone" if r.random() < 0.4 else "local_bedrock"
        else:  # builders use the local calcarenite: the rock alone does not tell built from natural
            min_ = "local_bedrock" if r.random() < 0.95 else "exotic_stone"
        tm = {"ancient": 0.15, "roman": 0.5, "corral": 0.2, "modern": 0.6}.get(o, 0.03)
        return {"mineralogy": min_, "tool_marks": r.random() < tm}

    def _artefact_search(self):
        """Test pits at the structure's base: diagnostic finds in context, and any dated organic."""
        sc, r = self.sc, self.r
        p_find, period = {"ancient": (0.45, "prehistoric"), "roman": (0.7, "roman"),
                          "corral": (0.4, "post_medieval"), "modern": (0.8, "modern")}.get(
                              sc.origin, (0.0, None))
        out = {"diagnostic_artefacts": 0, "period": None, "dated_organic_years": None}
        if r.random() < p_find:
            out.update(diagnostic_artefacts=r.randint(1, 12), period=period)
            if r.random() < 0.35:
                out["dated_organic_years"] = round(sc.age * math.exp(r.gauss(0, 0.1)))
        elif sc.origin not in BUILT and r.random() < 0.25:
            # stray finds over natural rock: shipping losses, offerings (Khoa Reef), anchors
            out.update(diagnostic_artefacts=r.randint(1, 3),
                       period=r.choice(("roman", "post_medieval", "modern")))
        if out["dated_organic_years"] is None and r.random() < 0.1:
            out["dated_organic_years"] = round(r.uniform(500, 12000))  # driftwood, natural bone bed
        return out

    def _hydro(self):
        sc = self.sc
        ln = lambda v, s: round(v * math.exp(self.r.gauss(0, s)), 3)
        return {"u_crit_est_m_s": [ln(b["u_crit"] * sc.bias, 0.1) for b in sc.blocks],
                "u_storm50_est_m_s": ln(sc.u_storm, 0.25),
                "u_1755_est_m_s": ln(sc.u_1755, 0.25),
                "u_breaker_est_m_s": ln(sc.u_breaker, 0.2)}

    def _hydro_validate(self):
        return {"bias_estimate": round(self.sc.bias * math.exp(self.r.gauss(0, 0.15)), 3),
                "n_known_blocks": 12}

    def _pedestal(self):
        sc = self.sc
        out = []
        if sc.origin in ("bedrock", "concretion"):
            years = None
        elif sc.origin == "ancient":
            years = DROWNED_YEARS[sc.depth] * (0.4 if sc.buried_transgression else 1.0)
        else:
            years = min(sc.age, DROWNED_YEARS[sc.depth])
        for b in sc.blocks:
            if b["joint"]:
                out.append(None)  # attached to bedrock: no pedestal to measure
                continue
            y = self.r.uniform(300, 5000) if years is None else years  # loose bedrock fragment
            h = sc.wear * y * b["rel"] * sc.ped_distort + self.r.gauss(0, 10)
            out.append(round(max(h, 0.0), 1))
        return {"pedestal_mm": out}

    def _pedestal_cal(self):
        return {"wear_rate_mm_per_yr": round(self.sc.wear * math.exp(self.r.gauss(0, 0.15)), 4)}

    def _bedding(self):
        o = self.sc.origin
        out = []
        for b in self.sc.blocks:
            if o == "bedrock":
                dip, strike = abs(self.r.gauss(0, 6)), abs(self.r.gauss(0, 10))
            elif o in ("ancient", "roman", "corral"):
                dip = abs(self.r.gauss(0, 6)) if self.r.random() < 0.7 else self.r.uniform(0, 90)
                strike = self.r.uniform(0, 90)
            else:
                dip, strike = self.r.uniform(0, 90), self.r.uniform(0, 90)
            out.append({"dip_diff_deg": round(dip, 1), "strike_diff_deg": round(strike, 1)})
        return {"blocks": out}

    def _refit(self):
        o = self.sc.origin
        out = []
        for _ in range(self.sc.n_displaced):
            if self.r.random() < 0.3:
                out.append({"matched": False})
                continue
            if o in ("ancient", "roman", "corral", "modern"):
                dist, along, down = self.r.uniform(0.3, 2.5), self.r.uniform(0, 180), self.r.random() < 0.85
            elif o == "boulders":
                dist, along, down = self.r.uniform(5, 60), abs(self.r.gauss(0, 25)), self.r.random() < 0.5
            else:
                dist, along, down = self.r.uniform(0.0, 0.4), self.r.uniform(0, 180), self.r.random() < 0.5
            out.append({"matched": True, "distance_m": round(dist, 2),
                        "angle_to_wave_approach_deg": round(along, 1), "downslope": down})
        return {"displaced": out}

    def _parade(self):
        o = self.sc.origin
        p = {"ancient": 0.55, "roman": 0.75, "corral": 0.8, "modern": 0.7,
             "bedrock": 0.45, "boulders": 0.25, "concretion": 0.75}[o]
        n = 6 * 15  # 6 raters x 15 diagnostic images
        built = sum(self.r.random() < p for _ in range(n)) / n
        foils_nat = sum(self.r.random() < 0.3 for _ in range(n)) / n
        foils_built = sum(self.r.random() < 0.78 for _ in range(n)) / n
        type_p = {"corral": ("corral", 0.6), "roman": ("roman", 0.3), "modern": ("modern", 0.5),
                  "ancient": ("ancient_unknown", 0.4)}.get(o)
        votes = {k: 0 for k in ("ancient_unknown", "roman", "corral", "modern")}
        for _ in range(6):
            if type_p and self.r.random() < type_p[1]:
                votes[type_p[0]] += 1
            else:
                votes[self.r.choice(list(votes))] += 1
        return {"called_built_rate": round(built, 3), "natural_foil_called_built_rate": round(foils_nat, 3),
                "built_foil_called_built_rate": round(foils_built, 3), "type_votes": votes,
                "claimant_d_prime": round(self.r.uniform(0.2, 1.6), 2)}

    def _bracket(self):
        sc = self.sc
        if sc.origin in ("bedrock", "concretion"):
            if self.r.random() < 0.7:
                return {"result": "no_foundation_contact"}
            lo = self.r.uniform(500, 15000)
            return {"result": "bracket", "earliest_years": round(lo * 1.5), "latest_years": round(lo)}
        if self.r.random() < (0.2 if sc.depth == 0 else 0.4):
            return {"result": "no_datable_material"}
        e = math.exp(self.r.gauss(0, 0.15))
        return {"result": "bracket", "earliest_years": round(sc.age * 1.25 * e),
                "latest_years": round(sc.age * 0.75 * e)}


def check_verdict(res) -> str:
    if not isinstance(res, dict) or res.get("verdict") not in VERDICTS:
        raise ValueError("verdict must be one of " + ", ".join(VERDICTS))
    return res["verdict"]
