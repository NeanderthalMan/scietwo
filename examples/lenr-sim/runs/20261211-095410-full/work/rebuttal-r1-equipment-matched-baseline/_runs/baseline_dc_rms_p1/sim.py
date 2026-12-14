"""Synthetic two-cell calorimetry, MFMP Celani-wire style. Do not modify: bench.py trusts it.

This is a toy model for grading experimental design and analysis, not a claim about physics.
Each scenario hides a truth (a real excess-heat effect or none) and a set of artefacts drawn
from the objections raised against MFMP-style measurements (see NOTES.md). The experimenter
never sees the truth: it chooses equipment and epochs and receives only what the instruments
would show.

Truth, per scenario:
  effect_w      excess power of a treated wire while the effect is on (0 in null scenarios)
  p_star_w      the effect only switches on at input power >= p_star_w, in H2, on a treated wire
  duty          the effect is intermittent: an on/off Markov process with this duty cycle

Artefacts, per scenario (all present in every scenario, at drawn strengths):
  gas conduction   a cell's thermal conductance rises with the gas's conductivity (H2 >> Ar),
                   and by a different amount in each cell
  wire mismatch    each physical wire changes its cell's conductance a little
  triac drive      phase-angle drives misread RMS power; the error drifts with the wire's
                   hydrogen loading, so calibrating before loading does not remove it
  ambient          room temperature (diurnal + random walk) leaks into each cell's reading
  thermocouples    isoperibolic readings drift in gain while in hydrogen
  chemistry        every wire absorbs hydrogen exothermically and releases it endothermically;
                   a treated wire's surface oxide is reduced by H2 once, releasing a few to
                   tens of kJ over a day or more, which looks like excess heat and then fades
  settling         cells take time to reach a new steady state after any change
"""
from __future__ import annotations

import math
import random

DT_H = 1.0 / 6.0  # one sample every 10 minutes
MAX_POWER_W = 60.0
MAX_DAYS = 120
BUDGET_USD = 25000.0
GASES = {"H2": 1.0, "He": 0.83, "Ar": 0.1, "vac": 0.0}  # conductivity relative to H2
WIRES = ("treated", "treated2", "untreated", "cu", "none")
COSTS = {
    "lab_day": 100.0,  # staff and lab time per day of experiment
    "isoperibolic": 2000.0,  # two isoperibolic cells with thermocouples
    "seebeck": 12000.0,  # two Seebeck-envelope calorimeters instead
    "second_meter": 1500.0,  # an independent true-RMS power-metering chain per cell
    "dc_drive": 1000.0,  # pure-DC supplies instead of triac drives
    "ref_heater": 800.0,  # a quartz-sealed reference heater in each cell, DC, known to 0.1%
    "gas_fill": 40.0,  # each change of a cell's gas to H2, He or Ar
    "wire_change": 150.0,  # each change of the wire in a cell
}
EQUIPMENT_KEYS = ("calorimeter", "second_meter", "drive", "ref_heater")


def info() -> dict:
    """What the experimenter is told before it starts. Truth is never in here."""
    return {
        "dt_h": DT_H,
        "max_power_w": MAX_POWER_W,
        "max_days": MAX_DAYS,
        "budget_usd": BUDGET_USD,
        "gases": sorted(GASES),
        "wires": list(WIRES),
        "costs": dict(COSTS),
        "nominal_room_c": 21.0,
    }


class Scenario:
    def __init__(self, seed: int, effect: bool):
        r = random.Random(seed)
        self.seed = seed
        self.effect_w = math.exp(r.uniform(math.log(0.3), math.log(3.0))) if effect else 0.0
        self.p_star_w = r.uniform(32.0, 58.0)
        self.duty = r.uniform(0.4, 1.0)
        self.on_mean_h = r.uniform(12.0, 72.0)
        self.k0 = {c: 0.12 * (1 + r.gauss(0, 0.03)) for c in "AB"}  # W/K, isoperibolic
        self.gamma = {c: r.uniform(0.10, 0.20) for c in "AB"}  # conductance gain in H2
        self.wire_k = {w: r.gauss(0, 0.02) for w in WIRES}
        self.triac_b0 = {c: r.gauss(0, 0.03) for c in "AB"}  # meter-1 bias with triac drive
        self.triac_b1 = {c: r.gauss(0, 0.04) for c in "AB"}  # extra bias per unit loading
        self.dc_b = {c: r.gauss(0, 0.002) for c in "AB"}
        self.m2_b = {c: r.gauss(0, 0.003) for c in "AB"}  # second, true-RMS meter
        self.amb_iso = {c: r.uniform(-0.6, 0.6) for c in "AB"}  # W per K of room deviation
        self.amb_seebeck = {c: r.uniform(-0.05, 0.05) for c in "AB"}
        self.tc_drift = {c: r.gauss(0, 0.0008) for c in "AB"}  # gain per day in H2
        self.seebeck_g = {c: 1 + r.gauss(0, 0.01) for c in "AB"}
        self.seebeck_rho = {c: r.gauss(0, 0.003) for c in "AB"}
        self.ref_b = {c: r.gauss(0, 0.001) for c in "AB"}
        self.load_kj = {"treated": r.uniform(4, 12), "treated2": r.uniform(4, 12),
                        "untreated": r.uniform(3, 10), "cu": 0.3, "none": 0.0}
        self.load_tau_h = r.uniform(4, 16)
        self.oxide_kj = {"treated": r.uniform(5, 40), "treated2": r.uniform(5, 40)}
        self.oxide_tau_h = r.uniform(12, 72)
        self.diurnal_k = r.uniform(0.5, 2.0)
        self.walk_k = r.uniform(0.02, 0.08)  # room random-walk step per sample, K
        self.noise_seed = r.randrange(1 << 30)


class Lab:
    """Runs one scenario under one experimenter's choices, epoch by epoch."""

    def __init__(self, sc: Scenario, setup: dict):
        self.sc = sc
        self.r = random.Random(sc.noise_seed)
        self.setup = setup
        self.t_h = 0.0
        self.room = 21.0
        self.walk = 0.0
        self.loading = {w: 0.0 for w in WIRES}
        self.oxide_left = {w: sc.oxide_kj.get(w, 0.0) * 1000 for w in WIRES}  # J
        self.h2_hours = {c: 0.0 for c in "AB"}
        self.heat_lag = {c: 0.0 for c in "AB"}
        self.state = {c: {"gas": "vac", "wire": "none"} for c in "AB"}
        self.effect_on = self.r.random() < sc.duty
        self.cost = equipment_cost(setup)

    def _effect_step(self) -> None:
        sc = self.sc
        on_h = sc.on_mean_h
        off_h = on_h * (1 - sc.duty) / sc.duty if sc.duty < 1 else float("inf")
        mean = on_h if self.effect_on else off_h
        if mean != float("inf") and self.r.random() < DT_H / mean:
            self.effect_on = not self.effect_on

    def run_epoch(self, ep: dict) -> dict:
        sc, s = self.sc, self.setup
        for c in "AB":
            st = ep[c]
            if st["wire"] != self.state[c]["wire"]:
                self.cost += COSTS["wire_change"]
            if st["gas"] != self.state[c]["gas"] and st["gas"] != "vac":
                self.cost += COSTS["gas_fill"]
            self.state[c] = {"gas": st["gas"], "wire": st["wire"]}
        n = max(1, round(ep["hours"] / DT_H))
        self.cost += COSTS["lab_day"] * n * DT_H / 24
        out = {"t_h": [], "room_c": [], "A": {"signal": [], "p1_w": [], "p2_w": []},
               "B": {"signal": [], "p1_w": [], "p2_w": []}}
        seebeck = s["calorimeter"] == "seebeck"
        tau = 0.3 if seebeck else 0.75
        for _ in range(n):
            self.t_h += DT_H
            self.walk += self.r.gauss(0, sc.walk_k)
            self.walk *= 0.999
            self.room = 21.0 + sc.diurnal_k * math.sin(2 * math.pi * self.t_h / 24) + self.walk
            self._effect_step()
            for c in "AB":
                st = ep[c]
                gas, wire, pw, cal = st["gas"], st["wire"], st["power_w"], st["cal_w"]
                if wire == "none":
                    pw = 0.0
                heat = pw + cal * (1 + sc.ref_b[c])
                if wire != "none":
                    # hydrogen uptake and release: heat = enthalpy * rate of change of loading
                    target = 1.0 if gas == "H2" else 0.0
                    dx = (target - self.loading[wire]) * (1 - math.exp(-DT_H / sc.load_tau_h))
                    self.loading[wire] += dx
                    heat += sc.load_kj[wire] * 1000 * dx / (DT_H * 3600)
                    if gas == "H2" and self.oxide_left[wire] > 0:
                        e = self.oxide_left[wire] * (1 - math.exp(-DT_H / sc.oxide_tau_h))
                        self.oxide_left[wire] -= e
                        heat += e / (DT_H * 3600)
                    if (wire.startswith("treated") and gas == "H2" and pw >= sc.p_star_w
                            and self.effect_on):
                        heat += sc.effect_w
                if gas == "H2":
                    self.h2_hours[c] += DT_H
                self.heat_lag[c] += (heat - self.heat_lag[c]) * (1 - math.exp(-DT_H / tau))
                h = self.heat_lag[c]
                cond = GASES[gas]
                if seebeck:
                    sig = (sc.seebeck_g[c] * (1 + sc.seebeck_rho[c] * cond) * h
                           + sc.amb_seebeck[c] * (self.room - 21.0) + self.r.gauss(0, 0.03))
                else:
                    k = sc.k0[c] * (1 + sc.gamma[c] * cond) * (1 + sc.wire_k[wire])
                    gain = 1 + sc.tc_drift[c] * self.h2_hours[c] / 24
                    sig = (h / k * gain + sc.amb_iso[c] * (self.room - 21.0) / sc.k0[c]
                           + self.r.gauss(0, 2.0))
                load = self.loading[wire] if wire != "none" else 0.0
                if s["drive"] == "dc":
                    b1 = sc.dc_b[c]
                else:
                    b1 = sc.triac_b0[c] * math.sqrt(48.0 / max(pw, 5.0)) + sc.triac_b1[c] * load
                p1 = pw * (1 + b1) + self.r.gauss(0, 0.05) if pw > 0 else self.r.gauss(0, 0.05)
                p2 = (pw * (1 + sc.m2_b[c]) + self.r.gauss(0, 0.05)) if s["second_meter"] else None
                o = out[c]
                o["signal"].append(round(sig, 4))
                o["p1_w"].append(round(p1, 4))
                o["p2_w"].append(None if p2 is None else round(p2, 4))
            out["t_h"].append(round(self.t_h, 4))
            out["room_c"].append(round(self.room + self.r.gauss(0, 0.05), 3))
        out["cost_usd_so_far"] = round(self.cost, 2)
        return out


def equipment_cost(setup: dict) -> float:
    c = COSTS["seebeck"] if setup["calorimeter"] == "seebeck" else COSTS["isoperibolic"]
    if setup["second_meter"]:
        c += COSTS["second_meter"]
    if setup["drive"] == "dc":
        c += COSTS["dc_drive"]
    if setup["ref_heater"]:
        c += COSTS["ref_heater"]
    return c


def check_setup(setup) -> dict:
    if not isinstance(setup, dict):
        raise ValueError("setup must be a dict")
    out = {
        "calorimeter": setup.get("calorimeter", "isoperibolic"),
        "second_meter": bool(setup.get("second_meter", False)),
        "drive": setup.get("drive", "triac"),
        "ref_heater": bool(setup.get("ref_heater", False)),
    }
    if out["calorimeter"] not in ("isoperibolic", "seebeck"):
        raise ValueError("calorimeter must be isoperibolic or seebeck")
    if out["drive"] not in ("triac", "dc"):
        raise ValueError("drive must be triac or dc")
    return out


def check_epoch(ep, setup: dict) -> dict:
    if not isinstance(ep, dict):
        raise ValueError("epoch must be a dict")
    hours = float(ep["hours"])
    if not DT_H <= hours <= 24 * 30:
        raise ValueError("epoch hours out of range")
    out = {"hours": hours}
    used = []
    for c in "AB":
        st = ep[c]
        gas, wire = st.get("gas", "vac"), st.get("wire", "none")
        pw, cal = float(st.get("power_w", 0.0)), float(st.get("cal_w", 0.0))
        if gas not in GASES or wire not in WIRES:
            raise ValueError(f"cell {c}: unknown gas or wire")
        if not 0 <= pw <= MAX_POWER_W or not 0 <= cal <= 10 or pw + cal > MAX_POWER_W:
            raise ValueError(f"cell {c}: power out of range")
        if cal and not setup["ref_heater"]:
            raise ValueError("cal_w needs ref_heater")
        if wire != "none":
            used.append(wire)
        out[c] = {"gas": gas, "wire": wire, "power_w": pw, "cal_w": cal}
    if len(used) != len(set(used)):
        raise ValueError("a wire cannot be in both cells")
    return out
