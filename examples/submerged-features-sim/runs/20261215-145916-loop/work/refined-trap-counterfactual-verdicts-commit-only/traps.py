"""Trap catalogue for the trap-counterfactual investigator.

Each trap is a named way a non-target origin fakes a reading in one physical channel.
  trigger   predicate on the bought results (signature of the trap in the evidence)
  fakes     classes the faked reading pushes toward
  against   classes the faked reading pushes against
  cf        counterfactual: scorer options that reinterpret the trap's channel as the
            trap's artefact (see solver.score)
  unmaskers tests that tell the trap apart from a genuine signal, with a hand-set
            discriminating power (nats) used for buying

Every trap names both directions: the trigger reading is what would favour one side, the
unmaskers are what decides whether that reading is genuine (favours it) or the trap
(refutes it). Traps run both ways: T1/T2/T5 fake a refutation of the claim, T3/T4 fake
support for built, T6 fakes 'long-standing' (or its absence) in either direction.
Standard library only.
"""
from __future__ import annotations

A, R, N = 0, 1, 2
ALL = frozenset((A, R, N))

YOUNG_CRUST_YEARS = 3000.0   # NOTES: crust dates marine growth, not placement
LOW_POWER = 0.6              # archive image detection power below which a null is weak
import os as _os
EXTENDED = _os.environ.get("SOLVER_TRAPS", "extended") == "extended"
SAND_NULLS = 2               # NOTES: each image misses an existing feature 8% of the time
SCOUR_FACTOR = 2.0           # NOTES: site pedestals scaled by exp(N(0, 0.35)); ~2 sd


def surface_reads(res):
    """(built_look, not_built_look) flags from expert, survey contacts and blind parade."""
    built, notbuilt = False, False
    if "expert_look" in res:
        if res["expert_look"].get("looks_built"):
            built = True
        else:
            notbuilt = True
    if "survey" in res:
        bl = res["survey"].get("blocks") or []
        nb = max(1, len(bl))
        fi = sum(1 for b in bl if b.get("contact") == "interlocked") / nb
        if fi >= 0.3:
            built = True
        elif fi == 0:
            notbuilt = True
    if "parade" in res:
        z = parade_z(res["parade"])
        if z >= 0.6:
            built = True
        elif z <= 0.2:
            notbuilt = True
    return built, notbuilt


def parade_z(p):
    nat = float(p.get("natural_foil_called_built_rate") or 0.3)
    blt = float(p.get("built_foil_called_built_rate") or 0.8)
    cb = float(p.get("called_built_rate") or 0.0)
    return (cb - nat) / max(0.05, blt - nat)


def attached_fraction(res):
    if "survey" not in res:
        return 0.0
    bl = res["survey"].get("blocks") or []
    return sum(1 for b in bl if b.get("contact") == "joint_bounded") / max(1, len(bl))


def stray_artefact(res):
    """An artefact or date not backed by a cluster in context (fewer than 3 diagnostic)."""
    if "artefact_search" not in res:
        return False
    a = res["artefact_search"]
    n = int(a.get("diagnostic_artefacts") or 0)
    dt = a.get("dated_organic_years")
    return (0 < n < 3) or (dt is not None and n < 3)


def low_power_null(res):
    if "archive" not in res:
        return False
    if EXTENDED:  # sand can hide a feature in any image: any null is a possible fake
        return any(not im.get("seen") for im in (res["archive"].get("images") or []))
    return any((not im.get("seen")) and float(im.get("control_detect_rate") or 0) < LOW_POWER
               for im in (res["archive"].get("images") or []))


def _t1(res):
    c = res.get("encrust_c14", {}).get("crust_age_years")
    return c is not None and float(c) < YOUNG_CRUST_YEARS


def _t2(res):
    return attached_fraction(res) >= 0.2


def _t4(res):
    built, _ = surface_reads(res)
    return built or ("hydro" in res and "hydro_validate" not in res)


def _t5(res):
    return surface_reads(res)[1]


TRAPS = [
    dict(name="T1_young_crust", trigger=_t1, fakes={R}, against={A},
         cf={"crust": "zero"},
         unmaskers={"bracket": 2.0, "pedestal": 1.2, "pedestal_cal": 0.6}),
    dict(name="T2_cemented_attachment", trigger=_t2, fakes={N}, against={A},
         cf={"attached": "neutral_AN"},
         unmaskers={"subbottom": 0.8, "lab_sample": 1.0}),
    dict(name="T3_stray_artefact", trigger=stray_artefact, fakes={A, R}, against={N},
         cf={"stray": "zero"},
         unmaskers={"artefact_search": 0.9, "bracket": 1.5}),
    dict(name="T4_boulder_field", trigger=_t4, fakes={A, R}, against={N},
         cf={"transport": "worst", "builtlook": "zero"},
         unmaskers={"hydro_validate": 0.8, "bedding": 1.0, "refit": 0.6}),
    dict(name="T5_eroded_early_work", trigger=_t5, fakes={N}, against={A},
         cf={"notbuilt": "neutral_AN"},
         unmaskers={"subbottom": 0.8, "artefact_search": 0.9, "bracket": 1.5}),
    dict(name="T6_low_power_null", trigger=low_power_null, fakes=ALL, against=ALL,
         cf={"archive_lowpower_null": "drop"},
         unmaskers={"records": 1.0}),
]
if EXTENDED:
    # T7 scour: pedestal heights carry a site-specific scour/burial factor that the local
    # wear calibration does not see. Short exposure fakes a recent work (refutes the claim);
    # long exposure fakes an old one (favours it). Counterfactual: exposure rescaled by the
    # scour factor either way, worst case for the leader. Unmaskers: independent clocks.
    TRAPS.append(dict(name="T7_pedestal_scour", trigger=lambda res: "pedestal" in res,
                      fakes=ALL, against=ALL, cf={"pedestal": "worst"},
                      unmaskers={"bracket": 1.5, "artefact_search": 0.9, "records": 0.5}))


def scrambled(traps):
    """Control (c): same triggers and fake directions, but each trap's counterfactual and
    unmaskers point at the next trap's channel (a fixed derangement)."""
    k = len(traps)
    out = []
    for i, t in enumerate(traps):
        o = traps[(i + 1) % k]
        out.append(dict(t, cf=o["cf"], unmaskers=o["unmaskers"]))
    return out
