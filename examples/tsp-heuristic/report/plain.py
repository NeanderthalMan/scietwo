"""Plain-language summary of the TSP seeds example: examples/tsp-heuristic/TSP-plain-summary.pdf.

Writes plain.html and fig_tours.svg next to this file; build.sh renders them with headless
Chrome. Every claim about the run comes from runs/20261208-175857-seeds/ (README.md,
artifacts/limitations.json, artifacts/seed_ideas.json) or from examples/tsp-heuristic.yaml.
Do not add numbers that are not in those files.

The figure is the baseline's own tour (solver.py) on the first uniform and first clustered
instance of the full benchmark (bench.py's generators and seeds). It is an illustration of
what the baseline does, not a result of the run.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bench  # noqa: E402
import solver  # noqa: E402

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#1f2328", "#5b636e", "#d9dde3"


def chart() -> None:
    n = 200
    cases = [
        ("Cities spread evenly", bench.uniform(n, 2000 + 37 * n)),
        ("Cities in clumps", bench.clustered(n, 5000 + 37 * n)),
    ]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none"})
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.45))
    for ax, (title, pts) in zip(axes, cases):
        tour = solver.solve(pts, 1.0)
        xs = [pts[i][0] for i in tour]
        ys = [pts[i][1] for i in tour]
        ax.plot(xs, ys, color=BLUE, linewidth=0.9)
        # The edge back home, from the last city to city 0.
        ax.plot([xs[-1], xs[0]], [ys[-1], ys[0]], color=ORANGE, linewidth=1.8)
        ax.scatter(xs, ys, s=5, color=INK, zorder=3)
        ax.scatter([xs[0]], [ys[0]], s=40, color=ORANGE, zorder=4, edgecolor="white")
        ax.set_title(title, color=INK, fontsize=10.5)
        ax.set_xlim(-0.02, 1.02)
        ax.set_ylim(-0.02, 1.02)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color(GRID)
    fig.tight_layout()
    fig.savefig(HERE / "fig_tours.svg")


HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>The TSP example, in plain language</title>
<style>
@page { size: letter; margin: 0.8in 0.85in 0.8in 0.85in;
  @bottom-right { content: "The TSP example, in plain language · " counter(page) " / " counter(pages);
    font: 8.5pt 'DejaVu Sans', sans-serif; color: #5b636e; } }
body { font: 10.5pt/1.5 'DejaVu Serif', Georgia, serif; color: #1f2328; background: #fff; margin: 0; }
h1 { font: 700 21pt/1.2 'DejaVu Sans', sans-serif; margin: 0 0 4pt; }
h2 { font: 700 12.5pt/1.3 'DejaVu Sans', sans-serif; margin: 12pt 0 3pt; break-after: avoid; }
.sub { font: 9.5pt 'DejaVu Sans', sans-serif; color: #5b636e; margin-bottom: 14pt; }
p { margin: 0 0 8pt; }
.box { border-left: 3pt solid #257de0; background: #f2f6fb; padding: 8pt 12pt; margin: 10pt 0; }
.warn { border-left-color: #f47230; background: #fdf4ef; }
figure { margin: 10pt 0; break-inside: avoid; }
figure img { width: 92%; display: block; margin: 0 auto; }
figcaption { font: 9pt/1.4 'DejaVu Sans', sans-serif; color: #5b636e; }
ol { margin: 0 0 8pt; padding-left: 18pt; } li { margin: 0 0 5pt; }
table.t { border-collapse: collapse; width: 100%; font-size: 10pt; margin: 6pt 0 10pt; }
table.t td, table.t th { padding: 5pt 8pt 5pt 0; border-top: 0.5pt solid #d9dde3; vertical-align: top;
  text-align: left; }
table.t th { font: 700 9pt 'DejaVu Sans', sans-serif; color: #5b636e; border-top: none; }
table.t td.n { font: 700 10pt 'DejaVu Sans', sans-serif; white-space: nowrap; width: 1%; text-align: center; }
table.gl td:first-child { font: 700 9.5pt 'DejaVu Sans', sans-serif; white-space: nowrap; width: 1%; }
</style></head><body>

<h1>The TSP example, in plain language</h1>
<div class="sub">A summary for non-specialists of the seeds run in
examples/tsp-heuristic/runs/20261208-175857-seeds · 14 December 2026</div>

<div class="box"><b>In one sentence:</b> we gave the AI research pipeline a puzzle whose good
answers are already in the textbooks, to check that it finds those answers and that it admits
they are not new. It did both.</div>

<h2>1. The puzzle: the travelling salesman</h2>
<p>A salesman has to visit a list of cities, each one once, and come back home. In what order
should he go so that the whole trip is as short as possible? This is the <b>travelling-salesman
problem</b>, or TSP. It is easy to state and very hard to solve perfectly: with a few hundred
cities there are far more possible orders than any computer could ever check one by one. So in
practice people use <b>heuristics</b>, meaning shortcuts that find a good trip quickly without
proving it is the best.</p>
<p>The TSP has been studied for about seventy years. The good shortcuts are well known and are
taught in university courses. That is exactly why we use it here.</p>

<h2>2. What the test asks</h2>
<p>The test program places 200 to 1,000 “cities” as dots in a square. Sometimes the dots are
spread evenly; sometimes they sit in a handful of clumps. A program must return a round trip
through all the dots within <b>1 second</b> of computer time, written in plain Python with no
add-on libraries and no ready-made solvers.</p>
<p>The test itself measures every trip, so nobody has to trust the program's own word. The
<b>score</b> is the length of the trip, scaled so that small and large maps can be compared.
<b>Lower is better.</b> A program that breaks the rules or runs out of time gets a heavy penalty.</p>

<h2>3. The starting program, and why it is weak</h2>
<p>The starting program uses the most obvious rule there is: <b>always go to the nearest city you
have not visited yet</b>. It is quick and it sounds sensible, but it walks into trouble. Near the
end, the only cities left are the ones it skipped, scattered far apart, and the final leg home can
cut right across the map. It also never goes back to fix anything, and it stops after a few
thousandths of a second, leaving almost all of its 1 second unused.</p>

<figure><img src="fig_tours.svg" alt="Two maps of 200 dots each, joined by the trip the starting program builds. The trip has many criss-crossing lines and a long orange line back to the start.">
<figcaption>The starting program's own trip on two of the test's 200-city maps. The orange dot is
where it starts and the orange line is the final leg home. Every place where the blue line crosses
itself is wasted distance: a trip that crosses itself can always be made shorter by uncrossing
it.</figcaption></figure>

<p>Its score is 0.704 averaged over the whole test (0.944 on the even maps and 0.464 on the clumpy
ones; clumpy maps score lower simply because their dots are closer together, so the two numbers
cannot be compared with each other).</p>

<h2>4. What the AI said was wrong</h2>
<p>The pipeline's first step reads the problem and the starting program and lists what is wrong
with it. A second AI check then has to accept each item. Seven were accepted:</p>
<ol>
<li><b>It never improves its trip.</b> It hands in the first trip it builds, criss-crossings and
all. The AI estimated these trips are about a quarter longer than the best possible, and that
simple fixing-up steps would close most of that gap.</li>
<li><b>It wastes its time.</b> It uses a few thousandths of its 1 second. The rest could be spent
improving the trip.</li>
<li><b>It always starts at the same city.</b> Where you start changes how good a nearest-city trip
is, and only one start is ever tried.</li>
<li><b>It looks at every city every time.</b> To find the nearest city it checks all of them.
That is fine for building one trip, but far too slow for repeated fixing-up in plain Python
unless each city keeps a short list of its neighbours.</li>
<li><b>It jumps badly between clumps.</b> On clumpy maps it leaves stragglers behind and makes
several long jumps between clumps, where a good trip visits each clump about once.</li>
<li><b>It never watches the clock.</b> As soon as a program does real work, it must check the
time so it can stop and hand in its best trip before the deadline.</li>
<li><b>The quick test and the full test disagree.</b> The quick check uses only even maps, so it
says almost nothing about clumpy ones, and the main score mixes two kinds of map whose numbers are
on different scales. New ideas should be judged on each kind separately too.</li>
</ol>
<p>Anyone who has studied the TSP would write much the same list. That is the first thing this
example checks.</p>

<h2>5. What the AI proposed</h2>
<p>The pipeline then proposed eight ideas. A separate AI critic scored each one for
<b>novelty</b>, from 1 (already well known) to 10 (genuinely new), and named the published work
closest to it.</p>
<table class="t">
<tr><th>Novelty</th><th>The idea, in plain words</th><th>Already published by</th></tr>
<tr><td class="n">3</td><td>Build a few good trips from different starts, keep the legs they all
agree on, and shake up only the legs where they disagree.</td><td>Whitley and others (2009–2018);
Zhang &amp; Looks (2005)</td></tr>
<tr><td class="n">3</td><td>Repeatedly tear out a short stretch of the trip and put those cities back
in the best places, sometimes accepting a slightly worse trip to avoid getting stuck.</td>
<td>Christiaens &amp; Vanden Berghe (2020); Schrimpf and others (2000)</td></tr>
<tr><td class="n">3</td><td>Glue short legs together into fixed chunks, solve the smaller puzzle of
arranging the chunks, then unglue and polish; repeat.</td><td>Walshaw (2002, 2004)</td></tr>
<tr><td class="n">3</td><td>Use an exact method that, in one sweep, finds the best trip among all
those where each city moves only a few places in the order.</td><td>Balas &amp; Simonetti (2001)</td></tr>
<tr><td class="n">3</td><td>When stuck, add an imaginary toll to the worst leg of the trip so the
search is pushed to try something else.</td><td>Voudouris &amp; Tsang (1999)</td></tr>
<tr><td class="n">3</td><td>Solve a blurred version of the map first, where each clump looks like a
single point, then sharpen the map step by step.</td><td>Gu &amp; Huang (1994); Codenotti and
others (1996)</td></tr>
<tr><td class="n">2</td><td>Start from a better first trip, uncross and tidy it, then spend the rest
of the second on small random shake-ups, keeping any that help.</td><td>Johnson &amp; McGeoch (1997);
Bentley (1992)</td></tr>
<tr><td class="n">2</td><td>Give each city a smarter short list of neighbours, including some in other
clumps, and use it to try three-leg rearrangements.</td><td>Helsgaun (2000/2009), the LKH
program</td></tr>
</table>
<p>Every idea comes down to the same two fixes the limitations point at: <b>improve the trip
after building it, and use the whole second to do so</b>. They differ in how they avoid getting
stuck.</p>

<h2>6. Why the low novelty scores are the right answer</h2>
<p>Every idea scored 2 or 3 out of 10. That looks like a poor result, but here it is the result we
wanted. This puzzle was chosen because its answers are known: the fixes are in the textbooks,
and the critic should say so. It did, and for each idea it named the standard published work the
idea repeats.</p>
<div class="box warn"><b>Think of it as a test with a known answer.</b> If the critic had called
any of these ideas a breakthrough, that would have been a warning sign: it would mean it could be
fooled into rating old ideas as new. A low score here is evidence the critic can be trusted when
it gives a <i>high</i> score on a problem where the answers are not already known.</div>
<p>The critic also said, more than once, that most of the gain would come from the two basic fixes
rather than from each idea's twist. That too is the honest answer.</p>

<h2>7. What this example is, and is not</h2>
<p>This run used only the pipeline's <b>first stage</b> (“seeds”), which lists problems and
proposes ideas. It made 18 calls to the AI model. <b>No code was written and nothing was
measured</b>: none of the eight ideas has been built or tested, so this document makes no claim
about how much shorter any of them would make the trips.</p>
<p>Its purpose is to let a person judge that first stage <b>by eye</b>. Because the right answers
are known, you can read the seven limitations and eight ideas and see for yourself whether they
are sensible, and whether the novelty scores are honest. Our reading: they are.</p>

<h2>A few words, defined</h2>
<table class="t gl">
<tr><td>heuristic</td><td>A shortcut that finds a good answer quickly without proving it is the best.</td></tr>
<tr><td>baseline</td><td>The starting program everything else is compared against.</td></tr>
<tr><td>limitation</td><td>Something the pipeline found wrong with the baseline.</td></tr>
<tr><td>seed idea</td><td>A first proposal for doing better, before anything is built.</td></tr>
<tr><td>novelty</td><td>How new an idea is, scored 1 to 10 by a separate AI critic.</td></tr>
<tr><td>2-opt, Or-opt, Lin–Kernighan</td><td>Classic ways to improve a trip: uncross two legs, move a
short run of cities elsewhere, or a cleverer mix of such moves. The run's files use these names.</td></tr>
</table>

</body></html>
"""

if __name__ == "__main__":
    chart()
    (HERE / "plain.html").write_text(HTML)
