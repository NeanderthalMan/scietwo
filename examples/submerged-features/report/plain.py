"""Plain-language PDF of the Submerged Feature Assessment Protocol, Salmedina Shoal
(examples/submerged-features/protocol.md).

Writes out/plain.html and out/fig_sealevel.svg. build.sh renders it with headless Chrome.
Part 1 is a plain-language account; Part 2 is protocol.md itself, converted here word for
word, so the PDF can never drift from the protocol it summarises.

Every number in Part 1 is one stated in protocol.md; do not add new ones. Part 1 was
rewritten for draft 2 of the protocol and has to be reread whenever the protocol changes. The sea-level
figure is a sketch drawn through the protocol's own figures (Lambeck et al. 2014 as quoted
there), not a plot of data.
"""
import html
import re
from pathlib import Path

import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
PROTOCOL = HERE.parent / "protocol.md"
BLUE, ORANGE, INK, MUTED, GRID, SEA = "#257de0", "#f47230", "#1f2328", "#5b636e", "#d9dde3", "#cfe2f7"


def sea_level_sketch() -> None:
    # Anchors, all from protocol.md "Sea level, stated once": ~15 m per 1,000 years from
    # 11.4 to 8.2 ka; 50-60 m below present at 11 ka; passes -20 m at 9-8.5 ka; near
    # today's level by ~7-6 ka.
    ka = np.array([12.0, 11.4, 11.0, 8.75, 8.2, 7.0, 6.0, 0.0])
    m = np.array([-68, -61, -55, -21, -13, -3, -0.6, 0.0])
    xs = np.linspace(12, 0, 400)
    ys = np.interp(-xs, -ka, m)
    ys = np.convolve(np.pad(ys, 12, mode="edge"), np.ones(25) / 25, mode="valid")  # smooth corners

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "svg.fonttype": "path",
                         "svg.hashsalt": "salmedina"})
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    ax.fill_between(xs, ys, -75, color=SEA, linewidth=0)
    ax.plot(xs, ys, color=BLUE, linewidth=2)
    ax.axhline(-20, color=ORANGE, linewidth=1.2, linestyle="--")
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.text(11.9, -17, "the deep version\nof the features (−20 m)", color=ORANGE, fontsize=8.5, va="bottom")
    ax.text(11.9, 2, "today's sea level (the low-tide version of the features)", color=INK, fontsize=8.5)
    ax.annotate("11,000 years ago: the sea was\n50–60 m lower. Both versions\nof the features were dry land.",
                xy=(11.0, -55), xytext=(9.6, -66), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
    ax.annotate("about 9,000–8,500 years ago:\nthe sea reaches 20 m down",
                xy=(8.75, -21), xytext=(7.4, -52), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
    ax.annotate("about 7,000–6,000 years ago:\nthe sea is near today's level",
                xy=(6.5, -1.5), xytext=(4.4, -44), fontsize=8.5, color=INK,
                arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.8))
    ax.set_xlim(12, 0)
    ax.set_ylim(-75, 8)
    ax.set_xticks([12, 10, 8, 6, 4, 2, 0], ["12,000", "10,000", "8,000", "6,000", "4,000", "2,000", "now"],
                  color=MUTED)
    ax.set_xlabel("years ago", color=MUTED)
    ax.set_yticks([0, -20, -40, -60], ["0 m", "−20 m", "−40 m", "−60 m"], color=MUTED)
    ax.set_ylabel("sea level, compared with today", color=MUTED)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(OUT / "fig_sealevel.svg", metadata={"Date": None})
    plt.close(fig)


# --- protocol.md -> HTML, for the subset of Markdown it uses ----------------------------------

def _inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    # Links are relative repo paths, meaningless in a PDF: keep the text, show the target.
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: m.group(1)
               if m.group(2).startswith("#") or m.group(1).strip("/") == m.group(2).strip("/")
               else f'{m.group(1)} <span class="path">({m.group(2)})</span>', s)
    return s


def md_to_html(md: str) -> str:
    """Numbered items become paragraphs that keep their number; bullets and tables indented
    under them are rendered after them, in order, so no word is dropped or moved."""
    out, para, items = [], [], []
    lines = md.splitlines()

    def flush():
        if para:
            out.append(f"<p>{_inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{_inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    i = 0
    while i < len(lines):
        ln = lines[i]
        body = ln.lstrip()
        if not body:
            flush()
        elif ln.startswith("#"):
            flush()
            level = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{level + 1}>{_inline(ln[level:].strip())}</h{level + 1}>")
        elif body.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, rest = rows[0], [r for r in rows[1:] if not set("".join(r)) <= set("-: ")]
            t = "<table class='pt'><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head)
            t += "</tr></thead><tbody>"
            t += "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in rest)
            out.append(t + "</tbody></table>")
            continue
        elif body.startswith("- "):
            if para:
                out.append(f"<p>{_inline(' '.join(para))}</p>")
                para.clear()
            items.append(body[2:].strip())
        elif re.match(r"\d+\. ", ln):
            flush()
            para.append(body)
        elif ln.startswith("  ") and items:
            items[-1] += " " + body
        else:
            para.append(body)
        i += 1
    flush()
    return "\n".join(out)


CSS = """
@page { size: letter; margin: 0.8in 0.85in 0.8in 0.85in;
  @bottom-right { content: counter(page) " / " counter(pages);
    font: 8.5pt 'DejaVu Sans', Helvetica, sans-serif; color: #5b636e; } }
body { font: 10.2pt/1.45 'DejaVu Serif', Georgia, serif; color: #1f2328; background: #fff; margin: 0; }
h1 { font: 700 21pt/1.2 'DejaVu Sans', Helvetica, sans-serif; margin: 0 0 4pt; }
h2 { font: 700 12.5pt/1.3 'DejaVu Sans', Helvetica, sans-serif; margin: 13pt 0 3pt; break-after: avoid; }
h3 { font: 700 10.5pt/1.3 'DejaVu Sans', Helvetica, sans-serif; margin: 9pt 0 2pt; break-after: avoid; }
.sub { font: 9.5pt 'DejaVu Sans', Helvetica, sans-serif; color: #5b636e; margin-bottom: 14pt; }
p { margin: 0 0 8pt; }
.box { border-left: 3pt solid #257de0; background: #f2f6fb; padding: 8pt 12pt; margin: 10pt 0; break-inside: avoid; }
.warn { border-left-color: #f47230; background: #fdf4ef; }
figure { margin: 10pt 0; break-inside: avoid; }
figure img { width: 94%; display: block; margin: 0 auto; }
figcaption { font: 9pt/1.4 'DejaVu Sans', Helvetica, sans-serif; color: #5b636e; }
dl { margin: 0 0 8pt; } dt { font: 700 10pt 'DejaVu Sans', Helvetica, sans-serif; }
dd { margin: 0 0 6pt 0; }
.steps { display: flex; gap: 5pt; margin: 8pt 0 12pt; font: 8.5pt/1.3 'DejaVu Sans', Helvetica, sans-serif; }
.steps div { flex: 1; border: 0.8pt solid #d9dde3; border-radius: 4pt; padding: 5pt 6pt; }
.steps b { display: block; font-size: 9.5pt; margin-bottom: 2pt; }
.steps .desk { border-color: #257de0; background: #f2f6fb; }
.steps .field { border-color: #f47230; background: #fdf4ef; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; break-inside: auto; }
tr { break-inside: avoid; }
table.v td, table.v th { font-size: 9.5pt; padding: 4pt 7pt 4pt 0; border-top: 0.5pt solid #d9dde3;
  vertical-align: top; text-align: left; }
table.v th { font: 700 9pt 'DejaVu Sans', Helvetica, sans-serif; color: #5b636e; border-top: none; }
.yes { color: #1a7f37; font-weight: 700; } .no { color: #b35900; font-weight: 700; }
.part2 { break-before: page; }
.part2 h1 { font-size: 24pt; }
table.gl td { padding: 4pt 8pt 4pt 0; border-top: 0.5pt solid #d9dde3; vertical-align: top; font-size: 9.5pt; }
table.gl td:first-child { font: 700 9pt 'DejaVu Sans', Helvetica, sans-serif; width: 24%; }
.proto { margin-top: 18pt; font-size: 9.5pt; line-height: 1.45; }
.proto h2 { font-size: 17pt; }
.proto h3 { font-size: 12pt; margin-top: 14pt; }
.proto h4 { font: 700 10pt 'DejaVu Sans', Helvetica, sans-serif; margin: 9pt 0 2pt; break-after: avoid; }
table.pt th, table.pt td { font-size: 8.5pt; line-height: 1.35; padding: 3pt 6pt 3pt 0;
  border-top: 0.5pt solid #d9dde3; vertical-align: top; text-align: left; }
table.pt th { font: 700 8.5pt 'DejaVu Sans', Helvetica, sans-serif; color: #5b636e; border-top: none; }
.path { font: 8pt 'DejaVu Sans Mono', Menlo, monospace; color: #5b636e; }
ul { margin: 0 0 8pt; padding-left: 16pt; } li { margin-bottom: 3pt; }
code { font: 8.5pt 'DejaVu Sans Mono', Menlo, monospace; }
"""

PART1 = """
<h1>The Submerged Feature Assessment Protocol, applied to the Salmedina Shoal, in plain language</h1>
<div class="sub">Part 1 of 2 · a summary for non-specialists · protocol draft 2, 15 December 2026 ·
Part 2 is the protocol itself, word for word</div>

<div class="box"><b>In one sentence:</b> this is a set of rules, to be agreed with the person making
the claim <i>before</i> anyone looks at the evidence, that says exactly what result would support the
claim, what would count against it, and when the honest answer is “we can't tell”. It is a draft.
Nothing at the site has been measured yet.</div>

<p><b>About the name.</b> The <i>Submerged Feature Assessment Protocol</i> is the general method: it
could be used on any claim of man-made structures under the sea. This document applies it to one
case, the stone features reported on the Salmedina Shoal off Cádiz. We say “features”, not “walls”
or “ruins”, because whether people built them is one of the things being tested.</p>

<h2>1. The claim</h2>
<p>In a documentary called <i>Atlantica</i>, Michael Donnellan reports stone “walls” laid out in rings
on the Salmedina Shoal, a shallow reef off Cádiz in southern Spain. He says one wall is damaged and
two have been knocked out of place. They are presented as possibly more than 11,000 years old, and
linked to Plato's story of Atlantis.</p>
<p>All we know of it comes from press reports. No scientific paper or independent survey exists. The
reports don't even agree on where it is: about 20 m under water, or uncovered at low tide; on the
Salmedina Shoal, or “two miles off Cádiz”.</p>

<h2>2. Why a “protocol”, and why agree it first</h2>
<p>Claims like this usually end in a shouting match. Sceptics say “it's natural rock”; the claimant
says “you looked in the wrong place” or “you used the wrong test”. Neither side can win, because the
rules were never agreed.</p>
<p>This protocol fixes that the way you would settle a bet: <b>agree the rules before the game</b>.
For each test it writes down, in advance, three outcomes: the result that favours the claim, the
result that counts against it, and the result that means “undetermined”. Then both sides sign. One
rule protects the claimant throughout: <b>“undetermined” never counts against the claim.</b> The
aim is a test the claim can actually win.</p>

<h2>3. One thing that is easy to get wrong: the sea was much lower</h2>
<p>A natural first thought is “if the features are under 20 m of water, they can't have been built on
land”. That is backwards. At the end of the last Ice Age a great deal of water was locked up in ice,
and the sea was far lower than today. It then rose fast, about 15 m every thousand years.</p>
<figure><img src="fig_sealevel.svg" alt="Sketch of sea level rising from about 55 m below today's level 11,000 years ago, through 20 m below about 9,000 to 8,500 years ago, to near today's level about 7,000 to 6,000 years ago.">
<figcaption>A sketch of how the sea rose, drawn through the figures quoted in the protocol (from
Lambeck et al. 2014). It ignores local up-and-down movement of the land at Cádiz.</figcaption></figure>
<p>So features now 20 m down would have stood on dry land 11,000 years ago and been flooded around
9,000–8,500 years ago. Features uncovered at low tide would have stayed dry until the sea came close to
today's level, and have been battered by surf ever since. <b>How deep the features are tells you nothing
about how old they are</b>, either way.</p>

<h2>4. What the tests can decide, and what they can't</h2>
<p>This is said first, so that nobody signs expecting more.</p>
<ul>
<li><b>They can show the features are natural rock, or a known historic structure.</b> Those are the
answers the evidence reaches most easily.</li>
<li><b>They can show the features were built before the sea covered the site.</b> That alone would be a
major discovery.</li>
<li><b>They will rarely be able to show “more than 11,000 years”.</b> Most ways of dating a stone on
the seabed start their clock when the sea arrived, which was later than that. Only one method here
can reach back further, and nobody has yet shown that it works at this site. So for features that
really are that old, the likeliest answer is “built before the sea came; exact age undetermined”.
That is not a defeat for the claim.</li>
</ul>
<p>“It's Atlantis” is really four claims. Each gets its own answer, feature by feature, and one failing
doesn't sink the others.</p>
<table class="v">
<tr><th style="width:9%"></th><th style="width:44%">The question</th><th>Can the protocol answer it?</th></tr>
<tr><td><b>P1</b></td><td>Were the features made by people?</td><td><span class="yes">Yes</span>: natural, a historic structure, or built before the sea came.</td></tr>
<tr><td><b>P2</b></td><td>Was the layout set up more than 11,000 years ago?</td><td>It can be ruled out. It can be confirmed only by the one dating method that reaches that far, if that method proves usable.</td></tr>
<tr><td><b>P3</b></td><td>Were the damaged and displaced stones moved by something violent?</td><td>Partly: which storms or waves were strong enough, and whether the stones lie where a collapse or a wave would leave them.</td></tr>
<tr><td><b>P4</b></td><td>Is it Plato's Atlantis?</td><td><span class="no">No.</span> No physical test can decide that, so it is set aside, not scored.</td></tr>
</table>

<h2>5. The plan, step by step</h2>
<div class="steps">
<div class="desk"><b>Step 0</b>Lock everything down before looking</div>
<div class="desk"><b>Step 1a</b>Old aerial photos</div>
<div class="desk"><b>Step 1b</b>Could the stones have survived the waves?</div>
<div class="desk"><b>Step 1c</b>Seabed maps and the rock beneath</div>
<div class="field"><b>Step 2</b>Divers: what the stones are and what they stand on</div>
<div class="field"><b>Step 3</b>Digging and dating</div>
</div>
<p>The blue steps are done at a desk, from records and existing pictures, and are capped at about
US$13,000 in total. The orange steps need divers and official permits, and have no cost estimate
yet.</p>
<p><b>No single test decides anything.</b> Each step produces findings, for or against. The verdict
comes only at the end, from a rule that weighs all of them together (point 12). The matter can
still end early, at Step 1, when two different kinds of evidence agree: for example, when harbour
records name a breakwater at that exact spot, and the old photos show nothing there before it was
built.</p>

<h2>6. Step 0: lock everything down before looking</h2>
<p>Before any analysis, the claimant hands over, in one sealed package:</p>
<dl>
<dt>Exactly where the features are</dt>
<dd>Satellite-positioning coordinates for each feature's ends and corners, and its outline drawn on the
current official aerial photo.</dd>
<dt>How deep they are</dt>
<dd>Measured against a fixed tide reference, with the date and time. If both the “20 m” and the
“low tide” versions are meant, they are treated as two separate sites.</dd>
<dt>A numbered list of the stones</dt>
<dd>Each marked “in place”, “damaged” or “displaced”. Only stones on the list get tested, so nobody
can pick and choose afterwards.</dd>
<dt>A digital fingerprint of all the footage</dt>
<dd>A code that proves later that no video or photo was swapped or edited, even footage that isn't
released now.</dd>
<dt>Signatures</dt>
<dd>Both sides sign the decision tables, unchanged or with changes both agree to.</dd>
</dl>
<p>The package is time-stamped, so nobody can quietly change it after seeing the results.</p>
<p><b>Fairness rules.</b> Two analysts do every test without seeing each other's work, and they must
agree well enough for the result to count. The claimant may choose one of them and watch every
step. A referee both sides accept holds the package, rules on any departure from the agreed plan,
and keeps a public log of every one. Who pays for each step is declared, and payment never depends
on the result. All data, code and results are published, whatever they show. The one exception is
the exact position of the features, which goes to the heritage authority: if the site turns out to be
real, it must not be exposed to looters.</p>
<p><b>If the claimant won't take part,</b> the tests still run, on every location named in the press
reports. The result is then recorded as “undetermined: not located by the claimant”, <i>never</i> as
“disproved”. But a later “you looked in the wrong place” can't cancel a result for any place the
published accounts named.</p>

<h2>7. Step 1a: look back through old photos (spending cap US$3,000)</h2>
<p><b>The idea.</b> Spain has national aerial photos going back to 1945–46 and 1956–57 (whether they
cover the shoal is still to be checked), and modern ones every two or three years since 2004. Old
sea charts and records of fish traps and harbour works are checked too. If a feature is missing from
old photos that <i>could</i> have shown it, then it is newer than those photos, or it has moved, or
it was under sand at the time.</p>
<p><b>Three safeguards.</b></p>
<dl>
<dt>Could the photo see it at all?</dt>
<dd>Murky water, high tide or a poor camera can hide anything. So the test first checks known
structures of known age in the same photos: old stone fish traps (<i>corrales de pesca</i>) at Rota
and Chipiona, dated breakwaters, the base of the navigation beacon on the shoal. From those it works
out the chance that each photo would show a feature of that size under that much water. A photo taken
at high tide isn't thrown away; it simply counts for little.</dd>
<dt>Is the analyst seeing what they expect to see?</dt>
<dd>The analyst gets the photos in random order with the dates hidden. The claimed outlines are
mixed with decoy outlines drawn where nothing exists, so we learn how often a “feature” is seen that
isn't there.</dd>
<dt>Was it just under sand?</dt>
<dd>Sand covers and uncovers things on a shoal, sometimes for years. How often, and for how long,
is measured on the known structures.</dd>
</dl>
<table class="v">
<tr><th style="width:46%">If the photos show…</th><th>…the finding is</th></tr>
<tr><td>a pattern of absences at least <b>100 times</b> more likely for a feature built after a given photo than for one that was always there, or a feature that has <b>shifted</b> between photos</td><td><span class="no">Counts against</span> “older than 11,000 years” for that feature: it is newer than the photo, or it moves.</td></tr>
<tr><td>the feature <b>present and unchanged</b> in every good photo, back to the earliest</td><td><span class="yes">Keeps the claim alive.</span> The feature is older than the oldest photo. That only rules out a modern origin: it can't tell Roman from Ice Age.</td></tr>
<tr><td>the feature's outline <b>matching</b> a recorded fish trap, beacon or harbour work</td><td>Made by people, but <b>recently</b>, naming the record.</td></tr>
<tr><td>no photo able to see that deep</td><td><b>Undetermined.</b> Passed on to Step 1c and to dating.</td></tr>
</table>
<p><b>Why 100 to 1?</b> In a computer trial, the first draft's looser rule wrongly counted against
2.5–10.7% of features that really were old. The stricter rule does so for 0.5–1.8%. The price is that
it catches only 4–14% of structures built between the 1957 flight and the 1970s, because two photos
from before they existed are not enough. Those have to be caught by the records or by later steps.
Whether to keep 100 to 1 or go back to 20 to 1 is still to be decided.</p>
<p><b>What we expect, said in advance:</b> at 20 m in the cloudy water off Cádiz, photos probably
won't see the bottom, so this step will likely end “undetermined” for the deep version. It is the
low-tide version that old photos can really test.</p>

<h2>8. Step 1b: could the stones have survived the waves? (spending cap US$8,000)</h2>
<p><b>The idea.</b> A feature of loose stones sitting on the seabed gets knocked about by strong water.
If a layout really is 11,000 years old, it must have survived everything the sea threw at it since.
So the test measures each listed stone, works out how fast the water must flow to move it, and
compares that with three things the features would have lived through:</p>
<dl>
<dt>The surf zone, as the sea rose past them</dt>
<dd>Every feature on this shelf sat in the breaking waves for a while as the sea came up.</dd>
<dt>The great tsunami of 1755</dt>
<dd>The tsunami from the 1755 earthquake struck the Bay of Cádiz.</dd>
<dt>Today's worst storms</dt>
<dd>The kind of storm expected about once every 50 years. This is a mild test on purpose: features that
old have met far rarer storms, which can't be worked out from the records we have. So passing it
counts for little.</dd>
</dl>
<p><b>A known weakness, turned into a safeguard.</b> The standard formulas for “how much water does it
take to move a boulder” are disputed: a 2020 review argues they are flawed and often mistake storm
damage for tsunami damage. So the test works in two stages:</p>
<ul>
<li><b>First, check the formulas on local stones whose history is written down</b>: Roman harbour
blocks still in place, and breakwater blocks recorded as moved in a named storm. This shows how far
off the formulas are here. If too few such stones can be found (fewer than 12), or the formulas
prove too unreliable, the whole test is thrown out. Boulders that are only <i>believed</i> to have
been moved in 1755 don't count, because that belief rests on the same formulas.</li>
<li><b>Then test the claim, with every uncertain number set to favour the stones staying put.</b>
The claimant may choose within the allowed range. To count against the claim, the water must beat
the threshold by a wide margin (twice the speed needed).</li>
</ul>
<table class="v">
<tr><th style="width:46%">If the calculation shows…</th><th>…the finding is</th></tr>
<tr><td>most of the “in place” stones would have been moved by the 1755 tsunami</td><td><span class="no">Counts against</span> the layout being older than 1755.</td></tr>
<tr><td>most would have been moved by the surf as the sea rose</td><td><span class="no">Counts against</span> the layout being older than the flooding of the site, but only once Step 2 has checked the features weren't safely buried at the time.</td></tr>
<tr><td>more than 80% would have survived all three</td><td><span class="yes">Keeps the claim alive</span> (a necessary condition met; weak support). Passed on to dating.</td></tr>
<tr><td>a “stone” is really part of the bedrock</td><td>Not a loose stone at all. Passed on to the check of whether it is natural rock.</td></tr>
<tr><td>anything else</td><td><b>Undetermined</b>, saying what fraction survived and what is most uncertain.</td></tr>
</table>
<p><b>Burial is checked for everyone.</b> A feature buried under sand while the surf passed over it
would have been protected. The first draft made the claimant raise this in advance. Now the seabed
under every feature is checked for it, because it is a fact about the seabed, not an argument.</p>
<p><b>Passing proves nothing about age on its own.</b> A layout that could have survived 11,000 years
might still be 500 years old.</p>

<h2>9. Step 1c: is it there, and does it follow the rock? (spending cap US$2,000)</h2>
<p><b>The idea.</b> Ships have already mapped parts of this seabed with sonar, and geologists have
mapped the rock. Two questions can be answered from those without a dive. Is there anything at the
registered position? And do the “rings” simply follow the natural layers of the rock? Tilted rock
layers worn down by the sea, and old beach ridges turned to stone, both make curved, concentric
ridges.</p>
<table class="v">
<tr><th style="width:46%">If the maps show…</th><th>…the finding is</th></tr>
<tr><td>no sonar survey detailed enough to show a feature</td><td><b>Undetermined.</b> Passed on to the divers.</td></tr>
<tr><td>a detailed survey with nothing at the registered position</td><td>“Not found as registered.” <b>Not</b> a refutation: the claimant may correct the position once.</td></tr>
<tr><td>ridges that run on beyond the claimed features along the rock layers, or rings that follow those layers</td><td><span class="no">Favours natural rock.</span></td></tr>
<tr><td>ridges that cut across the rock layers</td><td><span class="yes">Favours built</span> (weakly: a feature can also be built along an outcrop).</td></tr>
</table>
<p>The direction of the rock layers is measured away from the claimed features first, so the answer
can't be bent to fit.</p>

<h2>10. Step 2: what the stones are and what they stand on (divers; permits needed)</h2>
<dl>
<dt>A measured survey of the listed stones</dt>
<dd>Size, shape, and whether each is loose or joined to the seabed. A stone that looks attached is
<i>not</i> proof of natural rock: a placed stone can be cemented down over thousands of years.</dd>
<dt>A look beneath the seabed</dt>
<dd>Sound pulses show what the stones rest on. Stones sitting <b>on top of sediment</b> were
probably put there. Stones that are <b>one piece with the bedrock</b> are natural. The same survey
shows whether the features were once buried.</dd>
<dt>The grain of the stone</dt>
<dd>Bedrock that cracked in place keeps the tilt and direction of the rock around it. Slabs laid by
people often keep the tilt but point every which way.</dd>
<dt>Fitting displaced stones back into their gaps</dt>
<dd>A stone lying next to its gap, downhill, fell. A stone carried far in the direction the big
waves travel was moved by water.</dd>
<dt>Laboratory tests on one or two stones</dt>
<dd>Some “paving stones” and “column bases” on the seabed have turned out to be natural lumps that
grew in the sediment (this settled a similar claim at Zakynthos in Greece). Finding that the stone
is local tells us nothing: builders use local stone.</dd>
<dt>A blind line-up</dt>
<dd>Six judges look at the claimed stones mixed with at least 24 built and 24 natural stones of
known origin from the same coast. This is weak evidence either way, because real early stonework
has been mistaken for natural rock before.</dd>
</dl>
<p><b>Loose finds count for nothing.</b> Pottery or tools lying on the stones can have fallen from
boats. Only finds sealed underneath or between the stones count.</p>

<h2>11. Step 3: when were the stones placed? (digging; excavation permit needed)</h2>
<p>This is the only step that can date the features. The crust of sea life on a stone is <b>not</b>
used: it dates the crust, not the feature, and in computer trials it wrongly rejected every truly
ancient site.</p>
<table class="v">
<tr><th style="width:27%">Dating method</th><th style="width:37%">What it measures</th><th>Can it reach 11,000 years?</th></tr>
<tr><td><b>Wear under the stone</b></td><td>How long the stone has sat on the seabed, from how far the rock around it has worn down. Needs a local wear rate, measured on stones of known age.</td><td><span class="no">No.</span> Its clock starts when the sea arrived. And a natural boulder shows the same wear, so it counts only for stones shown to have been placed.</td></tr>
<tr><td><b>Finds sealed in place</b></td><td>Tools or other datable objects sealed under or against the stones.</td><td>Only as a period, not an exact limit.</td></tr>
<tr><td><b>Dating what is under and against the stone</b></td><td>What lies sealed under a stone is older than the day it was put down. What built up against it is younger.</td><td>In practice only to rule it out: if what lies under a stone is younger than 11,000 years, so is the feature.</td></tr>
<tr><td><b>When the ground under the stone last saw daylight</b></td><td>Sand grains, and the stone's own underside, record when they were last in the light. That is the day the stone was set down. The method has dated placed stones in the Negev desert.</td><td><span class="yes">Yes: the only method here that can.</span> But it is unproven at this site, and is used only if it first gets the right answer, blind, on a stone of known age there.</td></tr>
</table>
<p>If that last method can't be used, the claim of “more than 11,000 years” can be ruled out or
left open, but not confirmed.</p>

<h2>12. How the verdict is reached</h2>
<ul>
<li><b>All the evidence is weighed between three stories:</b> built before the sea came, built
since, or natural. How much each kind of result counts is fixed before signing.</li>
<li><b>No single kind of evidence may decide.</b> The evidence is sorted into kinds: how it looks,
what it rests on, dates, wave physics, the stone itself, and written records. A verdict is given
only if it still stands after taking any one kind away. Otherwise more tests are bought, and if
none would help, the answer is “undetermined”.</li>
<li><b>“Ancient” needs a date.</b> “No record of it, it's in the oldest photo, and it looks built”
is also true of a Roman harbour wall. So “built before the sea came” is upheld only with a dating
method that measures it, and only for stones shown to have been placed.</li>
<li><b>“More than 11,000 years” is decided by a bracket.</b> The dating gives an earliest and a
latest possible date for when a stone was set down. If the latest is older than 11,000 years, the
claim is upheld. If the earliest is younger, it is ruled out. If 11,000 years falls in between, it
is undetermined. Either answer must be found on at least two stones.</li>
<li><b>The result is reported with its strength.</b> Each verdict comes with a number saying how
strongly the evidence points, and with what that means for people who started out more or less
sceptical (point 13).</li>
</ul>

<h2>13. How reliable is all this?</h2>
<p>The rules were tried on simulated sites: made-up cases in a computer where the true answer is
known. On 1,600 such sites the rules had never met, they gave a wrong verdict on 2.0%, the right one
on 76%, and “undetermined” on 22%. They wrongly called 0.7% of other sites ancient. The usual way
such disputes are argued, an expert's opinion plus a date from the crust, rejected every truly
ancient site.</p>
<p>Three cautions. These figures come from a simplified computer model, not from the sea. The model
tested “built before the sea came”, not “more than 11,000 years”. And real sunken buildings this
deep are very rare, which matters: if only 1 such claim in 100 were real, a verdict of “ancient”
from these rules would be right about half the time (0.54). That is why the strength of the
evidence is always reported beside the verdict.</p>

<h2>14. What still has to be done before anyone can sign</h2>
<ul>
<li>Two choices for the author: the 100-to-1 bar in Step 1a, and how to treat the rarity of real
sites when reporting a verdict.</li>
<li>Confirm which old flights photographed the shoal, which sonar surveys cover it, and which
geological map applies.</li>
<li>Choose the local sea-level record and the 1755 tsunami model(s); copy the boulder formulas
exactly from the original paper.</li>
<li>Find local stones with a written history, for checking the wave formulas and the wear rate.</li>
<li>Ask a dating laboratory whether the daylight method can work on this stone, sampled under
water.</li>
<li>Fix how much each test counts, and have both sides sign.</li>
<li>Name the referee, who pays for each step, and who applies for the permits. Get real prices for
Steps 2 and 3.</li>
<li>Run the changed rules through the computer trial again.</li>
</ul>
<div class="box warn"><b>Status.</b> Draft 2, for agreement with the claimant. No data have been
looked at and nothing has been measured. The background on the claim comes from press reports
only.</div>
"""

GLOSSARY = """
<div class="part2"><h1>Part 2 · The protocol</h1>
<p class="sub" style="font-size:10.5pt">What follows is <span class="path">examples/submerged-features/protocol.md</span>,
word for word. Part 1 adds nothing to it: every number there is one stated here. Part 1's points
follow its sections in order; point 12 is “The verdict rule” and point 13 its opening paragraphs.
The protocol ends with a table of what changed from draft 1, and why.</p>
<h2>Words Part 2 uses</h2>
<table class="gl">
<tr><td>ka, cal BP</td><td>Thousands of years ago, in calendar years. 11 ka = 11,000 years ago.</td></tr>
<tr><td>pre-registration</td><td>Writing down the method and the meaning of each result before seeing any data.</td></tr>
<tr><td>claimant</td><td>The person making the claim (here, the <i>Atlantica</i> team).</td></tr>
<tr><td>P1–P4</td><td>The four separate questions in Part 1, point 4.</td></tr>
<tr><td>finding, verdict</td><td>A finding is one test's result, for or against. A verdict is the final answer, given only by the verdict rule.</td></tr>
<tr><td>family</td><td>A group of tests that could all be wrong for the same reason. Part 1 calls these “kinds of evidence”.</td></tr>
<tr><td>adjudicator</td><td>The referee both sides accept.</td></tr>
<tr><td>A1–A9, statistics.md</td><td>Nine numbered changes proposed in a companion note on the protocol's statistics.</td></tr>
<tr><td>SHA-256 hash, OpenTimestamps, Zenodo/OSF</td><td>The “digital fingerprint” and the public services that time-stamp it or hold an archive under embargo.</td></tr>
<tr><td>GNSS, ETRS89</td><td>Satellite positioning (GPS and similar), and the standard European map reference it is given in.</td></tr>
<tr><td>PNOA, IGN/CNIG Fototeca</td><td>Spain's national aerial-photo programme, and its archive of historic flights (the “vuelo americano” of 1945–46 and 1956–57).</td></tr>
<tr><td>Landsat, Sentinel-2</td><td>Earth-observation satellites with free archives (since 1984 and 2015).</td></tr>
<tr><td>REDMAR, tide-gauge datum</td><td>Spain's network of tide gauges, and the fixed zero that depths are measured from.</td></tr>
<tr><td>mean low water springs</td><td>The average level of the lowest tides. Draft 1 used it as a cut-off; draft 2 does not.</td></tr>
<tr><td>georeferencing error</td><td>How far off an old photo may be after lining it up with today's map.</td></tr>
<tr><td>corral de pesca</td><td>A traditional stone fish trap on the shore, of documented date; used as a check on what photos can see.</td></tr>
<tr><td>controls, decoys</td><td>Controls are known structures used to measure what a photo can show. Decoys are outlines drawn where nothing exists, to measure false sightings.</td></tr>
<tr><td>detection probability (p), false-detection rate (f), sand cover (s)</td><td>The chance a photo shows a wall that is there; the chance an analyst “sees” one that isn't; the share of time sand hides it.</td></tr>
<tr><td>likelihood ratio, “100 to 1”, nats</td><td>How many times better one explanation fits the evidence than another. Nats are the same thing on a logarithmic scale: 0.8 nats is about 2.2 to 1.</td></tr>
<tr><td>lower 95% bound, 95% interval</td><td>A cautious figure: the true value is very probably above the bound, or inside the interval.</td></tr>
<tr><td>Cohen's kappa, intraclass correlation (ICC)</td><td>Standard scores for how well two independent analysts agree.</td></tr>
<tr><td>Nott (2003), Nandasena et al. (2011)</td><td>The disputed formulas for the water speed needed to slide, tip or lift a boulder.</td></tr>
<tr><td>coefficients, bias, Monte Carlo</td><td>The adjustable numbers in those formulas; how far the formulas are off overall; and a way of working out uncertainty by repeating a calculation thousands of times with the inputs varied.</td></tr>
<tr><td>Schmidt hammer, calcarenite, beachrock</td><td>A tool that tests rock hardness (used here to estimate weight), and the two local kinds of stone.</td></tr>
<tr><td>joint-bounded, bedrock-attached</td><td>A “block” still joined to the rock beneath it, so not a loose stone at all.</td></tr>
<tr><td>breaker zone, H ≈ 0.78 d</td><td>Where waves break; the rule of thumb that the biggest wave is about 0.78 times the water depth.</td></tr>
<tr><td>orbital velocity, u_b</td><td>How fast the water moves back and forth at the seabed under a passing wave.</td></tr>
<tr><td>imbricated</td><td>Stones leaning on each other in one direction, like fallen dominoes: a sign of flowing water.</td></tr>
<tr><td>multibeam bathymetry, backscatter</td><td>Sonar maps of the seabed's shape, and of how hard or rough it is.</td></tr>
<tr><td>strike and dip, bedding</td><td>The direction and tilt of rock layers.</td></tr>
<tr><td>sub-bottom profile</td><td>A sound-pulse survey that shows the layers beneath the seabed.</td></tr>
<tr><td>authigenic concretion; thin section, XRD, isotopes</td><td>A natural lump of mineral that grew inside sediment; and the laboratory tests that identify one.</td></tr>
<tr><td>identification parade, foils</td><td>The blind line-up of Step 2, and the stones of known origin mixed in with the claimed ones.</td></tr>
<tr><td>pedestal clock</td><td>Dating by the wear under a stone (Part 1, point 11, first row).</td></tr>
<tr><td>foundation bracket</td><td>Dating what lies under and against a stone (third row).</td></tr>
<tr><td>luminescence, emplacement</td><td>Dating by when grains last saw daylight (fourth row); emplacement is the setting-down of a stone.</td></tr>
<tr><td>starting odds, prior</td><td>How likely someone thought the claim was before any test.</td></tr>
<tr><td>ablation</td><td>Removing one part of a method to see whether it mattered.</td></tr>
</table></div>
"""


def main() -> None:
    OUT.mkdir(exist_ok=True)
    sea_level_sketch()
    proto = md_to_html(PROTOCOL.read_text())
    page = (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f"<title>The Submerged Feature Assessment Protocol, Salmedina Shoal, in plain language</title>\n"
            f"<style>{CSS}</style></head><body>\n{PART1}\n{GLOSSARY}\n"
            f'<div class="proto">\n{proto}\n</div>\n</body></html>\n')
    (OUT / "plain.html").write_text(page)


if __name__ == "__main__":
    main()
