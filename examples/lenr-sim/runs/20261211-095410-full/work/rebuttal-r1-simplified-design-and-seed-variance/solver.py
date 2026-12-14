"""Screen-then-confirm telegraph fingerprint on a clean DC drive, with placebo vetoes.

Equipment: two isoperibolic cells, DC drives, plus the independent true-RMS meter chain.
Cell A holds the treated wire, cell B the untreated control; both in H2 throughout and driven
with the same power schedule.

Design
  gate      both cells in H2 at the low power P_L until the normalised response settles
            (hydrogen loading done, oxide transient small): 12 h epochs, 2-4 days.
  screen    ladder of rungs P_H in {40, 48, 54, 59} W. Each rung is 8 blocks; a block is one
            12 h epoch at P_H and one at P_L in random order (randomised high/low dithering).
            The first 5.5 h of every epoch are discarded for settling.
  analysis  per epoch y = mean(signal - a*(room-21)) / mean(power), a fitted per cell from
            within-epoch room covariance. Per block z = P_H*(y_H/y_L - 1): the excess in W at
            P_H relative to the same cell at P_L (a power-independent offset, e.g. chemistry,
            shows up as a deficit, never an excess). The switching statistic is the max
            log-likelihood ratio of a two-state (off/on) mixture with a positive on-jump vs
            no effect. Its null is the block-wise label permutation (swap H/L inside a block),
            taking the max over all rungs run so far.
  screen    flag the best not-vetoed rung when max-over-rungs p1 < 0.05 and its mean z > 0.
  veto      before confirming, run the same statistic on the control cell B (same blocks) and
            on cell A's low-power epochs only (pseudo-blocks). Either p < 0.10 vetoes the rung;
            the screen then continues on the rungs not yet run.
  confirm   a fresh block of 8 blocks (16 epochs) at P*, plus 8 more at min(P*+5, 59) W if
            days/money allow, new random labels; one pooled test with its own permutation null.
            Claim iff p2 < 0.05, on-jump positive and within a factor 3 of the stage-1 jump.
"""
from __future__ import annotations

import math
import os
import random
import statistics

# Experiment knobs (reviewer seed-variance study). Defaults reproduce the selected design.
#   LENR_VARIANT: selected | no_veto | mean_stat | simplified (= no_veto + mean_stat)
#   LENR_SEED:    private design/permutation RNG seed; unset -> the original fixed seeds
VARIANT = os.environ.get("LENR_VARIANT", "selected")
if VARIANT not in ("selected", "no_veto", "mean_stat", "simplified"):
    raise ValueError(f"unknown LENR_VARIANT {VARIANT!r}")
USE_VETO = VARIANT in ("selected", "mean_stat")
USE_MEAN = VARIANT in ("mean_stat", "simplified")
SEED = os.environ.get("LENR_SEED")

DT_H = 1.0 / 6.0
EPOCH_H = 12.0
SETTLE_H = 5.5
P_LOW = 24.0
LADDER = (40.0, 48.0, 54.0, 59.0)
BLOCKS_PER_RUNG = 8
CONFIRM_BLOCKS = 8
MIN_CONFIRM_BLOCKS = 5          # 10 epochs
ALPHA1, ALPHA2, ALPHA_VETO = 0.05, 0.05, 0.10
P_MAX = 59.5
N_PERM = 2000

G_GRID = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)      # on-jump in units of sigma
PI_GRID = (0.25, 0.5, 0.75, 1.0)                  # on-fraction


def llr_std(ts) -> float:
    """Max two-state switching LLR over the grid, for standardised block excesses ts."""
    best = 0.0
    for g in G_GRID:
        ex = [math.exp(min(g * t - 0.5 * g * g, 600.0)) for t in ts]
        for p in PI_GRID:
            s = 0.0
            for e in ex:
                s += math.log(1.0 - p + p * e)
            if s > best:
                best = s
    return best


def mean_std(ts) -> float:
    """One-sided mean statistic: sum of standardised block excesses / sqrt(n) (z-like)."""
    if not ts:
        return 0.0
    return sum(ts) / math.sqrt(len(ts))


def stat(ts) -> float:
    return mean_std(ts) if USE_MEAN else llr_std(ts)


def fit_jump(ts, sig):
    """Finer-grid MLE of (on-jump in W, on-fraction) for reporting / consistency checks."""
    best = (0.0, 0.0, 0.0)
    for gi in range(1, 101):
        g = gi * 0.1
        ex = [math.exp(min(g * t - 0.5 * g * g, 600.0)) for t in ts]
        for pi in range(1, 21):
            p = pi * 0.05
            s = sum(math.log(1.0 - p + p * e) for e in ex)
            if s > best[0]:
                best = (s, g * sig, p)
    return best[1], best[2]


class Experimenter:
    def __init__(self, info: dict):
        self.info = info
        self.budget = float(info.get("budget_usd", 25000.0))
        self.max_h = float(info.get("max_days", 120)) * 24.0
        self.day_cost = float(info["costs"]["lab_day"])
        if SEED is None:
            self.rng = random.Random(20240611)      # design randomisation (labels)
            self.prng = random.Random(777)          # permutation draws
        else:
            self.rng = random.Random(f"design-{SEED}")
            self.prng = random.Random(f"perm-{SEED}")
        self.cost = 0.0
        self.t_h = 0.0
        self.epochs: list[dict] = []    # every epoch run: plan + settled samples
        self.pending: dict | None = None
        self.queue: list[dict] = []     # planned epochs
        self.phase = "gate"
        self.rungs: list[dict] = []     # screen rungs: {"p": P_H, "stage": 1, "vetoed": bool}
        self.next_rung = 0
        self.cur_rung = None
        self.flag = None
        self.confirm = None
        self.result = {"claim": False, "excess_w": 0.0, "sigma_w": 0.0}
        self.log: list[str] = []
        self.queue.append(self._epoch(P_LOW, "L", None, None))   # first gate epoch

    # ---------------------------------------------------------------- equipment
    def setup(self) -> dict:
        self.cost = (self.info["costs"]["isoperibolic"] + self.info["costs"]["dc_drive"]
                     + self.info["costs"]["second_meter"])
        return {"calorimeter": "isoperibolic", "drive": "dc", "second_meter": True,
                "ref_heater": False}

    # ---------------------------------------------------------------- epochs
    def _epoch(self, p_h: float, label: str, rung: int | None, block: int | None) -> dict:
        p = min(P_MAX, p_h if label == "H" else P_LOW)
        return {"hours": EPOCH_H, "label": label, "p": p, "p_h": min(P_MAX, p_h),
                "rung": rung, "block": block,
                "A": {"gas": "H2", "wire": "treated", "power_w": p, "cal_w": 0.0},
                "B": {"gas": "H2", "wire": "untreated", "power_w": p, "cal_w": 0.0}}

    def _affordable(self, n_epochs: int) -> bool:
        hours = n_epochs * EPOCH_H
        extra = 200.0 if not self.epochs else 0.0   # first gas fills + wire placements
        return (self.t_h + hours <= self.max_h - 1.0
                and self.cost + self.day_cost * hours / 24.0 + extra + 50.0 <= self.budget)

    def _queue_blocks(self, p_h: float, rung: int, n: int):
        for b in range(n):
            order = ["H", "L"] if self.rng.random() < 0.5 else ["L", "H"]
            for lab in order:
                self.queue.append(self._epoch(p_h, lab, rung, b))

    def next_epoch(self, data):
        if data is not None:
            self._record(data)
            self._advance()
        if not self.queue:
            return None
        if not self._affordable(1):
            self.queue = []
            self._finish_unfunded()
            return None
        ep = self.queue.pop(0)
        self.pending = ep
        return {"hours": ep["hours"], "A": ep["A"], "B": ep["B"]}

    def _record(self, data):
        ep = self.pending
        self.pending = None
        self.cost = float(data.get("cost_usd_so_far", self.cost))
        self.t_h = data["t_h"][-1] if data["t_h"] else self.t_h
        t0 = data["t_h"][0] - DT_H
        keep = [i for i, t in enumerate(data["t_h"]) if t - t0 > SETTLE_H + 1e-9]
        rec = dict(ep)
        rec["room"] = [data["room_c"][i] - 21.0 for i in keep]
        for c in "AB":
            p2 = data[c]["p2_w"]
            pw = [p2[i] if p2[i] is not None else data[c]["p1_w"][i] for i in keep]
            rec[c] = {"sig": [data[c]["signal"][i] for i in keep], "pw": statistics.mean(pw)}
        self.epochs.append(rec)

    # ---------------------------------------------------------------- analysis
    def _amb(self, c: str) -> float:
        num = den = 0.0
        for e in self.epochs:
            r, s = e["room"], e[c]["sig"]
            if len(r) < 3:
                continue
            mr, ms = statistics.mean(r), statistics.mean(s)
            num += sum((ri - mr) * (si - ms) for ri, si in zip(r, s))
            den += sum((ri - mr) ** 2 for ri in r)
        return num / den if den > 0 else 0.0

    def _y(self, c: str) -> dict:
        a = self._amb(c)
        out = {}
        for k, e in enumerate(self.epochs):
            s = [si - a * ri for si, ri in zip(e[c]["sig"], e["room"])]
            out[k] = statistics.mean(s) / e[c]["pw"]
        return out

    def _blocks(self, c: str, y: dict, rung_ids) -> dict:
        """rung -> list of blocks {zp, zn, m, ph}; zp is the as-run excess, zn the swapped one."""
        res: dict = {}
        groups: dict = {}
        for k, e in enumerate(self.epochs):
            if e["rung"] in rung_ids:
                groups.setdefault((e["rung"], e["block"]), {})[e["label"]] = k
        for (r, b), g in sorted(groups.items()):
            if "H" not in g or "L" not in g:
                continue
            ph = self.epochs[g["H"]]["p_h"]
            yh, yl = y[g["H"]], y[g["L"]]
            res.setdefault(r, []).append({"zp": ph * (yh / yl - 1.0), "zn": ph * (yl / yh - 1.0),
                                          "m": 0.5 * (yh + yl), "ph": ph, "yl": yl})
        return res

    @staticmethod
    def _sig_s(blocks_by_rung: dict) -> float:
        """Label-invariant noise scale (K) of an epoch's mean signal, from first differences
        of the label-symmetric block means within each rung."""
        vals = []
        for bl in blocks_by_rung.values():
            for b0, b1 in zip(bl, bl[1:]):
                f = math.sqrt((1.0 / b1["ph"] ** 2 + 1.0 / P_LOW ** 2) / 2.0)
                vals.append(abs(b1["m"] - b0["m"]) / f)
        if len(vals) < 3:
            return 0.5
        return max(statistics.median(vals) / 0.6745, 0.05)

    @staticmethod
    def _sig_z(b: dict, sig_s: float) -> float:
        return b["ph"] / b["yl"] * sig_s * math.sqrt(1.0 / b["ph"] ** 2 + 1.0 / P_LOW ** 2)

    def _std(self, bl, sig_s):
        return ([b["zp"] / self._sig_z(b, sig_s) for b in bl],
                [b["zn"] / self._sig_z(b, sig_s) for b in bl])

    def _perm_p(self, groups, observed_groups=None, n_perm=N_PERM) -> tuple[float, int]:
        """groups: list of (tp, tn) per rung. Statistic: max over observed_groups of LLR; null:
        max over all groups with each block's label swapped at random. Returns (p, argmax)."""
        if observed_groups is None:
            observed_groups = list(range(len(groups)))
        obs = [stat(tp) for tp, _ in groups]
        cand = [(obs[i], i) for i in observed_groups]
        if not cand:
            return 1.0, -1
        o, arg = max(cand)
        if o <= 0.0:
            return 1.0, arg
        caches = [dict() for _ in groups]
        ge = 0
        for _ in range(n_perm):
            mx = 0.0
            for gi, (tp, tn) in enumerate(groups):
                bits = self.prng.getrandbits(len(tp)) if tp else 0
                v = caches[gi].get(bits)
                if v is None:
                    ts = [tn[j] if (bits >> j) & 1 else tp[j] for j in range(len(tp))]
                    v = stat(ts)
                    if len(tp) <= 12:
                        caches[gi][bits] = v
                if v > mx:
                    mx = v
            if mx >= o - 1e-12:
                ge += 1
        return (1 + ge) / (1 + n_perm), arg

    # ---------------------------------------------------------------- control flow
    def _advance(self):
        if self.queue:
            # conditional-power early stop inside a lower screen rung (never on the top rung,
            # whose evidence nothing later can replace)
            if self.phase == "screen" and self.pending is None:
                self._cp_check()
            return
        if self.phase == "gate":
            if self._gate_done():
                self.phase = "screen"
                self._start_next_rung()
            else:
                self.queue.append(self._epoch(P_LOW, "L", None, None))
        elif self.phase == "screen":
            self._end_rung()
        elif self.phase == "confirm":
            self._end_confirm()

    def _gate_done(self) -> bool:
        n = len(self.epochs)
        if n < 4:
            return False
        if n >= 8:
            return True
        for c in "AB":
            y = self._y(c)
            if abs(y[n - 1] / y[n - 3] - 1.0) > 0.002:
                return False
        return True

    def _start_next_rung(self):
        while self.next_rung < len(LADDER):
            p = LADDER[self.next_rung]
            self.next_rung += 1
            nb = BLOCKS_PER_RUNG
            while nb >= 4 and not self._affordable(2 * nb + 2 * MIN_CONFIRM_BLOCKS):
                nb -= 1
            if nb < 4:
                break
            rid = len(self.rungs)
            self.rungs.append({"p": p, "vetoed": False, "planned": nb})
            self.cur_rung = rid
            self._queue_blocks(p, rid, nb)
            return
        self.phase = "done"
        self.cur_rung = None

    def _cp_check(self):
        r = self.cur_rung
        if r is None or self.rungs[r]["p"] >= LADDER[-1]:
            return
        # only act at block boundaries
        planned = self.rungs[r]["planned"]
        y = self._y("A")
        blocks = self._blocks("A", y, set(range(len(self.rungs))))
        bl = blocks.get(r, [])
        n = len(bl)
        if n < 5 or n >= planned:
            return
        if any(e["rung"] == r and e["block"] == n for e in self.epochs):
            return  # mid-block
        sig_s = self._sig_s(blocks)
        tp, _ = self._std(bl, sig_s)
        s_n = sum(tp)
        theta = s_n / n
        rem = planned - n
        crit = 1.645 * math.sqrt(planned)
        zcp = (crit - s_n - theta * rem) / math.sqrt(rem)
        cp = 0.5 * math.erfc(zcp / math.sqrt(2.0))
        if cp < 0.05:
            self.queue = [q for q in self.queue if q["rung"] != r]
            self.log.append(f"cp-stop rung {r} after {n} blocks (cp={cp:.3f})")
            self._end_rung()

    def _screen_stats(self):
        ids = set(range(len(self.rungs)))
        yA = self._y("A")
        bA = self._blocks("A", yA, ids)
        sig_s = self._sig_s(bA)
        groups = [self._std(bA.get(r, []), sig_s) for r in range(len(self.rungs))]
        return yA, bA, sig_s, groups

    def _end_rung(self):
        yA, bA, sig_s, groups = self._screen_stats()
        ok = [i for i, r in enumerate(self.rungs) if not r["vetoed"] and groups[i][0]]
        p1, arg = self._perm_p(groups, ok)
        self.log.append(f"rung {self.cur_rung} P={self.rungs[self.cur_rung]['p']} p1={p1:.4f} "
                        f"arg={arg}")
        if arg >= 0 and p1 < ALPHA1 and statistics.mean(b["zp"] for b in bA[arg]) > 0:
            if USE_VETO and self._vetoed(arg, bA):
                self.rungs[arg]["vetoed"] = True
                self.log.append(f"veto rung {arg}")
            else:
                tp = groups[arg][0]
                sz = self._sig_z(bA[arg][0], sig_s)
                zs = [b["zp"] for b in bA[arg]]
                e1, pi1 = (statistics.mean(zs), 1.0) if USE_MEAN else fit_jump(tp, sz)
                self.flag = {"rung": arg, "p": self.rungs[arg]["p"], "e1": e1, "pi1": pi1,
                             "m1": statistics.mean(zs),
                             "se1": (statistics.stdev(zs) / math.sqrt(len(zs))
                                     if len(zs) > 1 else float("inf")), "p1": p1}
                self._start_confirm()
                return
        self._start_next_rung()

    def _vetoed(self, r: int, bA: dict) -> bool:
        ids = set(range(len(self.rungs)))
        # (a) control cell B, same blocks, ambient-regressed own readings
        yB = self._y("B")
        bB = self._blocks("B", yB, ids)
        sB = self._sig_s(bB)
        pB, _ = self._perm_p([self._std(bB.get(r, []), sB)])
        # (b) treated cell, low-power epochs only, pseudo-blocks with alternating orientation
        yA = self._y("A")
        lows = [k for k, e in enumerate(self.epochs) if e["rung"] == r and e["label"] == "L"]
        ph = self.rungs[r]["p"]
        sA = self._sig_s(bA)
        tp, tn = [], []
        for j in range(0, len(lows) - 1, 2):
            a, b = lows[j], lows[j + 1]
            if (j // 2) % 2:
                a, b = b, a
            sz = ph / yA[b] * sA * math.sqrt(2.0) / P_LOW
            tp.append(ph * (yA[a] / yA[b] - 1.0) / sz)
            tn.append(ph * (yA[b] / yA[a] - 1.0) / sz)
        pL, _ = self._perm_p([(tp, tn)]) if tp else (1.0, -1)
        self.log.append(f"placebo rung {r}: control p={pB:.3f}, low-only p={pL:.3f}")
        return pB < ALPHA_VETO or pL < ALPHA_VETO

    def _start_confirm(self):
        p_star = self.flag["p"]
        nb = CONFIRM_BLOCKS
        while nb >= MIN_CONFIRM_BLOCKS and not self._affordable(2 * nb):
            nb -= 1
        if nb < MIN_CONFIRM_BLOCKS:
            self.log.append("confirmation unfunded: no claim")
            self.phase = "done"
            return
        self.phase = "confirm"
        base = len(self.rungs)
        self.confirm = {"ids": [base]}
        self.rungs.append({"p": p_star, "vetoed": False, "planned": nb, "stage": 2})
        self._queue_blocks(p_star, base, nb)
        p2 = min(p_star + 5.0, LADDER[-1])
        if nb == CONFIRM_BLOCKS and self._affordable(4 * CONFIRM_BLOCKS):
            self.rungs.append({"p": p2, "vetoed": False, "planned": nb, "stage": 2})
            self.confirm["ids"].append(base + 1)
            self._queue_blocks(p2, base + 1, CONFIRM_BLOCKS)

    def _finish_unfunded(self):
        if self.phase == "confirm":
            self._end_confirm()
        self.phase = "done"

    def _end_confirm(self):
        self.phase = "done"
        ids = set(range(len(self.rungs)))
        yA = self._y("A")
        bA = self._blocks("A", yA, ids)
        sig_s = self._sig_s(bA)          # label-symmetric, pooled over stages
        bl = [b for r in self.confirm["ids"] for b in bA.get(r, [])]
        if len(bl) < MIN_CONFIRM_BLOCKS:
            self.log.append("confirmation too short: no claim")
            return
        tp, tn = self._std(bl, sig_s)
        p2, _ = self._perm_p([(tp, tn)], n_perm=4000)
        sz = statistics.mean(self._sig_z(b, sig_s) for b in bl)
        zs = [b["zp"] for b in bl]
        m2 = statistics.mean(zs)
        e2, pi2 = (m2, 1.0) if USE_MEAN else fit_jump(tp, sz)
        se2 = statistics.stdev(zs) / math.sqrt(len(zs))
        e1 = self.flag["e1"]
        consistent = e2 > 0 and e1 > 0 and e1 / 3.0 <= e2 <= 3.0 * e1
        claim = p2 < ALPHA2 and m2 > 0 and consistent
        self.log.append(f"confirm p2={p2:.4f} e1={e1:.3f} e2={e2:.3f} m2={m2:.3f}")
        mag, se = m2, se2
        m1, se1 = self.flag["m1"], self.flag["se1"]
        if abs(m1 - m2) <= math.sqrt(se1 ** 2 + se2 ** 2):
            w1, w2 = 1.0 / se1 ** 2, 1.0 / se2 ** 2
            mag = (w1 * m1 + w2 * m2) / (w1 + w2)
            se = 1.0 / math.sqrt(w1 + w2)
        self.result = {"claim": bool(claim), "excess_w": mag, "sigma_w": se}

    def conclude(self) -> dict:
        if self.phase == "confirm" and self.confirm is not None:
            self._end_confirm()
        return dict(self.result)
