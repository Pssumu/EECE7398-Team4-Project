"""
Review page for the L1 stage: results/l1_check_proto20.html, or results/l1_check.html for the run on all
189 (one file, pictures embedded).

    python scripts/pipeline/check_l1.py          (first: code-only pipeline on the 20-circuit set, every circuit drawn)
    python scripts/check_l1_model.py    (optional: the model agent on a few circuits)
    python scripts/reports/make_l1_page.py            -> results/l1_check_proto20.html (default: the 20-circuit
                                              prototyping set, every circuit shown)
    python scripts/reports/make_l1_page.py --all      -> results/l1_check.html (after scripts/pipeline/check_l1.py --all)
No model calls.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval.pages import FONTS, STYLE, img_src, standalone  # noqa: E402

MODEL = ROOT / "results" / "l1_model_check.json"
TIERS = (("easy", "Easy (up to 9 devices)"), ("medium", "Medium (10 to 19 devices)"), ("hard", "Hard (20 or more devices)"))
NAMES = {"device_overlaps": "parts overlapping", "through_symbols": "wires through parts",
         "net_contacts": "wires touching another net", "label_clashes": "name tags on a pin",
         "crossings": "crossings", "text_clashes": "names in the way"}
EXTRA = ".figs.four { grid-template-columns: repeat(2, minmax(0, 1fr)); }\n" \
        "@media (max-width: 620px) { .figs.four { grid-template-columns: 1fr; } }\n" \
        "figure.ref figcaption { color: var(--accent); }\n" \
        "table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }\n" \
        "th, td { text-align: right; padding: 6px 10px; border-bottom: 1px solid var(--line); }\n" \
        "th:first-child, td:first-child { text-align: left; }\n" \
        ".table-wrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }\n"


EXTRA += """
.glance { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr)); gap: 10px; }
.tile { display: grid; gap: 4px; align-content: start; text-decoration: none; color: var(--fg); background: var(--panel);
  border: 1px solid var(--line); border-radius: 8px; padding: 8px; }
.tile:hover, .tile:focus-visible { border-color: var(--accent); outline: none; }
.tile .sheet img { max-height: 170px; }
.tile .sheet img[data-v] { display: none; }
[data-view='gallery'] .tile img[data-v='gallery'], [data-view='placed'] .tile img[data-v='placed'],
[data-view='l1'] .tile img[data-v='l1'] { display: block; }
.tile span { font-size: 0.82rem; color: var(--muted); } .tile span b { color: var(--fg); }
.views { display: flex; flex-wrap: wrap; gap: 6px; }
.views button { font: 500 0.85rem var(--body); color: var(--fg); background: var(--panel); border: 1px solid var(--line);
  border-radius: 999px; padding: 4px 12px; cursor: pointer; }
.views button[aria-pressed='true'] { border-color: var(--accent); color: var(--accent); }
"""


def fig(path: Path, caption: str, alt: str, ref: bool = False) -> str:
    if not path.exists():
        return ""
    cls = ' class="ref"' if ref else ""
    return (f'<figure{cls}><figcaption>{html.escape(caption)}</figcaption><div class="sheet">'
            f'<img src="{img_src(path, True, "")}" alt="{html.escape(alt)}"></div></figure>')


def gallery_png(cid: str) -> Path:
    """The site's own picture of the circuit (its SVG converted to PNG when the dataset was built;
    gallery circuits are never re-rendered)."""
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            if rec["id"] == cid:
                return index.parent / rec["png"]
    return ROOT / "missing.png"


def gallery_fig(cid: str, row: dict | None) -> str:
    cap = "Gallery drawing (site, AI redraw)"
    if row:
        cap += f" · problems {row['gallery']['problems']:g} re-wired by our router"
    return fig(gallery_png(cid), cap, f"{cid} gallery drawing", ref=True)


def glance(groups, pics: Path) -> str:
    """Every circuit as a thumbnail, by difficulty, switchable between the gallery drawing, ours placed
    and ours after L1; each links to its card below."""
    blocks = []
    for label, rs in groups:
        tiles = []
        for r in rs:
            c = r["circuit"]
            imgs = "".join(f'<img data-v="{v}" src="{img_src(path, True, "")}" alt="{c} {what}">'
                           for v, path, what in (("gallery", gallery_png(c), "gallery drawing"),
                                                 ("placed", pics / f"{c}_placed.png", "placed"),
                                                 ("l1", pics / f"{c}_l1.png", "after L1")) if path.exists())
            tiles.append(f'<a class="tile" href="#c-{c}"><div class="sheet">{imgs}</div>'
                         f'<span><b>{c}</b> · {r["devices"]} devices · gallery {r["gallery"]["problems"]:g} · '
                         f'placed {r["placed"]["problems"]:g} → L1 {r["l1"]["problems"]:g}</span></a>')
        blocks.append(f'<h3>{label}</h3><div class="glance">{"".join(tiles)}</div>')
    buttons = "".join(f'<button type="button" data-view="{v}" aria-pressed="{str(v == "l1").lower()}">{t}</button>'
                      for v, t in (("gallery", "Gallery drawing"), ("placed", "Ours, placed"), ("l1", "Ours, after L1")))
    script = ("<script>(function(){var s=document.getElementById('glance');s.querySelectorAll('.views button')"
              ".forEach(function(b){b.addEventListener('click',function(){s.dataset.view=b.dataset.view;"
              "s.querySelectorAll('.views button').forEach(function(o){o.setAttribute('aria-pressed',String(o===b));});});});})();</script>")
    count = sum(len(rs) for _, rs in groups)
    return (f'<section id="glance" data-view="l1"><div class="section-head"><h2>All {count} at a glance</h2>'
            '<p>Every circuit in one view, by difficulty. Switch between the gallery drawing and ours; the numbers are '
            'weighted problems. Click a drawing for its full card below.</p></div>'
            f'<div class="views" role="group" aria-label="Which drawing">{buttons}</div>{"".join(blocks)}{script}</section>')


def counts(m: dict) -> str:
    return ", ".join(f"{NAMES[k]} {m[k]:g}" for k in NAMES if m.get(k))


def code_card(r: dict, pics: Path) -> str:
    c = r["circuit"]
    figs = (gallery_fig(c, r) +
            fig(pics / f"{c}_placed.png", "Placed", f"{c} placed") +
            fig(pics / f"{c}_l1.png", "After L1, code-only", f"{c} after L1") +
            fig(pics / f"{c}_l2.png", "After L2, code-only", f"{c} after L2"))
    p, l1 = r["placed"], r["l1"]
    l2 = r.get("l2")
    trail = f"{p['problems']:g} &rarr; {l1['problems']:g}" + (f" &rarr; {l2['problems']:g}" if l2 else "")
    rub = f"{p['rubric']:.3f} &rarr; {l1['rubric']:.3f}" + (f" &rarr; {l2['rubric']:.3f}" if l2 else "")
    return f"""
    <article class="pair" id="c-{c}">
      <header class="pair-head"><span class="rule-chip">{r['devices']}</span>
        <div class="pair-title"><h3>{c}{(' · ' + html.escape(re.sub(r"^\S+ #\d+ \S+ ", "", r['name']))) if r.get('name') else ''}</h3>
          <p class="meta"><code>{r['set']}</code>{(' · ' + r['tier']) if r.get('tier') else ''} · problems (weighted) {trail} · rubric {rub} · {r['l1_accepted']} L1 edits</p>
          <p class="meta">Placed: {counts(p['metrics']) or 'none'}. After L1: {counts(l1['metrics']) or 'none'}.</p></div>
      </header>
      <div class="figs four">{figs}</div>
    </article>"""


def model_card(cid: str, r: dict, row: dict | None) -> str:
    pics = ROOT / "results" / "runs" / "l1_model"
    figs = (gallery_fig(cid, row) +
            fig(pics / f"{cid}_placed.png", "Placed", f"{cid} placed") +
            fig(pics / f"{cid}_code.png", "L1 code-only", f"{cid} code-only") +
            fig(pics / f"{cid}_model.png", "L1 model agent", f"{cid} model"))
    s, code, model = r["start"], r["code"], r["model"]
    whys = "".join(f"<li><b>Answer {k}</b>{' (cached)' if a['cached'] else ''}: " +
                   " | ".join(html.escape(w) for w in a["why"]) + "</li>" for k, a in enumerate(r["answers"], 1))
    return f"""
    <article class="pair">
      <header class="pair-head"><span class="rule-chip">{r['devices']}</span>
        <div class="pair-title"><h3>{cid}</h3>
          <p class="meta">problems (weighted) {s['problems']:g} &rarr; code-only {code['problems']:g} ({len(code['accepted'])} edits)
            · model {model['problems']:g} ({len(model['accepted'])} edits, {r['model_calls'].get('live', 0) + r['model_calls'].get('cached', 0)} calls)</p>
          <p class="meta">rubric {s['rubric']:.3f} &rarr; code-only {code['rubric']:.3f} · model {model['rubric']:.3f}; model stop: {html.escape(model['stop'])}</p></div>
      </header>
      <div class="figs four">{figs}</div>
      <details><summary>What the model proposed</summary><ul class="diffs">{whys}</ul></details>
    </article>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="proto20", help="page of a subset run (default proto20)")
    ap.add_argument("--all", action="store_true", help="page of the run on all 189 (check_l1.py --all)")
    args = ap.parse_args()
    subset = None if args.all else args.subset
    tag = f"_{subset}" if subset else ""
    code, out = ROOT / "results" / f"l1_check{tag}.json", ROOT / "results" / f"l1_check{tag}.html"
    pics = ROOT / "results" / "runs" / f"l1_check{tag}"
    d = json.loads(code.read_text(encoding="utf-8"))
    t = d["totals"]
    stages = [("gallery", "Gallery drawings (reference)"), ("placed", "Placed (stand-in, B1)"),
              ("l1", "After L1, code-only"), ("l2", "After L2, code-only")]
    stages = [(k, v) for k, v in stages if k in t]
    head = "".join(f"<th>{v}</th>" for _, v in stages)
    body = "".join(f"<tr><td>{NAMES[k]}</td>" + "".join(f"<td>{t[s]['metrics'][k]:,}</td>" for s, _ in stages) + "</tr>"
                   for k in NAMES)
    body += "<tr><td>problems, weighted</td>" + "".join(f"<td>{t[s]['problems']:,.0f}</td>" for s, _ in stages) + "</tr>"
    body += "<tr><td>drawings without a problem</td>" + "".join(f"<td>{t[s]['circuits_without_problems']}</td>" for s, _ in stages) + "</tr>"
    body += "<tr><td>wire length</td>" + "".join(f"<td>{t[s]['metrics']['wire_length']:,}</td>" for s, _ in stages) + "</tr>"
    body += "<tr><td>rubric (Level 2), mean</td>" + "".join(f"<td>{t[s]['rubric_mean']:.3f}</td>" for s, _ in stages) + "</tr>"
    body += "<tr><td>symmetry / grouping faults</td>" + "".join(f"<td>{t[s]['metrics']['SYM']} / {t[s]['metrics']['GRP']}</td>" for s, _ in stages) + "</tr>"
    body += "<tr><td>connectivity verified</td>" + "".join(f"<td>{t[s]['verify_ok']}</td>" for s, _ in stages) + "</tr>"
    rows = {r["circuit"]: r for r in d["per_circuit"]}
    cards = "".join(code_card(rows[c], pics) for c in d["review"])
    simple = d.get("review_simple", [])
    simple_cards = "".join(code_card(rows[c], pics) for c in simple)
    simple_section = f"""
  <section>
    <div class="section-head"><h2>Small circuits (up to 8 devices)</h2>
      <p>The {min(len(simple), 5)} small circuits the L1 stage improved most, then {max(len(simple) - 5, 0)} it cleaned up completely. Each card: the gallery drawing as the site shows it, then ours placed, after the L1 stage and after the L2 stage.</p></div>
    <div class="grid">{simple_cards}</div>
  </section>""" if simple else ""
    model = ""
    if MODEL.exists():
        m = json.loads(MODEL.read_text(encoding="utf-8"))
        model = f"""
  <section>
    <div class="section-head"><h2>The model agent next to the code-only agent</h2>
      <p>Same placement, same gate. The model ({html.escape(m['model'])}) sees the picture, the metrics, the problems found and the candidates refused last time, and proposes up to three edit batches per call; at most {m['config']['max_iters']} calls per circuit.</p></div>
    <div class="grid">{"".join(model_card(c, r, rows.get(c)) for c, r in m['cases'].items())}</div>
  </section>"""
    explain = ("First the gallery drawing as the site shows it (an AI redraw, with its own wires and name labels), then ours: "
               "placed, after the L1 stage, after the L2 stage, drawn by our own renderer and router. The gallery's problem "
               "count is for its parts re-wired by our router, as in the table.")
    by_tier = ""
    if subset:
        # by difficulty, as the dataset's tiers (AMSchem-Bench's, by device count)
        sections, tier_rows = "", ""
        for tier, label in TIERS:
            rs = [rows[c] for c in d["review"] if rows[c].get("tier") == tier]
            if not rs:
                continue
            tot = {k: sum(r[k]["problems"] for r in rs) for k in ("gallery", "placed", "l1", "l2")}
            clean = sum(r["l1"]["problems"] == 0 for r in rs)
            rub = sum(r["l1"]["rubric"] or 0 for r in rs) / len(rs)
            secs = sum(r["seconds"] for r in rs)
            tier_rows += (f"<tr><td>{label}</td><td>{len(rs)}</td><td>{tot['gallery']:g}</td><td>{tot['placed']:g}</td>"
                          f"<td>{tot['l1']:g}</td><td>{tot['l2']:g}</td><td>{clean}</td><td>{rub:.3f}</td><td>{secs:.0f} s</td></tr>")
            sections += f"""
  <section>
    <div class="section-head"><h2>{label}: {len(rs)} circuits</h2>
      <p>Weighted problems: gallery {tot['gallery']:g}; ours placed {tot['placed']:g} → after L1 {tot['l1']:g} → after L2 {tot['l2']:g}.
        {clean} of {len(rs)} with no problem left after L1; rubric after L1 {rub:.3f}; {secs:.0f} s.</p></div>
    <div class="grid">{"".join(code_card(r, pics) for r in rs)}</div>
  </section>"""
        groups = [(label, [rows[c] for c in d["review"] if rows[c].get("tier") == tier]) for tier, label in TIERS]
        top = glance([(lb, rs) for lb, rs in groups if rs], pics)
        by_tier = ('\n  <div class="table-wrap"><table><thead><tr><th>By difficulty</th><th>Circuits</th><th>Gallery</th>'
                   '<th>Placed</th><th>After L1</th><th>After L2</th><th>No problem after L1</th><th>Rubric after L1</th>'
                   f'<th>Time</th></tr></thead><tbody>{tier_rows}</tbody></table></div>')
        review = (f'\n  {top}\n  <section>\n    <div class="section-head"><h2>The {len(d["review"])} circuits by difficulty, '
                  f'in full</h2><p>{explain}</p></div>\n  </section>{sections}')
        intro = ("The 20-circuit prototyping set (datasets/subsets/proto20.json: 12 easy, 4 medium, 4 hard textbook circuits), "
                 "each from its SPICE netlist through the pipeline: the graph-based structure analysis (stage 2), the "
                 "placement (stage 3), the L1 stage (stage 5) with the code-only agent, which applies the column ordering "
                 "(REORDER) and small edits, the Manhattan maze router (stage 4) after every edit, then the L2 stage "
                 "(stage 7) with the code-only critic and refiner. ")
    else:
        review = f"""
  <section>
    <div class="section-head"><h2>The {len(d['review'])} circuits the L1 stage improved most</h2><p>{explain}</p></div>
    <div class="grid">{cards}</div>
  </section>"""
        intro = ("Every dataset circuit from its SPICE netlist: the stand-in placement (stage 3), the L1 stage (stage 5) "
                 "with the code-only agent, then the L2 stage (stage 7) with the code-only critic and refiner. ")
    title = f"L1 Stage Check{' · ' + subset if subset else ''}"
    page = f"""<title>{html.escape(title)}</title>
<meta name="claude:viewport-fit-sides" content="cover">
{FONTS}
<style>
{STYLE}{EXTRA}</style>
<main>
  <header class="intro">
    <h1>{html.escape(title)}</h1>
    <p>{intro}The L1 gate keeps connectivity, symmetry and grouping, and the conventions (rubric at most 0.02 below the start); the L2 gate then lets no Level 1 metric get worse. "Problems, weighted": an overlap counts 4, a wire through a part or wires of two nets touching 3, a name tag on a pin 2, a crossing or a name in the way 1. The gallery row is the same circuits' gallery drawings routed by the same stand-in router, for reference.</p>
  </header>
  <div class="table-wrap"><table><thead><tr><th>{d['circuits']} circuits</th>{head}</tr></thead><tbody>{body}</tbody></table></div>{by_tier}{simple_section}{review}{model}
  <p class="foot">Built by <code>scripts/reports/make_l1_page.py</code> from <code>results/l1_check{tag}.json</code> (<code>scripts/pipeline/check_l1.py</code>) and <code>results/l1_model_check.json</code> (<code>scripts/check_l1_model.py</code>).</p>
</main>
"""
    out.write_text(standalone(page), encoding="utf-8")
    print(out, f"{out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
