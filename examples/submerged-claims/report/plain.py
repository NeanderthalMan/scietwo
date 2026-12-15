"""Plain-language PDF of the Atlantica protocol (examples/submerged-claims/protocol.md).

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
                         "svg.hashsalt": "atlantica"})
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    ax.fill_between(xs, ys, -75, color=SEA, linewidth=0)
    ax.plot(xs, ys, color=BLUE, linewidth=2)
    ax.axhline(-20, color=ORANGE, linewidth=1.2, linestyle="--")
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.text(11.9, -17, "the deep version\nof the walls (−20 m)", color=ORANGE, fontsize=8.5, va="bottom")
    ax.text(11.9, 2, "today's sea level (the low-tide version of the walls)", color=INK, fontsize=8.5)
    ax.annotate("11,000 years ago: the sea was\n50–60 m lower. Both versions\nof the walls were dry land.",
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
<h1>Testing the “Atlantica” sunken-city claim, in plain language</h1>
<div class="sub">Part 1 of 2 · a summary for non-specialists · drafted 14 December 2026 ·
Part 2 is the protocol itself, word for word</div>

<div class="box"><b>In one sentence:</b> this is a set of rules, to be agreed with the person making
the claim <i>before</i> anyone looks at the evidence, that says exactly what result would support the
claim, what would rule it out, and when the honest answer is “we can't tell”. It is a draft. Nothing
has been measured yet.</div>

<h2>1. The claim</h2>
<p>In a documentary called <i>Atlantica</i>, Michael Donnellan reports stone “walls” laid out in rings
on the Salmedina shoal, a shallow reef off Cádiz in southern Spain. He says one wall is damaged and
two have been knocked out of place. They are presented as possibly more than 11,000 years old, and
linked to Plato's story of Atlantis.</p>
<p>All we know of it comes from press reports. No scientific paper or independent survey exists. The
reports don't even agree on where it is: about 20 m under water, or uncovered at low tide; on the
Salmedina shoal, or “two miles off Cádiz”.</p>

<h2>2. Why a “protocol”, and why agree it first</h2>
<p>Claims like this usually end in a shouting match. Sceptics say “it's natural rock”; the claimant
says “you looked in the wrong place” or “you used the wrong test”. Neither side can win, because the
rules were never agreed.</p>
<p>This protocol fixes that the way you would settle a bet: <b>agree the rules before the game</b>.
For each test it writes down, in advance, three outcomes: the result that favours the claim, the
result that rules it out, and the result that means “undetermined”. Then both sides sign. One rule
protects the claimant throughout: <b>“undetermined” never counts against the claim.</b> The aim is
a test the claim can actually win.</p>

<h2>3. One thing that is easy to get wrong: the sea was much lower</h2>
<p>A natural first thought is “if the walls are under 20 m of water, they can't have been built on
land”. That is backwards. At the end of the last Ice Age a great deal of water was locked up in ice,
and the sea was far lower than today. It then rose fast, about 15 m every thousand years.</p>
<figure><img src="fig_sealevel.svg" alt="Sketch of sea level rising from about 55 m below today's level 11,000 years ago, through 20 m below about 9,000 to 8,500 years ago, to near today's level about 7,000 to 6,000 years ago.">
<figcaption>A sketch of how the sea rose, drawn through the figures quoted in the protocol (from
Lambeck et al. 2014). It ignores local up-and-down movement of the land at Cádiz.</figcaption></figure>
<p>So walls now 20 m down would have stood on dry land 11,000 years ago and been flooded around
9,000–8,500 years ago. Walls uncovered at low tide would have stayed dry until the sea came close to
today's level, and have been battered by surf ever since. <b>How deep the walls are tells you nothing
about how old they are</b>, either way. (An earlier version of this work got this wrong and was
corrected.)</p>

<h2>4. Breaking the claim into four separate questions</h2>
<p>“It's Atlantis” is really four claims, and each gets its own answer. One failing doesn't sink
the others.</p>
<table class="v">
<tr><th style="width:9%"></th><th style="width:47%">The question</th><th>Can these first steps answer it?</th></tr>
<tr><td><b>P1</b></td><td>Were the walls made by people?</td><td>Partly. They can show the walls are a <i>known, recent</i> human structure; the rest waits for later steps.</td></tr>
<tr><td><b>P2</b></td><td>Was the layout set up more than 11,000 years ago?</td><td>Partly. They can rule it out, or keep it alive. They can't prove it.</td></tr>
<tr><td><b>P3</b></td><td>Were the damaged and displaced stones moved by something violent?</td><td>Partly. They can say which storms or waves were strong enough to move them.</td></tr>
<tr><td><b>P4</b></td><td>Is it Plato's Atlantis?</td><td><span class="no">No.</span> No physical test can decide that, so it is set aside, not scored.</td></tr>
</table>

<h2>5. The plan, step by step</h2>
<div class="steps">
<div class="done"><b>Step 0</b>Lock everything down before looking</div>
<div class="done"><b>Step 1a</b>Old aerial photos and satellite pictures</div>
<div class="done"><b>Step 1b</b>Could the stones have survived the waves?</div>
<div class="todo"><b>Step 2</b>Blind comparison by experts (not written yet)</div>
<div class="todo"><b>Step 3</b>Diving and dating on site (not written yet)</div>
</div>
<p>This document covers Steps 0 and 1 only: the cheap steps that need no permit to take samples.
The full staged plan is in Part 3 of the companion report, <i>drowned-coasts-research-directions.pdf</i>.</p>

<h2>6. Step 0: lock everything down before looking</h2>
<p>Before any analysis, the claimant hands over, in one sealed package:</p>
<dl>
<dt>Exactly where the walls are</dt>
<dd>Satellite-positioning coordinates for each wall's ends and corners, and its outline drawn on the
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
<p><b>Fairness rules.</b> Two analysts do every test without seeing each other's work, and how much
they agree is reported. The claimant may choose one of them and watch every step. All data, code and
results are published, whatever they show.</p>
<p><b>If the claimant won't take part,</b> the tests still run, on every location named in the press
reports. The result is then recorded as “undetermined: not located by the claimant”, <i>never</i> as
“disproved”. But a later “you looked in the wrong place” can't cancel a result for any place the
published accounts named.</p>

<h2>7. Step 1a: look back through old photos (spending cap US$3,000)</h2>
<p><b>The idea.</b> Spain has national aerial photos going back to 1945–46 and 1956–57 (whether they
cover the shoal is still to be checked), modern ones every two or three years since 2004, and
satellite pictures since 1984. Old sea charts and records of fish traps and harbour works are
checked too. If a wall is missing
from an old photo that <i>could</i> have shown it, the wall must be newer than that photo, or must
have moved since.</p>
<p><b>The catch: could the photo see it at all?</b> Murky water, high tide or a poor camera can hide
anything. So the test first checks known structures of known age in the same photos: old stone fish
traps (<i>corrales de pesca</i>) at Rota and Chipiona, dated breakwaters, the base of the navigation
beacon on the shoal. If a photo shows those clearly, it is counted as able to see the walls. Photos
are chosen by fixed rules (exact date known, taken near low tide, lined up accurately with landmarks
on shore), not by eye.</p>
<table class="v">
<tr><th style="width:46%">If the photos show…</th><th>…the verdict is</th></tr>
<tr><td>a wall <b>missing</b> in at least two photos that were very likely (90%+) to show it, or a wall that has <b>shifted</b> between photos</td><td><span class="no">Rules out</span> “older than 11,000 years” for that wall: it is newer than the photo, or it moves.</td></tr>
<tr><td>the wall <b>present and unchanged</b> in every good photo, back to the earliest</td><td><span class="yes">Keeps the claim alive.</span> The wall is older than the oldest photo. That only rules out a modern origin: it can't tell Roman from Ice Age.</td></tr>
<tr><td>the wall's outline <b>matching</b> a recorded fish trap, beacon or harbour work</td><td>Made by people, but <b>recently</b>, naming the record. “Older than 11,000 years” is ruled out.</td></tr>
<tr><td>no photo able to see that deep</td><td><b>Undetermined.</b> Passed on to the diving step.</td></tr>
</table>
<p><b>What we expect, said in advance:</b> at 20 m in the cloudy water off Cádiz, photos probably
won't see the bottom, so this step will likely end “undetermined” for the deep version. It is the
low-tide version that old photos can really test. Two misses are needed, not one, because sand can
bury a wall and uncover it again.</p>

<h2>8. Step 1b: could the stones have survived the waves? (spending cap US$8,000)</h2>
<p><b>The idea.</b> A wall of loose stones sitting on the seabed gets knocked about by strong water.
If a layout really is 11,000 years old, it must have survived everything the sea threw at it since.
Big waves can tip, slide or lift a block of a given size and weight. So the test measures each listed
stone, works out how fast the water must flow to move it, and compares that with three things the
walls would have lived through:</p>
<dl>
<dt>The surf zone, as the sea rose past them</dt>
<dd>Every wall on this shelf sat in the breaking waves for a while as the sea came up.</dd>
<dt>The great tsunami of 1755</dt>
<dd>The tsunami from the 1755 earthquake struck the Bay of Cádiz.</dd>
<dt>Today's worst storms</dt>
<dd>The kind of storm expected about once every 50 years.</dd>
</dl>
<p><b>A known weakness, turned into a safeguard.</b> The standard formulas for “how much water does it
take to move a boulder” are disputed: a 2020 review argues they are flawed and often mistake storm
damage for tsunami damage. So the test only uses them in the direction where their flaws can't hurt
the claim:</p>
<ul>
<li>every uncertain number is set to the value that <b>most favours the stones staying put</b>, and
the claimant may choose within the allowed range;</li>
<li>to rule anything out, the water must beat the threshold by a <b>wide margin</b> (twice the
speed needed);</li>
<li>before anyone looks at the Atlantica stones, the method must correctly predict what happened to
<b>local stones whose history is known</b> (Roman harbour blocks still in place, boulders known to
have been moved in 1755). If it gets those wrong, the test is thrown out.</li>
</ul>
<table class="v">
<tr><th style="width:46%">If the calculation shows…</th><th>…the verdict is</th></tr>
<tr><td>most of the “in place” stones would have been moved by the 1755 tsunami</td><td><span class="no">Rules out</span> the layout being older than 1755.</td></tr>
<tr><td>most would have been moved by the surf as the sea rose</td><td><span class="no">Rules out</span> the layout being older than the flooding of the site.</td></tr>
<tr><td>more than 80% would have survived all three</td><td><span class="yes">Keeps the claim alive</span> (a necessary condition met). Passed on to dating.</td></tr>
<tr><td>a “stone” is really part of the bedrock</td><td>Not a loose stone at all. Passed on to a later check of whether it is natural rock.</td></tr>
<tr><td>anything else</td><td><b>Undetermined</b>, saying what fraction survived and what is most uncertain.</td></tr>
</table>
<p>Two loopholes are closed in advance. If the claimant thinks the walls were buried under sand while
the surf passed over them, that must be registered at Step 0 and checked, not raised after the
results. And for the knocked-out stones, the pattern of where they lie can later tell waves (stones
pushed one way, stacked like fallen dominoes) from simple collapse (stones dropped next to the gap);
this step only says which events were strong enough.</p>
<p><b>Passing proves nothing about age on its own.</b> A layout that could have survived 11,000 years
might still be 500 years old. This step can only rule ages out.</p>

<h2>9. What Steps 0 and 1 can and can't settle</h2>
<table class="v">
<tr><th style="width:30%">Question</th><th style="width:35%">Can it be ruled out?</th><th>Can it be supported?</th></tr>
<tr><td>P1 made by people</td><td>Only by matching a known historic structure (which makes it human-made but recent)</td><td>No; that waits for Steps 2 and 3</td></tr>
<tr><td>P2 older than 11,000 years</td><td><span class="yes">Yes</span>: if the photos show it is new or moving, or the waves it must have met would have broken it up</td><td>Only as “still possible”</td></tr>
<tr><td>P3 moved by violence</td><td>No</td><td>Partly: which events were strong enough</td></tr>
<tr><td>P4 Atlantis</td><td>Not tested</td><td>Not tested</td></tr>
</table>
<p><b>Cost:</b> under about US$11,000 in total, with no permit needed to take samples. One or two days
of diving are added only if the claimant's footage has no scale bars to measure the stones from.</p>

<h2>10. What still has to be done before anyone can sign</h2>
<ul>
<li>Confirm which old flights actually photographed the shoal, and list the old sea charts.</li>
<li>Fill in the exact low-tide cut-off from the Cádiz tide gauge.</li>
<li>Choose the local sea-level record and the 1755 tsunami model(s), with references checked.</li>
<li>Copy the boulder formulas exactly from the original paper, and find published weights for the
local stone.</li>
<li>Write Steps 2 and 3.</li>
</ul>
<div class="box warn"><b>Status.</b> A draft for agreement with the claimant. No data have been looked
at and nothing has been measured. The background on the claim comes from press reports only.</div>
"""

GLOSSARY = """
<div class="part2"><h1>Part 2 · The protocol</h1>
<p class="sub" style="font-size:10.5pt">What follows is <span class="path">examples/submerged-claims/protocol.md</span>,
word for word. Part 1 adds nothing to it: every number there is one stated here. Point 3 is its
“Sea level” paragraph, points 4 and 6 its Step 0, point 7 its Step 1a, point 8 its Step 1b, and
points 9 and 10 its last two sections.</p>
<h2>Words Part 2 uses</h2>
<table class="gl">
<tr><td>ka</td><td>Thousands of years ago. 11 ka = 11,000 years ago.</td></tr>
<tr><td>pre-registration</td><td>Writing down the method and the meaning of each result before seeing any data.</td></tr>
<tr><td>claimant</td><td>The person making the claim (here, the <i>Atlantica</i> team).</td></tr>
<tr><td>P1–P4</td><td>The four separate questions in Part 1, point 4.</td></tr>
<tr><td>SHA-256 hash, OpenTimestamps, Zenodo/OSF</td><td>The “digital fingerprint” and the public services that time-stamp it or hold an archive under embargo.</td></tr>
<tr><td>GNSS, ETRS89</td><td>Satellite positioning (GPS and similar), and the standard European map reference it is given in.</td></tr>
<tr><td>PNOA, IGN/CNIG Fototeca</td><td>Spain's national aerial-photo programme, and its archive of historic flights (the “vuelo americano” of 1945–46 and 1956–57).</td></tr>
<tr><td>Landsat, Sentinel-2</td><td>Earth-observation satellites with free archives (since 1984 and 2015).</td></tr>
<tr><td>REDMAR, tide-gauge datum</td><td>Spain's network of tide gauges, and the fixed zero that depths are measured from.</td></tr>
<tr><td>mean low water springs</td><td>The average level of the lowest tides; used as the cut-off for “taken near low tide”.</td></tr>
<tr><td>georeferencing error</td><td>How far off an old photo may be after lining it up with today's map.</td></tr>
<tr><td>corral de pesca</td><td>A traditional stone fish trap on the shore, of documented date; used as a check on what photos can see.</td></tr>
<tr><td>detection probability</td><td>The chance a given photo would show a wall of the claimed size at that depth, worked out from the known structures it does or doesn't show.</td></tr>
<tr><td>Cohen's kappa, intraclass correlation</td><td>Standard scores for how well two independent analysts agree.</td></tr>
<tr><td>Nott (2003), Nandasena et al. (2011)</td><td>The disputed formulas for the water speed needed to slide, tip or lift a boulder.</td></tr>
<tr><td>Schmidt hammer, calcarenite, beachrock</td><td>A tool that tests rock hardness (used here to estimate weight), and the two local kinds of stone.</td></tr>
<tr><td>joint-bounded, bedrock-attached</td><td>A “block” still joined to the rock beneath it, so not a loose stone at all.</td></tr>
<tr><td>breaker zone, H ≈ 0.78 d</td><td>Where waves break; the rule of thumb that the biggest wave is about 0.78 times the water depth.</td></tr>
<tr><td>orbital velocity, u_b</td><td>How fast the water moves back and forth at the seabed under a passing wave.</td></tr>
<tr><td>imbricated</td><td>Stones leaning on each other in one direction, like fallen dominoes: a sign of flowing water.</td></tr>
<tr><td>Steps 2 and 3 terms</td><td>“Identification parade”, “pedestal clock”, “refit”, “foundation bracketing”: later steps, not yet written.</td></tr>
</table></div>
"""


def main() -> None:
    OUT.mkdir(exist_ok=True)
    sea_level_sketch()
    proto = md_to_html(PROTOCOL.read_text())
    page = (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8">\n'
            f"<title>Testing the Atlantica sunken-city claim, in plain language</title>\n"
            f"<style>{CSS}</style></head><body>\n{PART1}\n{GLOSSARY}\n"
            f'<div class="proto">\n{proto}\n</div>\n</body></html>\n')
    (OUT / "plain.html").write_text(page)


if __name__ == "__main__":
    main()
