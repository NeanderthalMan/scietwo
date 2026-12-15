"""Charts for the LENR workpackage analysis PDF. Static SVG (print), light palette from the dataviz
reference instance: slot 1 blue, slot 2 orange; neutrals for de-emphasis."""
import json, glob, statistics as st, math, os
import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")            # committed re-scoring data (see ../../README.md)
RUN = os.path.normpath(os.path.join(HERE, "../../../runs/20261211-095410-full"))
OUT = os.path.join(HERE, "out")              # gitignored build output
FIG = os.path.join(OUT, "fig"); os.makedirs(FIG, exist_ok=True)
BLUE, ORANGE, GRAY, LIGHTGRAY = "#257de0", "#f47230", "#9c9c9c", "#d9d9d9"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.family": "Helvetica Neue", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.edgecolor": GRID, "axes.linewidth": 0.6,
    "xtick.major.size": 0, "ytick.major.size": 0, "svg.fonttype": "none",
    "svg.hashsalt": "lenr-workpackage",  # stable element ids, so rebuilds diff cleanly
})

def clean(ax, grid="x"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.grid(axis=grid, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)

def save(fig, name):
    fig.savefig(os.path.join(FIG, name + ".svg"), bbox_inches="tight", transparent=True, metadata={"Date": None})
    plt.close(fig)

def load(n):
    return json.load(open(os.path.join(DATA, f"bench_{n}.json")))

def score(rows):
    e = [r for r in rows if r["effect"]]; n = [r for r in rows if not r["effect"]]
    p = sum(r["claim"] and r["visible"] for r in e) / len(e); f = sum(r["claim"] for r in n) / len(n)
    return p, f, p - 5 * f

# ---- Fig 1: score ladder ------------------------------------------------------------------
tele = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(DATA, "tele", "run*.json")))]
tele_scores = [score(t)[2] for t in tele]
rows = [
    ("MFMP baseline (as published practice)", -2.208, "base"),
    ("Baseline + DC drive + true-RMS meter", -2.250, "base"),
    ("Selected, but triac + single meter", -1.042, "abl"),
    ("Selected, no dithering (plain A−B)", -0.875, "abl"),
    ("Selected, no held-out confirmation", 0.042, "abl"),
    ("Isothermal servo (seed idea)", 0.458, "idea"),
    ("Gas-chopped lock-in (seed idea)", 0.625, "idea"),
    ("Telegraph fingerprint (seed idea, recorded draw)", 0.667, "idea"),
    ("Selected (screen-then-confirm + veto)", 0.833, "sel"),
    ("Selected, mean statistic", 0.875, "abl"),
    ("Selected, no placebo veto", 0.958, "abl"),
]
fig, ax = plt.subplots(figsize=(6.6, 3.5))
cols = {"base": GRAY, "abl": LIGHTGRAY, "idea": LIGHTGRAY, "sel": BLUE}
for i, (lab, v, k) in enumerate(rows):
    ax.barh(i, v, height=0.62, color=cols[k], zorder=2)
    ax.text(v + (0.05 if v >= 0 else -0.05), i, f"{v:+.2f}".replace("-", "−"), va="center",
            ha="left" if v >= 0 else "right", fontsize=7.5, color=INK)
ax.set_yticks(range(len(rows)), [r[0] for r in rows])
for t, (_, _, k) in zip(ax.get_yticklabels(), rows):
    if k == "sel": t.set_color(INK); t.set_fontweight("bold")
ax.axvline(0, color=INK2, linewidth=0.8, zorder=3)
ax.set_xlim(-2.9, 1.35)
ax.set_xlabel("decisive_score on the 48-scenario benchmark  (power − 5 × false-positive rate)")
clean(ax)
save(fig, "fig1_ladder")

# ---- Fig 2: estimate vs truth --------------------------------------------------------------
B, T = load("baseline"), load("idea-screen-then-confirm-telegraph-fingerprin")
fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.9), sharey=True)
for ax, R, col, title in ((axs[0], B, ORANGE, "MFMP baseline"), (axs[1], T, BLUE, "Selected method")):
    for r in R:
        x = r["effect_w"] * r["duty"]
        y = r["excess_w"]
        y = max(min(y, 8.2), -8.2)
        if r["claim"]:
            ax.scatter(x, y, s=22, color=col, edgecolor="white", linewidth=0.8, zorder=3)
        else:
            ax.scatter(x, y, s=22, facecolor="white", edgecolor=col, linewidth=1.0, zorder=3)
    ax.plot([0, 2.2], [0, 2.2], color=INK2, linewidth=0.8, zorder=2)
    ax.text(2.15, 2.45, "estimate = truth", fontsize=7, color=INK2, ha="right")
    ax.axhline(0, color=GRID, linewidth=0.8)
    ax.set_title(title, fontsize=9, color=INK, loc="left")
    ax.set_xlabel("true mean excess power, W  (0 = null scenario)")
    clean(ax, grid="y")
    ax.set_xlim(-0.15, 2.25)
axs[0].set_ylabel("reported excess, W")
axs[0].set_ylim(-8.6, 8.6)
from matplotlib.lines import Line2D
h = [Line2D([], [], marker="o", linestyle="", markerfacecolor=INK2, markeredgecolor=INK2, markersize=5, label="claimed an effect"),
     Line2D([], [], marker="o", linestyle="", markerfacecolor="white", markeredgecolor=INK2, markersize=5, label="no claim")]
axs[1].legend(handles=h, frameon=False, loc="lower right", fontsize=7.5)
save(fig, "fig2_truth")

# ---- Fig 3: fresh-scenario power by trigger threshold and duty -----------------------------
C = json.load(open(os.path.join(RUN, "work", "rebuttal-r1-large-null-calibration", "calib_results.json")))
fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.4), sharey=True)
for ax, key, lab, names in ((axs[0], "by_p_star_w", "trigger threshold p*, W", ["32–40", "40–48", "48–54", "54–59"]),
                            (axs[1], "by_duty", "duty cycle of the effect", ["0.40–0.55", "0.55–0.70", "0.70–0.85", "0.85–1.0"])):
    rows = [(n, d) for n, d in zip(names, [v for v in C["configs"]["selected"]["effects"][key].values() if v["n"]])]
    nv = [v for v in C["configs"]["no_veto"]["effects"][key].values() if v["n"]]
    for i, ((n, d), dn) in enumerate(zip(rows, nv)):
        for off, dd, col in ((-0.17, d, BLUE), (0.17, dn, ORANGE)):
            lo, hi = dd["ci95"]
            ax.plot([i + off, i + off], [lo, hi], color=col, linewidth=1.2, zorder=2)
            ax.scatter(i + off, dd["rate"], s=26, color=col, edgecolor="white", linewidth=0.8, zorder=3)
    ax.set_xticks(range(len(rows)), [n for n, _ in rows])
    ax.set_xlabel(lab)
    ax.set_ylim(0.5, 1.0)
    clean(ax, grid="y")
axs[0].set_ylabel("power (95% CI)")
h = [Line2D([], [], marker="o", color=BLUE, markersize=5, label="selected (with veto)"),
     Line2D([], [], marker="o", color=ORANGE, markersize=5, label="no veto")]
axs[1].legend(handles=h, frameon=False, loc="lower right", fontsize=7.5)
save(fig, "fig3_breakdown")

# ---- Fig 4: telegraph seed solver over 20 draws ---------------------------------------------
fig, ax = plt.subplots(figsize=(6.6, 1.5))
vals = sorted(tele_scores)
from collections import Counter
cnt = Counter(round(v, 3) for v in vals)
for v, k in cnt.items():
    for j in range(k):
        ax.scatter(v, j * 0.32, s=30, color=LIGHTGRAY if True else BLUE, edgecolor=GRAY, linewidth=0.6, zorder=3)
ax.axvline(0.667, color=ORANGE, linewidth=1.2); ax.text(0.660, max(cnt.values()) * 0.32 + 0.1, "recorded draw 0.667", color=INK, fontsize=7.5, ha="right")
ax.axvline(0.833, color=BLUE, linewidth=1.2); ax.text(0.826, max(cnt.values()) * 0.32 + 0.1, "selected method 0.833", color=INK, fontsize=7.5, ha="right")
ax.set_yticks([]); ax.set_ylim(-0.3, max(cnt.values()) * 0.32 + 0.5)
ax.set_xlabel("decisive_score of the telegraph seed solver, 20 independent draws (one dot each)")
clean(ax)
save(fig, "fig4_tele")

# ---- Fig 5: low-threshold stress test -------------------------------------------------------
names = [("baseline", "MFMP baseline"), ("idea-screen-then-confirm-telegraph-fingerprin", "Selected"),
         ("ablation-r1-no-placebo-veto", "Selected, no veto"), ("idea-gas-chopped-lock-in-calorimetry-randomiz-2", "Gas-chopped lock-in"),
         ("idea-isothermal-power-compensation-servo-calo", "Isothermal servo")]
stress = {}
for n, lab in names:
    a = json.load(open(os.path.join(DATA, "stress", f"lowp_ctrl_{n}.json")))
    b = json.load(open(os.path.join(DATA, "stress", f"lowp_{n}.json")))
    stress[lab] = (score(a + [])[0] if False else sum(r["claim"] and r["visible"] for r in a) / len(a),
                   sum(r["claim"] and r["visible"] for r in b) / len(b))
fig, ax = plt.subplots(figsize=(6.6, 2.4))
for i, (lab, (p0, p1)) in enumerate(stress.items()):
    ax.bar(i - 0.19, p0, width=0.36, color=BLUE, zorder=2)
    ax.bar(i + 0.19, p1, width=0.36, color=ORANGE, zorder=2)
    ax.text(i - 0.19, p0 + 0.02, f"{p0:.2f}", ha="center", fontsize=7)
    ax.text(i + 0.19, p1 + 0.02, f"{p1:.2f}", ha="center", fontsize=7)
ax.set_xticks(range(len(stress)), [l.replace(", ", ",\n").replace(" lock-in", "\nlock-in").replace(" servo", "\nservo") for l in stress])
ax.set_ylim(0, 1.08); ax.set_ylabel("power on 200 effect scenarios")
h = [plt.Rectangle((0, 0), 1, 1, color=BLUE, label="trigger 32–58 W (as benchmarked)"),
     plt.Rectangle((0, 0), 1, 1, color=ORANGE, label="trigger redrawn from 10–32 W (below the documented range)")]
ax.legend(handles=h, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.2), ncol=2, fontsize=7.5)
clean(ax, grid="y")
save(fig, "fig5_stress")

json.dump({"tele": tele_scores, "stress": stress}, open(os.path.join(OUT, "derived.json"), "w"), indent=1)
print(json.dumps({"tele": sorted(tele_scores), "stress": stress}, indent=1))
