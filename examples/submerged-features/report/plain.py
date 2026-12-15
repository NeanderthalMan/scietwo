"""Plain-language PDF of the Submerged Feature Assessment Protocol, Salmedina Shoal (examples/submerged-features/protocol.md).

Writes out/plain.html and out/fig_sealevel.svg. build.sh renders it with headless Chrome.
Part 1 is a plain-language account; Part 2 is protocol.md itself, converted here word for
word, so the PDF can never drift from the protocol it summarises.

Every number in Part 1 is one stated in protocol.md; do not add new ones. The sea-level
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
               lambda m: m.group(1) if m.group(1).strip("/") == m.group(2).strip("/")
               else f'{m.group(1)} <span class="path">({m.group(2)})</span>', s)
    return s


def md_to_html(md: str) -> str:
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
        if not ln.strip():
            flush()
        elif ln.startswith("#"):
            flush()
            level = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{level + 1}>{_inline(ln[level:].strip())}</h{level + 1}>")
        elif ln.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[1:] if not set("".join(r)) <= set("-: ")]
            t = "<table class='pt'><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head)
            t += "</tr></thead><tbody>"
            t += "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body)
            out.append(t + "</tbody></table>")
            continue
        elif ln.startswith("- "):
            if para:
                out.append(f"<p>{_inline(' '.join(para))}</p>")
                para.clear()
            items.append(ln[2:].strip())
        elif ln.startswith("  ") and items:
            items[-1] += " " + ln.strip()
        else:
            para.append(ln.strip())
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
.steps .done { border-color: #257de0; background: #f2f6fb; }
.steps .todo { color: #5b636e; border-style: dashed; }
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
<div class="sub">Part 1 of 2 · a summary for non-specialists · 15 December 2026 ·
Part 2 is the protocol itself, word for word</div>

<div class="box"><b>In one sentence:</b> this is a set of rules, to be agreed with the person making
the claim <i>before</i> anyone looks at the evidence, that says exactly what result would support the
claim, what would rule it out, and when the honest answer is “we can't tell”. It is a draft. Nothing
at the site has been measured yet.</div>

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

<h2>2. Why a protocol, and why agree it first</h2>
<p>Claims like this usually end in a shouting match. Sceptics say “it's natural rock”; the claimant
says “you looked in the wrong place” or “you used the wrong test”. Neither side can win, because the
rules were never agreed.</p>
<p>This protocol fixes that the way you would settle a bet: <b>agree the rules before the game</b>.
For each test it writes down, in advance, the result that favours the claim, the result that rules
it out, and the result that means “undetermined”. Then both sides sign. One rule protects the
claimant throughout: <b>“undetermined” never counts against the claim.</b> The aim is a test the
claim can actually win.</p>

<h2>3. One thing that is easy to get wrong: the sea was much lower</h2>
<p>A natural first thought is “if the walls are under 20 m of water, they can't have been built on
land”. That is backwards. At the end of the last Ice Age a great deal of water was locked up in ice,
and the sea was far lower than today. It then rose fast, about 15 m every thousand years.</p>
<figure><img src="fig_sealevel.svg" alt="Sketch of sea level rising from about 55 m below today's level 11,000 years ago, through 20 m below about 9,000 to 8,500 years ago, to near today's level about 7,000 to 6,000 years ago.">
<figcaption>A sketch of how the sea rose, drawn through the figures quoted in the protocol (from
Lambeck et al. 2014). It ignores local up-and-down movement of the land at Cádiz.</figcaption></figure>
<p>So features now 20 m down would have stood on dry land 11,000 years ago and been flooded around
9,000–8,500 years ago. Features uncovered at low tide would have stayed dry until the sea came close
to today's level, and have been battered by surf ever since. <b>How deep they are tells you nothing
about how old they are</b>, either way. It does matter later in one way: something built just before
the 20 m site flooded could still be younger than 11,000 years (point 10).</p>

<h2>4. Breaking the claim into four separate questions</h2>
<p>“It's Atlantis” is really four claims, and each gets its own answer. One failing doesn't sink
the others.</p>
<table class="v">
<tr><th style="width:9%"></th><th>The question</th></tr>
<tr><td><b>P1</b></td><td>Were the features made by people?</td></tr>
<tr><td><b>P2</b></td><td>Was the layout set up more than 11,000 years ago?</td></tr>
<tr><td><b>P3</b></td><td>Were the damaged and displaced stones moved by something violent?</td></tr>
<tr><td><b>P4</b></td><td>Is it Plato's Atlantis? <span class="no">Not testable.</span> No physical test can decide that, so it is set aside, not scored.</td></tr>
</table>

<h2>5. The plan, step by step</h2>
<div class="steps">
<div class="done"><b>Step 0</b>Lock everything down before looking</div>
<div class="done"><b>Step 1a</b>Old aerial photos and satellite pictures</div>
<div class="done"><b>Step 1b</b>Could the stones have survived the waves?</div>
<div class="done"><b>Step 2</b>Dive survey: what are the stones, what do they sit on?</div>
<div class="done"><b>Step 3</b>Dig and date: when were they put there?</div>
</div>
<p>Steps 0 and 1 are cheap desk work: under about US$11,000 and no permit to take samples. Steps 2
and 3 are fieldwork and need permits. A <b>verdict rule</b> (point 10) then combines everything.</p>
<p><b>Where the rules came from.</b> Steps 0–1 came from our AI pipeline's first ideas. Steps 2–3 and
the verdict rule were tested in a <b>simulator</b>: 64 made-up “claimed sites”, each with a hidden
truth (really ancient, a more recent work such as Roman, or natural rock), with numbers based on a
catalogue of 53 real drowned sites and claims. Rules that got fooled in the simulator were changed.
The simulator is a rough toy: it shows which rules fail and why, not what is on the Salmedina Shoal.</p>

<h2>6. Step 0: lock everything down before looking</h2>
<p>Before any analysis, the claimant hands over, in one sealed, time-stamped package: exactly where
each feature is (satellite-positioning coordinates and an outline on the official aerial photo); how
deep it is, against a fixed tide reference (the “20 m” and “low tide” versions count as two
separate sites); a numbered list of the stones, each marked “in place”, “damaged” or “displaced”
(only listed stones get tested, so nobody can pick and choose afterwards); a digital fingerprint of
all footage, so none can be swapped later; and both sides' signatures on the decision rules.</p>
<p><b>Fairness rules.</b> Two analysts do every test without seeing each other's work, and how much
they agree is reported. The claimant may choose one of them and watch every step. All data, code and
results are published, whatever they show.</p>
<p><b>If the claimant won't take part,</b> the tests still run, on every location named in the press
reports. The result is then “undetermined: not located by the claimant”, <i>never</i> “disproved”.
But a later “you looked in the wrong place” can't cancel a result for any place the published
accounts named.</p>

<h2>7. Step 1a: look back through old photos (spending cap US$3,000)</h2>
<p><b>The idea.</b> Spain has national aerial photos going back to 1945–46 and 1956–57 (whether they
cover the shoal is still to be checked), modern ones every two or three years since 2004, and
satellite pictures since 1984. Old sea charts and records of fish traps and harbour works are
checked too. If a feature is missing from old photos that <i>could</i> have shown it, it must be
newer than those photos, or must have moved.</p>
<p><b>Could the photo see it at all?</b> Murky water or high tide can hide anything. So each photo is
first checked against known structures of known age in the same frame: old stone fish traps
(<i>corrales de pesca</i>) at Rota and Chipiona, dated breakwaters, the beacon on the shoal. That
gives each photo a measured chance of showing a feature of the claimed size and depth.</p>
<p><b>Weighing every photo, not counting misses.</b> An earlier draft said “missing from two good
photos means it's newer”. In the simulator that rule wrongly ruled out real ancient sites, because
sand covers a feature in some years and uncovers it in others, so two misses turn up by chance. The
rule now weighs every photo, sightings and misses, allowing for sand. It rules a feature out only
when the whole record is <b>at least 20 times more likely</b> if it appeared after some date than if
it was there all along. One gap between two sightings can never rule it out.</p>
<table class="v">
<tr><th style="width:46%">If the photos show…</th><th>…the verdict is</th></tr>
<tr><td>a record 20+ times likelier if the feature is newer than an old photo, or the feature <b>shifting</b> between photos</td><td><span class="no">Rules out</span> “older than 11,000 years” for that feature.</td></tr>
<tr><td>the feature <b>present and unchanged</b> in every good photo, back to the earliest</td><td><span class="yes">Keeps the claim alive.</span> That only rules out a modern origin: it can't tell Roman from Ice Age.</td></tr>
<tr><td>the outline <b>matching</b> a recorded fish trap, beacon or harbour work</td><td>Made by people, but <b>recently</b>, naming the record.</td></tr>
<tr><td>no photo able to see that deep</td><td><b>Undetermined.</b> Passed on to fieldwork.</td></tr>
</table>
<p><b>What we expect, said in advance:</b> at 20 m in the cloudy water off Cádiz, photos probably
won't see the bottom, so this step will likely end “undetermined” for the deep version. It is the
low-tide version that old photos can really test.</p>

<h2>8. Step 1b: could the stones have survived the waves? (spending cap US$8,000)</h2>
<p><b>The idea.</b> Loose stones on the seabed get knocked about by strong water. If a layout really
is 11,000 years old, it must have survived everything since: the surf as the rising sea passed over
it, the great tsunami of 1755 that struck the Bay of Cádiz, and today's worst storms. The test
measures each listed stone, works out how fast water must flow to move it, and compares.</p>
<p><b>A known weakness, turned into a safeguard.</b> The standard boulder formulas are disputed, so
every uncertain number is set to the value that <b>most favours the stones staying put</b>; ruling
anything out needs the water to be <b>twice</b> as fast as the threshold; and the method must first
correctly predict what happened to <b>local stones whose history is known</b>, or it is thrown out.</p>
<table class="v">
<tr><th style="width:46%">If the calculation shows…</th><th>…the verdict is</th></tr>
<tr><td>most “in place” stones would have been moved by the 1755 tsunami, or by the surf as the sea rose</td><td><span class="no">Rules out</span> the layout being older than that event.</td></tr>
<tr><td>more than 80% would have survived all three</td><td><span class="yes">Keeps the claim alive.</span> Passed on to dating.</td></tr>
<tr><td>anything else</td><td><b>Undetermined</b>, saying what fraction survived and what is most uncertain.</td></tr>
</table>
<p>If the claimant thinks the features were buried under sand while the surf passed, that must be
registered at Step 0 and checked, not raised after the results. Passing proves nothing about age on
its own: a layout that could survive 11,000 years might still be 500 years old.</p>

<h2>9. Steps 2 and 3: fieldwork</h2>
<p><b>Step 2 asks what the stones are and what they sit on.</b> Divers measure every listed stone
(about US$7,000 in the simulator, three times that if the claimant hasn't fixed the location). Then:</p>
<dl>
<dt>What lies under them</dt><dd>A sound survey of the seabed. Stones resting on loose sediment
point to placement; stones continuous with the bedrock point to natural rock.</dd>
<dt>Which way their layers run</dt><dd>Bedrock cracked in place lines up with the rock beside it in
every direction; laid slabs and loose boulders don't.</dd>
<dt>Putting the fallen stones back</dt><dd>Fallen stones lying next to their gap, downhill, suggest
collapse; stones carried far along the direction big waves come from suggest the sea moved them
(question P3).</dd>
<dt>A lab sample from one or two stones</dt><dd>Some natural rock grows into wall-like slabs under
the seabed (as at Zakynthos in Greece), and a lab can recognise it. Tool marks count only if a
second analyst finds them without being told where to look.</dd>
<dt>A blind identification test</dt><dd>Six experts sort photos of the claimed stones mixed with
local stones of known origin. This is weak evidence either way: real early stonework has been called
natural before.</dd>
</dl>
<p>Pottery or other objects just lying among the stones count for nothing: boats drop things on
natural reefs too.</p>
<p><b>Step 3 asks when the stones were put there.</b> Photos and wave calculations can only rule ages
out; a Roman harbour work would pass both. So Step 3 dates the placement directly, cheapest first:
how far the seabed has worn down around each stone (only with a wear rate measured on stones of known
date at this site); objects of the claimed period sealed in place under or against the stones; and
dates from material sealed directly under a stone and built up against it. The date of the sea growth
on a stone does <b>not</b> count: it dates the growth, not the stone, and in the simulator it ruled
out every real ancient site.</p>

<h2>10. The verdict rule</h2>
<p>Every result counts as evidence for or against three stories: <b>built before the site flooded</b>,
<b>built since</b>, or <b>natural</b>. Then three safeguards:</p>
<ul>
<li><b>No single kind of evidence decides.</b> Results are grouped into five kinds (how it looks,
what it sits in, dates, physics, and the stone itself). A verdict is given only if it would still
hold with any one kind thrown away. Otherwise, buy the next test that is best value; if nothing
affordable could change the answer, the verdict is “undetermined”.</li>
<li><b>“Ancient” needs a date.</b> “No historic record, there in the oldest photo, looks built” fits
a Roman work just as well. So “built before the site flooded” is upheld only on an actual dating
result from Step 3.</li>
<li><b>“Older than 11,000 years” needs a date that old.</b> The 20 m site flooded around
9,000–8,500 years ago, so “built before it flooded” is not the same as P2. A date between those two
is reported as “built before flooding; P2 undetermined”.</li>
</ul>
<p><b>How it did in the simulator:</b> no wrong verdicts on the 64 made-up sites, even when the
simulator's own assumptions were deliberately bent. It said “undetermined” on about a quarter of
sites, and cost about US$34,000 per site on average. The usual approach it replaced (an expert's
look plus dating the sea growth) wrongly ruled out every real ancient site. Four of the 16 truly
ancient sites ended undetermined, because no affordable dating test found datable material. An
“undetermined” is the protocol working, not failing.</p>

<h2>11. What each step can and can't settle</h2>
<table class="v">
<tr><th style="width:24%">Question</th><th style="width:38%">Can be ruled out by</th><th>Can be supported by</th></tr>
<tr><td>P1 made by people</td><td>matching a known historic work (made by people, but recent), or stone and layering that show natural rock (Step 2)</td><td>objects sealed in place (Step 3) together with Step 2 signs of placement. Not by shape alone</td></tr>
<tr><td>P2 older than 11,000 years</td><td>photos (1a), waves (1b), or a date younger than the flooding (Step 3)</td><td>only a Step 3 date older than 11,000 years</td></tr>
<tr><td>P3 moved by violence</td><td>the refit: fallen stones lying by their gaps, downhill (Step 2)</td><td>partly: 1b says what could move them, the refit whether it did</td></tr>
<tr><td>P4 Atlantis</td><td>not tested</td><td>not tested</td></tr>
</table>

<h2>12. What still has to be done before anyone can sign</h2>
<ul>
<li>Confirm which old flights photographed the shoal; list the old sea charts; fill in the low-tide
cut-off from the Cádiz tide gauge.</li>
<li>Choose the local sea-level record and the 1755 tsunami model(s), and fix when each registered
depth flooded.</li>
<li>Copy the boulder formulas exactly from the original paper; find published weights for the local
stone.</li>
<li>Set how much each test counts in the verdict rule, and the other thresholds, and have both sides
sign them.</li>
<li>Find stones of known date at these depths to measure the wear rate, or record that this dating
line is unavailable.</li>
<li>Name the laboratory and the dating methods.</li>
<li>Decide whether the verdict rule starts from even odds, or from the fact that real man-made
structures this deep are rare. The simulator doesn't model that.</li>
</ul>
<div class="box warn"><b>Status.</b> A draft for agreement with the claimant. Nothing at the site has
been measured. The background on the claim comes from press reports only. A separate statistical
review of these rules, with proposed amendments, is in progress (<span class="path">statistics.md</span>);
it is not part of the protocol yet.</div>
"""

GLOSSARY = """
<div class="part2"><h1>Part 2 · The protocol</h1>
<p class="sub" style="font-size:10.5pt">What follows is <span class="path">examples/submerged-features/protocol.md</span>,
word for word. Part 1 adds nothing to it: every number there is one stated here. Point 3 is its
“Sea level” paragraph, points 4 and 6 its Step 0, point 7 its Step 1a, point 8 its Step 1b, point 9
its Steps 2 and 3, point 10 its verdict rule, and points 11 and 12 its last two sections.</p>
<h2>Words Part 2 uses</h2>
<table class="gl">
<tr><td>ka</td><td>Thousands of years ago. 11 ka = 11,000 years ago.</td></tr>
<tr><td>pre-registration</td><td>Writing down the method and the meaning of each result before seeing any data.</td></tr>
<tr><td>claimant</td><td>The person making the claim (here, the team behind the documentary <i>Atlantica</i>).</td></tr>
<tr><td>P1–P4</td><td>The four separate questions in Part 1, point 4.</td></tr>
<tr><td>SHA-256 hash, OpenTimestamps, Zenodo/OSF</td><td>The “digital fingerprint” and the public services that time-stamp it or hold an archive under embargo.</td></tr>
<tr><td>GNSS, ETRS89</td><td>Satellite positioning (GPS and similar), and the standard European map reference it is given in.</td></tr>
<tr><td>PNOA, IGN/CNIG Fototeca</td><td>Spain's national aerial-photo programme, and its archive of historic flights.</td></tr>
<tr><td>Landsat, Sentinel-2</td><td>Earth-observation satellites with free archives.</td></tr>
<tr><td>REDMAR, tide-gauge datum, mean low water springs</td><td>Spain's tide gauges, the fixed zero depths are measured from, and the average level of the lowest tides.</td></tr>
<tr><td>corral de pesca</td><td>A traditional stone fish trap, of documented date; used to check what photos can see.</td></tr>
<tr><td>detection probability, power</td><td>The chance a given photo would show a feature of the claimed size at that depth.</td></tr>
<tr><td>likelihood, “20 times”, nats</td><td>How well each story explains the photo record; 20 to 1 is the bar for ruling out. A nat is a unit for such odds (3 nats ≈ 20 to 1; 0.8 nats ≈ 2.2 to 1).</td></tr>
<tr><td>Cohen's kappa, intraclass correlation</td><td>Standard scores for how well two independent analysts agree.</td></tr>
<tr><td>Nott (2003), Nandasena et al. (2011)</td><td>The disputed formulas for the water speed needed to slide, tip or lift a boulder.</td></tr>
<tr><td>breaker zone, orbital velocity, forcing</td><td>Where waves break; how fast water moves at the seabed under a wave; the water movement a stone has to withstand.</td></tr>
<tr><td>joint-bounded, bedrock-attached</td><td>A “block” still joined to the rock beneath it.</td></tr>
<tr><td>imbricated</td><td>Stones leaning on each other in one direction, like fallen dominoes: a sign of flowing water.</td></tr>
<tr><td>sub-bottom profile</td><td>A sound survey that shows the layers under the seabed (Part 1, point 9).</td></tr>
<tr><td>dip and strike, bedding</td><td>Which way a rock's layers tilt and run.</td></tr>
<tr><td>refit</td><td>Fitting fallen stones back to the gaps they came from.</td></tr>
<tr><td>thin section, XRD, stable isotopes, authigenic concretion</td><td>Lab tests on a rock sample, and the kind of natural rock that grows into slabs under the seabed.</td></tr>
<tr><td>identification parade, foils</td><td>The blind expert sorting test, and the stones of known origin mixed in with the claimed ones.</td></tr>
<tr><td>pedestal clock, wear window</td><td>Dating by how far the seabed has worn down around a stone.</td></tr>
<tr><td>foundation bracket</td><td>Dates from material under a stone (it can't be older) and built up against it (it can't be younger).</td></tr>
<tr><td>sealed in context</td><td>Found trapped in place, so it can't have arrived later.</td></tr>
<tr><td>family</td><td>One of the five kinds of evidence in the verdict rule (Part 1, point 10).</td></tr>
<tr><td>prior</td><td>How likely each story is before any test; the last open choice in Part 1, point 12.</td></tr>
</table></div>
"""


def main() -> None:
    OUT.mkdir(exist_ok=True)
    sea_level_sketch()
    proto = md_to_html(PROTOCOL.read_text())
    page = (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f"<title>The Submerged Feature Assessment Protocol, applied to the Salmedina Shoal, in plain language</title>\n"
            f"<style>{CSS}</style></head><body>\n{PART1}\n{GLOSSARY}\n"
            f'<div class="proto">\n{proto}\n</div>\n</body></html>\n')
    (OUT / "plain.html").write_text(page)


if __name__ == "__main__":
    main()
