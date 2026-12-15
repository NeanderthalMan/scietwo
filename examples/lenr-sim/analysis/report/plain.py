"""Plain-language front part of LENR-workpackage-analysis.pdf.

Writes plain.html and fig_claims.svg next to this file. build.sh renders it with
headless Chrome and puts it in front of the technical report (technical.pdf, the
report as merged in PR #11, unchanged).

Every number here is a rounding of one in the technical part; do not add new ones.
"""
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#1f2328", "#5b636e", "#d9dde3"


def chart() -> None:
    # Benchmark, 24 effect + 24 null scenarios (technical part, §2 and Figure 2).
    methods = ["MFMP's usual method", "The AI-designed method"]
    real = [18 / 24, 20 / 24]
    nothing = [13 / 24, 0 / 24]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"})
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    w, xs = 0.36, [0, 1.1]
    for i, x in enumerate(xs):
        for dx, v, c in ((-w / 2, real[i], BLUE), (w / 2, nothing[i], ORANGE)):
            ax.bar(x + dx, v, w * 0.92, color=c)
            ax.text(x + dx, v + 0.02, f"{round(v * 100)}%", ha="center", va="bottom",
                    color=INK, fontsize=11, fontweight="bold")
    ax.set_xticks(xs, methods, color=INK, fontsize=10.5)
    ax.set_ylim(0, 1.0)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"], color=MUTED)
    ax.set_ylabel("how often it said “real”", color=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0)
    ax.bar(0, 0, color=BLUE, label="when a real effect was hidden in the run")
    ax.bar(0, 0, color=ORANGE, label="when nothing was there")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=2, frameon=False, fontsize=9.5,
              labelcolor=INK, handlelength=1.2)
    fig.tight_layout()
    fig.savefig(HERE / "fig_claims.svg")


HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>The LENR workpackage, in plain language</title>
<style>
@page { size: letter; margin: 0.8in 0.85in 0.8in 0.85in;
  @bottom-right { content: "Plain-language summary · " counter(page) " / " counter(pages);
    font: 8.5pt 'DejaVu Sans', sans-serif; color: #5b636e; } }
body { font: 10.5pt/1.5 'DejaVu Serif', Georgia, serif; color: #1f2328; background: #fff; margin: 0; }
h1 { font: 700 21pt/1.2 'DejaVu Sans', sans-serif; margin: 0 0 4pt; }
h2 { font: 700 12.5pt/1.3 'DejaVu Sans', sans-serif; margin: 12pt 0 3pt; break-after: avoid; }
.sub { font: 9.5pt 'DejaVu Sans', sans-serif; color: #5b636e; margin-bottom: 14pt; }
p { margin: 0 0 8pt; }
.box { border-left: 3pt solid #257de0; background: #f2f6fb; padding: 8pt 12pt; margin: 10pt 0; }
.warn { border-left-color: #f47230; background: #fdf4ef; }
figure { margin: 10pt 0; break-inside: avoid; }
figure img { width: 88%; display: block; margin: 0 auto; }
figcaption { font: 9pt/1.4 'DejaVu Sans', sans-serif; color: #5b636e; }
.part2 { break-before: page; padding-top: 0.6in; }
.part2 h1 { font-size: 24pt; }
dl { margin: 0 0 8pt; } dt { font-weight: 700; font-family: 'DejaVu Sans', sans-serif; font-size: 10pt; }
dd { margin: 0 0 5pt 0; }
table.gl { border-collapse: collapse; width: 100%; font-size: 10pt; margin-top: 6pt; }
table.gl td { padding: 5pt 8pt 5pt 0; border-top: 0.5pt solid #d9dde3; vertical-align: top; }
table.gl td:first-child { font: 700 9.5pt 'DejaVu Sans', sans-serif; white-space: nowrap; width: 1%; }
</style></head><body>

<h1>The LENR workpackage, in plain language</h1>
<div class="sub">Part 1 of 2 · a summary for non-specialists · 14 December 2026 ·
Part 2 is the full technical analysis, unchanged</div>

<div class="box"><b>In one sentence:</b> inside a computer-simulated lab, an experiment designed by
AI was far better than the volunteers' usual method at not being fooled by measurement errors.
This says nothing about whether cold fusion is real.</div>

<h2>1. The background</h2>
<p>The Martin Fleischmann Memorial Project (MFMP) is a volunteer group that tests claims of
“cold fusion”, also called LENR (low-energy nuclear reactions). The claim they test is simple: a
special metal wire, heated in hydrogen gas, gives off a little more heat than the electricity put
into it.</p>
<p>The trouble is the size of that “little”. Their best results show a few percent of extra heat.
The ordinary errors in their measurements are also a few percent. So nobody can tell whether the
extra heat is real or just the instruments being slightly off.</p>

<h2>2. The first report: a list of ideas</h2>
<p>We first asked the AI research pipeline (scietwo, our rebuild of the ScientistTwo system) to
study MFMP's work. It listed 15 weaknesses in how their experiments are done, and proposed 8
better experiments. That is the companion report on the seeds run. Those were only ideas: none of
them could be tested, because testing them means doing real lab work.</p>

<h2>3. A fake lab, so the ideas could be tested</h2>
<p>So we built a <b>fake lab</b>: a small computer program that imitates MFMP's equipment. In each
of 48 simulated experiments, the program secretly decides whether there is a real extra-heat effect
or none at all (24 of each). Then it adds all the usual sources of error that critics have raised
against MFMP: meters that read a few percent wrong, room temperature that drifts, thermometers that
drift, chemical reactions in the wire that give off heat for a while, and so on.</p>
<p>An AI-designed “experimenter” sees only what the instruments read, never the secret. At the end
it must say “real” or “nothing”. It earns points for catching real effects, and loses five times as
much for <b>crying wolf</b>, that is, saying “real” when nothing was there. That penalty is
deliberate: the whole problem with cold fusion is claims that do not hold up.</p>

<h2>4. MFMP's usual method, in the fake lab</h2>
<p>We first ran a copy of MFMP's own method in the fake lab. It said “real” in 75% of the runs where
there was an effect, and in 54% of the runs where there was nothing at all. In other words, it
says “real” about as readily when nothing is there as when something is. It barely beats guessing.
Giving it better electronics did not help.</p>
<p>The false alarms came mostly from the power meters and the thermometers drifting, made worse by
picking the best-looking five days out of a month of data.</p>

<figure><img src="fig_claims.svg" alt="Bar chart. MFMP's usual method said real in 75% of runs with an effect and 54% of runs with nothing. The AI-designed method said real in 83% and 0%.">
<figcaption>How often each method said “real”, over the 48 simulated experiments (24 with a hidden
effect, 24 with nothing). A good method has a tall blue bar and no orange bar.</figcaption></figure>

<h2>5. What the AI came up with</h2>
<p>The pipeline proposed, built, tested and improved several designs. The winner does three simple
things:</p>
<dl>
<dt>Compare the wire with itself, not with another wire.</dt>
<dd>It runs the same wire at a high power and at a low power, in a random order decided by a coin
flip. Errors that affect both settings the same way cancel out. MFMP instead compared the treated
wire with a separate “control” wire, and the two wires are never quite alike.</dd>
<dt>Repeat the test fresh before claiming anything.</dt>
<dd>A first test only raises a flag. The method then runs a second, independent test, with a new
random order, and claims “real” only if both agree.</dd>
<dt>Use clean, well-measured electricity.</dt>
<dd>Steady direct current and a separate accurate meter. This is necessary, but does not help on
its own.</dd>
</dl>
<p>Result: it caught 20 of the 24 real effects and never cried wolf (the chart above). On 1,000
new simulated experiments with nothing there, it cried wolf only 6 times. It would cost about
$8,000 in equipment and a month per experiment. The whole AI run cost about $21.</p>

<h2>6. Two cautions</h2>
<p>This report does not just repeat the pipeline's results. We checked them, and found two things
that change how they should be read.</p>
<div class="box warn"><b>Caution A: one score was a single roll of the dice.</b> One of the
earlier ideas uses random numbers taken from the computer's clock, so its score changes every time
it is run. The pipeline scored it once. Run 20 times, it does almost as well as the winner on
average. So the real gain from the pipeline's improvement step was mainly that the winner
<i>never</i> cries wolf, while the earlier idea sometimes does. It was not that the winner catches
more effects.</div>
<div class="box warn"><b>Caution B: the winner relies on a hint it was given.</b> The notes given
to every AI said that the effect never appears at low power. The winning design uses low power as
its “nothing happening here” reference. When we hid effects that <i>do</i> switch on at low power,
the winner missed most of them: it caught about a third instead of almost nine in ten. But it
still never cried wolf: it fails safe. A real experiment cannot assume that hint, so it would need
a different kind of reference.</div>

<h2>7. The bottom line</h2>
<p>In a fake lab that contains the errors critics raise against MFMP, a smarter experimental design
clearly beats MFMP's current practice, mainly because it is not fooled. Its advantage depends partly
on a hint about the effect that a real lab would not have.</p>
<p><b>None of this says whether cold fusion is real.</b> In the fake lab, the effect is just a
setting in the program. The work shows how to test the claim more convincingly, not what the
answer is.</p>

<div class="part2"><h1>Part 2 · Technical analysis</h1>
<p class="sub" style="font-size:10.5pt">The full report for reviewers follows, unchanged. It has its own
page numbers (1 / 10 to 10 / 10). Every number in Part 1 is a rounding of one in Part 2: point 4 is
its §2, point 5 its §3 and Figure 2, and the two cautions are its Findings A and B (§5).</p>
<h2>A few words Part 2 uses</h2>
<table class="gl">
<tr><td>effect / null scenario</td><td>One simulated experiment with a hidden real effect / with nothing there.</td></tr>
<tr><td>power</td><td>In Part 2 this usually means the share of real effects a method catches, not watts.</td></tr>
<tr><td>false-positive rate (FPR)</td><td>The share of “nothing” runs in which the method cried wolf.</td></tr>
<tr><td>decisive_score</td><td>The points system: power minus five times the false-positive rate. 1 is perfect; below 0 is worse than never claiming anything. MFMP's method scores −2.21, the AI design 0.83.</td></tr>
<tr><td>trigger (p*)</td><td>The power level, in watts, above which the hidden effect can switch on. Caution B is about it.</td></tr>
<tr><td>dithering</td><td>Switching one wire between high and low power in a random order (point 5).</td></tr>
<tr><td>held-out confirmation</td><td>The second, fresh test that must agree before a claim (point 5).</td></tr>
<tr><td>placebo veto</td><td>An extra check on the untreated wire; removing it turned out to help.</td></tr>
<tr><td>ablation</td><td>Removing one part of a design to see how much that part mattered.</td></tr>
<tr><td>seed / seeds run</td><td>The pipeline's first ideas, and the earlier run that produced the 15 weaknesses and 8 ideas.</td></tr>
<tr><td>α (alpha), σ, LLR</td><td>Statistical thresholds and test quantities. Part 1 needs none of them.</td></tr>
</table></div>

</body></html>
"""

if __name__ == "__main__":
    chart()
    (HERE / "plain.html").write_text(HTML)
