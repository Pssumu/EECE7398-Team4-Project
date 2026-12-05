"""
Summary page of the L1 stage (proposal stage 5): what it does, the rules it works under, the tools
it calls, and where its results stand on the 20-circuit prototyping set.

    python scripts/pipeline/check_l1.py            (first: the code-only pipeline on the 20, ~4 min)
    python scripts/reports/make_l1_summary.py     -> results/l1_summary.html (one file, pictures embedded)

Reads results/l1_check_proto20.json (the latest run), results/l1_history_proto20.json (the totals of the
earlier steps, for the progress table), datasets/subsets/proto20.json, and the pictures of
results/runs/l1_check_proto20/ and the gallery's own PNGs. No model calls.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval.pages import FONTS, STYLE, img_src, standalone  # noqa: E402
from agents.l1.loop import HARD_WEIGHT, L1Config  # noqa: E402

RUN = ROOT / "results" / "l1_check_proto20.json"
HISTORY = ROOT / "results" / "l1_history_proto20.json"
PICS = ROOT / "results" / "runs" / "l1_check_proto20"
OUT = ROOT / "results" / "l1_summary.html"
TIERS = (("easy", "Easy (up to 9 devices)"), ("medium", "Medium (10 to 19 devices)"), ("hard", "Hard (20 or more devices)"))
EXAMPLES = (("ag-88", "The placement already draws it as the textbook does; L1 has nothing left to do."),
            ("ag-364", "Medium: the column ordering and small moves leave one crossing."),
            ("ag-1006", "Hard: one mirror image with its tail on the axis; L1 halves what the placement left."),
            ("ag-983", "Hard, still busy: no symmetry is found here, so nothing keeps the drawing mirrored."))
NAMES = {"device_overlaps": "parts overlapping", "through_symbols": "wires through parts",
         "net_contacts": "wires of two nets touching", "label_clashes": "name tags on a pin",
         "crossings": "crossings", "text_clashes": "names in the way"}
EXTRA = """
.figs.three { grid-template-columns: repeat(3, minmax(0, 1fr)); }
@media (max-width: 760px) { .figs.three { grid-template-columns: 1fr; } }
figure.ref figcaption { color: var(--accent); }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 0.9rem; }
th, td { text-align: right; padding: 6px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { font-weight: 600; color: var(--muted); font-size: 0.8rem; }
th:first-child, td:first-child, td.text, th.text { text-align: left; }
tr.now td { font-weight: 600; }
tr.tier td { background: var(--bg); font-weight: 600; border-top: 2px solid var(--line); }
.table-wrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }
.flow { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; counter-reset: step; }
.flow li { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; display: grid; gap: 4px; counter-increment: step; }
.flow li b { font: 600 0.95rem var(--display); }
.flow li b::before { content: counter(step) ". "; color: var(--accent); }
.flow li span { color: var(--muted); font-size: 0.85rem; }
.cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 360px), 1fr)); gap: 16px; }
.box { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; display: grid; gap: 8px; align-content: start; }
.box ul, .box ol { margin: 0; padding-left: 20px; display: grid; gap: 4px; }
.box p { color: var(--muted); }
.small { color: var(--muted); font-size: 0.82rem; }
"""


def fig(path: Path, caption: str, alt: str, ref: bool = False) -> str:
    if not path.exists():
        return ""
    cls = ' class="ref"' if ref else ""
    return (f'<figure{cls}><figcaption>{html.escape(caption)}</figcaption><div class="sheet">'
            f'<img src="{img_src(path, True, "")}" alt="{html.escape(alt)}" loading="lazy"></div></figure>')


def gallery_png(cid: str) -> Path:
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            if rec["id"] == cid:
                return index.parent / rec["png"]
    return ROOT / "missing.png"


def short(name: str) -> str:
    return re.sub(r"^\S+ #\d+ \S+ ", "", name)


def stat(value: str, label: str) -> str:
    return f'<div class="stat"><b>{value}</b><span>{label}</span></div>'


def main() -> None:
    run = json.loads(RUN.read_text(encoding="utf-8"))
    hist = json.loads(HISTORY.read_text(encoding="utf-8"))
    t = run["totals"]
    rows = run["per_circuit"]
    placed, l1, l2 = t["placed"], t["l1"], t["l2"]
    m1 = l1["metrics"]
    cfg = L1Config()
    tried = sum(r["l1_attempts"] for r in rows)
    kept = sum(r["l1_accepted"] for r in rows)
    clean = l1["circuits_without_problems"]
    drop = 100 * (placed["problems"] - l1["problems"]) / placed["problems"]
    minutes = f"{run['seconds'] // 60} min {run['seconds'] % 60:02d} s"

    stats = "".join([
        stat(f"{placed['problems']:g} → {l1['problems']:g}", f"weighted problems, placed → after L1 (−{drop:.0f} %)"),
        stat(f"{m1['crossings']:g} of {l1['problems']:g}", "what is left after L1 is crossings"),
        stat(f"{t['placed']['metrics']['net_contacts']} → {m1['net_contacts']}", "wires of two nets touching"),
        stat(f"{m1['SYM']} / {m1['GRP']}", "symmetry / grouping faults after L1"),
        stat(f"{placed['rubric_mean']:.3f} → {l1['rubric_mean']:.3f}", "rubric (conventions), placed → after L1"),
        stat(f"{clean} of {run['circuits']}", "circuits with no problem left"),
        stat(f"{kept} of {tried:,}", "candidate edits kept by the gate"),
        stat(minutes, f"the {run['circuits']} circuits, no model calls"),
    ])

    weights = ", ".join(f"{NAMES[k]} {w:g}" for k, w in HARD_WEIGHT.items())
    flow = "".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in (
        ("Find the problems", "every overlap, wire through a part, wires touching, crossing, name in the way, with where it is"),
        ("Agent proposes", "candidate edit batches in the edit language; the code-only agent tries the column ordering first"),
        ("Apply", "each candidate on a copy of the layout; edits that break a precondition are refused with the reason"),
        ("Route", "the Manhattan maze router redraws every wire"),
        ("Check", "connectivity, symmetry and grouping, the rubric, the Level 1 metrics"),
        ("Gate keeps the best", "of the candidates that pass, the one with the fewest problems; refused ones go back to the agent"),
    ))
    gate = "".join(f"<li>{x}</li>" for x in (
        "the grid is kept: parts that shared a row or a column at the start still do, and ports at the drawing's edge stay there;",
        "the wiring still matches the netlist;",
        "no symmetry or grouping fault added (matched pairs stay mirror images on one row, stages in their own regions);",
        f"the rubric (textbook conventions) at most {cfg.l2_tolerance} below the start;",
        f"wire length, bends and area at most {cfg.soft_limit:.0%} above the start;",
        f"fewer weighted problems ({weights}), or as many and a drawing shorter and simpler by at least {cfg.min_soft_gain}.",
    ))

    hist_rows = ""
    steps = hist["steps"]
    for k, s in enumerate(steps):
        now = ' class="now"' if k == len(steps) - 1 else ""
        hist_rows += (f"<tr{now}><td class='text'>{html.escape(s['name'])}</td><td>{s['placed']:g}</td><td>{s['l1']:g}</td>"
                      f"<td>{s['l2']:g}</td><td>{s['clean_l1']}</td><td>{s['rubric_l1']:.3f} / {s['rubric_l2']:.3f}</td>"
                      f"<td>{s['seconds']} s</td></tr>")
    ab = hist["ablation"]
    hist_rows += (f"<tr><td class='text'>{html.escape(ab['name'])}</td><td>{ab['placed']:g}</td><td>{ab['l1']:g}</td>"
                  f"<td>{ab['l2']:g}</td><td></td><td>{ab['rubric_l1']:.3f} / {ab['rubric_l2']:.3f}</td><td>{ab['seconds']} s</td></tr>")

    first = steps[0]["per_circuit_l1"]
    circuit_rows = ""
    for tier, label in TIERS:                        # grouped by difficulty, each group with its totals
        rs = [r for r in rows if r["tier"] == tier]
        if not rs:
            continue
        tot = {k: sum(r[k]["problems"] for r in rs) for k in ("gallery", "placed", "l1")}
        old = sum(first.get(r["circuit"], 0) for r in rs)
        rub = sum(r["l1"]["rubric"] for r in rs) / len(rs)
        circuit_rows += (
            f"<tr class='tier'><td class='text' colspan='2'>{label} · {len(rs)} circuits</td><td>{tot['gallery']:g}</td>"
            f"<td>{tot['placed']:g}</td><td>{tot['l1']:g}</td><td>{old:g}</td><td>{rub:.3f}</td>"
            f"<td>{sum(r['l1_accepted'] for r in rs)} / {sum(r['l1_attempts'] for r in rs):,}</td>"
            f"<td class='text'>{sum(r['l1']['problems'] == 0 for r in rs)} with no problem left</td>"
            f"<td>{sum(r['seconds'] for r in rs):.0f} s</td></tr>")
        for r in rs:
            before = first.get(r["circuit"])
            circuit_rows += (
                f"<tr><td class='text'><b>{r['circuit']}</b><br><span class='small'>{html.escape(short(r['name'])[:58])}</span></td>"
                f"<td>{r['devices']}</td><td>{r['gallery']['problems']:g}</td>"
                f"<td>{r['placed']['problems']:g}</td><td><b>{r['l1']['problems']:g}</b></td>"
                f"<td>{'' if before is None else f'{before:g}'}</td>"
                f"<td>{r['l1']['rubric']:.3f}</td><td>{r['l1_accepted']} / {r['l1_attempts']}</td>"
                f"<td class='text'>{'no problem left' if r['l1_stop'].startswith('targets') else 'nothing more to try'}</td>"
                f"<td>{r['seconds']:g} s</td></tr>")

    by_id = {r["circuit"]: r for r in rows}
    cards = ""
    for cid, note in EXAMPLES:
        r = by_id[cid]
        figs = (fig(gallery_png(cid), f"Gallery drawing (site) · {r['gallery']['problems']:g} re-wired by our router", f"{cid} gallery", True)
                + fig(PICS / f"{cid}_placed.png", f"Placed · {r['placed']['problems']:g}", f"{cid} placed")
                + fig(PICS / f"{cid}_l1.png", f"After L1 · {r['l1']['problems']:g}", f"{cid} after L1"))
        cards += f"""
    <article class="pair">
      <header class="pair-head"><span class="rule-chip">{r['devices']}</span>
        <div class="pair-title"><h3>{cid} · {html.escape(short(r['name']))}</h3>
          <p class="meta">{r['tier']} · weighted problems {r['placed']['problems']:g} placed → {r['l1']['problems']:g} after L1 ·
            rubric {r['placed']['rubric']:.3f} → {r['l1']['rubric']:.3f} · {r['l1_accepted']} edits kept of {r['l1_attempts']} tried</p>
          <p class="meta">{html.escape(note)}</p></div>
      </header>
      <div class="figs three">{figs}</div>
    </article>"""

    left = ", ".join(f"{NAMES[k]} {m1[k]:g}" for k in NAMES if m1.get(k))
    page = f"""<title>L1 Stage Summary</title>
<meta name="claude:viewport-fit-sides" content="cover">
{FONTS}
<style>
{STYLE}{EXTRA}</style>
<main>
  <header class="intro">
    <h1>L1 Stage Summary</h1>
    <p>The L1 stage (proposal stage 5) takes the initial placement and makes the drawing clean: no parts on top of
      each other, no wire through a part, no two nets touching, as few crossings as possible, names clear of the
      drawing. It never changes what connects to what, and it keeps the circuit's symmetry and the textbook
      conventions the placement got right. Agents propose edits; deterministic code applies, routes and checks them;
      a gate keeps an edit only if the drawing gets better. Numbers below are the code-only agent on the
      {run['circuits']}-circuit prototyping set (12 easy, 4 medium, 4 hard textbook circuits).</p>
  </header>
  <div class="stats">{stats}</div>

  <section>
    <div class="section-head"><h2>One iteration</h2>
      <p>Repeated until no problem is left or the agent has nothing more to propose (at most {cfg.max_iters} iterations,
        up to {cfg.max_candidates} candidates each). The current layout is always the best one so far.</p></div>
    <ol class="flow">{flow}</ol>
  </section>

  <section>
    <div class="cols">
      <div class="box"><h3>The gate: an edit is kept only if all hold</h3><ol>{gate}</ol>
        <p>Different kinds of problems may trade: removing two touching wires (6) for two crossings (2) is a gain.
          Only geometric edits are L1's (move, align, mirror, flip, rotate, swap, reorder, order stages, stack, place
          bias, space); names, port styles and bodies are left to the L2 stage.</p></div>
      <div class="box"><h3>The agents</h3>
        <ul>
          <li><b>Code-only agent</b> (the baseline). Works in passes: each pass starts with the column ordering on every
            symmetry group and stage, then takes the problems one at a time, most severe first, and tries small edits
            around each: ports and parts moved by 1 to 4 units, a matched pair moved together, a whole stage moved, a
            part turned left-right.</li>
          <li><b>Model agent</b> (Claude). Sees the picture, the netlist and structure, the positions, the metrics, the
            problems found and the candidates refused last time with the reason; returns up to 3 candidate batches.
            Tried on 3 circuits with an earlier placement; not yet rerun with the new router and tool.</li>
        </ul></div>
      <div class="box"><h3>The deterministic tools it relies on</h3>
        <ul>
          <li><b>Column ordering</b> (the edit REORDER, stage 3): barycentric sweeps, the crossing-reduction step of layered
            graph drawing; each column moves toward the mean position of what it connects to. Inside a symmetry group
            the right half follows as the mirror image. On the 20 it takes the result after L1 from {ab['l1']:g} to
            {l1['problems']:g}.</li>
          <li><b>Manhattan maze router</b> (stage 4): an L shape when nothing but crossings is in its way, otherwise a grid
            search (Lee's algorithm with A*) that never goes through a part or along another net.</li>
          <li><b>Problem list</b> (stage 4): every problem with the parts and nets involved, which the agents read.</li>
          <li><b>Structure</b> (stage 2): the symmetry groups and stages the gate protects and the ordering works on.</li>
          <li><b>Verification</b> (stage 6): the wiring checked against the netlist after every edit.</li>
        </ul></div>
    </div>
  </section>

  <section>
    <div class="section-head"><h2>How the results moved</h2>
      <p>The same {run['circuits']} circuits after each change upstream of L1 or to its tools. Weighted problems (an
        overlap counts 4, a wire through a part or two nets touching 3, a name tag on a pin 2, a crossing or a name in
        the way 1); rubric after L1 / after the L2 stage.</p></div>
    <div class="table-wrap"><table>
      <thead><tr><th class="text">Pipeline</th><th>Placed</th><th>After L1</th><th>After L2</th><th>No problem left</th>
        <th>Rubric L1 / L2</th><th>Time</th></tr></thead>
      <tbody>{hist_rows}</tbody></table></div>
  </section>

  <section>
    <div class="section-head"><h2>Every circuit, by difficulty</h2>
      <p>Weighted problems. Gallery: the site's drawing re-wired by our router, for reference. "First" is after L1 with
        the old placement, before these changes. Each group's first row is its totals (the rubric: its mean).</p></div>
    <div class="table-wrap"><table>
      <thead><tr><th class="text">Circuit</th><th>Devices</th><th>Gallery</th><th>Placed</th>
        <th>After L1</th><th>First</th><th>Rubric</th><th>Edits kept / tried</th><th class="text">Stopped</th><th>Time</th></tr></thead>
      <tbody>{circuit_rows}</tbody></table></div>
  </section>

  <section>
    <div class="section-head"><h2>Four examples</h2>
      <p>The gallery drawing as the site shows it (an AI redraw), then ours: placed, and after the L1 stage.</p></div>
    <div class="grid" style="grid-template-columns: 1fr">{cards}</div>
  </section>

  <section>
    <div class="section-head"><h2>Still open</h2></div>
    <div class="box"><ul>
      <li>What is left after L1 is almost all crossings: {html.escape(left)}.</li>
      <li>ag-983 stays busy: the structure analysis finds no symmetry there (its input pair's tail also carries a
        diode-connected device, which no block template covers yet), so nothing keeps it mirrored.</li>
      <li>The big circuits take the longest (ag-983 {by_id['ag-983']['seconds']:g} s, ag-1006 {by_id['ag-1006']['seconds']:g} s):
        the router's search and the many small candidates.</li>
      <li>The model agent has not been rerun with the new router and REORDER (its earlier answers were for other
        pictures, so a rerun costs about $2 for its 3 circuits).</li>
      <li>Next tools of the same kind: block templates (a block redrawn by its textbook arrangement), applied by the
        agents and checked by the gate.</li>
    </ul></div>
  </section>
  <p class="foot">Built by <code>scripts/reports/make_l1_summary.py</code> from <code>results/l1_check_proto20.json</code>
    (<code>scripts/pipeline/check_l1.py</code>) and <code>results/l1_history_proto20.json</code>. Details: <code>docs/PROGRESS.md</code>;
    every circuit with pictures: <code>results/l1_check_proto20.html</code>.</p>
</main>
"""
    OUT.write_text(standalone(page), encoding="utf-8")
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
