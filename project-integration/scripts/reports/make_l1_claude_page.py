"""
Claude as the L1 agent against the code-only agent, on the 20-circuit set: results/l1_claude_proto20.html.

    python scripts/pipeline/check_l1.py            (the code-only run: results/l1_check_proto20.json, results/runs/l1_check_proto20/)
    python scripts/pipeline/check_l1_claude.py     (Claude: results/l1_claude_proto20.json, results/runs/l1_claude_proto20/)
    python scripts/reports/make_l1_claude_page.py

For every circuit: the original drawing, ours placed, after the code-only L1 and after Claude's L1,
the numbers of each, Claude's own summary and how it used the tools. No model calls.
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

CLAUDE = ROOT / "results" / "l1_claude_proto20.json"
CODE = ROOT / "results" / "l1_check_proto20.json"
OUT = ROOT / "results" / "l1_claude_proto20.html"
TIERS = (("easy", "Easy (up to 9 devices)"), ("medium", "Medium (10 to 19)"), ("hard", "Hard (20 or more)"))
EXTRA = """
.figs.four { grid-template-columns: repeat(4, minmax(0, 1fr)); }
@media (max-width: 900px) { .figs.four { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 520px) { .figs.four { grid-template-columns: 1fr; } }
figure.ref figcaption { color: var(--accent); }
.said { font-size: 0.9rem; color: var(--fg); border-left: 3px solid var(--line); padding: 2px 0 2px 10px; margin: 8px 0; }
.nums { font-size: 0.86rem; color: var(--muted); }
.better { color: var(--good, #1a7f37); font-weight: 600; }
.worse { color: var(--bad, #b42318); font-weight: 600; }
"""


def gallery_png(cid: str) -> Path:
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            if rec["id"] == cid:
                return index.parent / rec["png"]
    return ROOT / "missing.png"


def fig(path: Path, caption: str, ref: bool = False) -> str:
    cls = ' class="ref"' if ref else ""
    return (f'<figure{cls}><figcaption>{html.escape(caption)}</figcaption><div class="sheet">'
            f'<img src="{img_src(path, True, "")}" alt="{html.escape(caption)}"></div></figure>')


def cmp(a: float, b: float) -> str:
    """Claude's number a against code-only's b (lower is better)."""
    if a < b:
        return f'<span class="better">{a:g}</span>'
    if a > b:
        return f'<span class="worse">{a:g}</span>'
    return f"{a:g}"


def match(st: dict) -> str:
    if "netlist_matches" not in st:
        return "n/a"
    return "matches" if st["netlist_matches"] else f'<span class="worse">{len(st.get("mismatches") or [])} difference(s)</span>'


def exact(st: dict) -> str:
    if "exact" not in st:
        return "n/a"
    return "same circuit" if st["exact"] else '<span class="worse">differs</span>'


def ev(st: dict, key: str, fmt: str = "g") -> str:
    v = (st.get("evaluation") or {}).get(key)
    return "n/a" if v is None else format(v, fmt)


def hints(st: dict) -> str:
    h = (st.get("evaluation") or {}).get("hints") or {}
    return ", ".join(f"{k} {v}" for k, v in sorted(h.items())) or "none"


def tot(rows, get, key) -> float:
    return sum((get(r).get("evaluation") or {}).get(key, 0) for r in rows)


def main() -> None:
    cl = json.loads(CLAUDE.read_text(encoding="utf-8"))
    code = {r["circuit"]: r for r in json.loads(CODE.read_text(encoding="utf-8"))["per_circuit"]}
    rows = cl["per_circuit"]
    by_tier, sections = [], []
    for tier, label in TIERS:
        rs = [r for r in rows if r.get("tier") == tier]
        if not rs:
            continue
        p = sum(r["placed"]["problems"] for r in rs)
        c0 = sum(code[r["circuit"]]["l1"]["problems"] for r in rs)
        c1 = sum(r["claude"]["problems"] for r in rs)
        by_tier.append(f"<tr><td>{label}</td><td>{len(rs)}</td><td>{p:g}</td><td>{c0:g}</td>"
                       f"<td>{cmp(c1, c0)}</td><td>{sum(r['grid_kept'] for r in rs)}</td></tr>")
        cards = []
        for r in rs:
            cid = r["circuit"]
            k = code[cid]
            name = re.sub(r"^\S+ #\d+ \S+ ", "", r["name"])
            calls = ", ".join(f"{t} {n}" for t, n in r["calls"].items())
            m = r["meta"]
            said = html.escape(str(r.get("finished") or "(did not call finish)"))
            nums = (f"Weighted problems: placed {r['placed']['problems']:g} · code-only {k['l1']['problems']:g} · "
                    f"Claude {cmp(r['claude']['problems'], k['l1']['problems'])}. "
                    f"Rubric: code-only {k['l1']['rubric']:.3f} · Claude {r['claude']['rubric']:.3f}. "
                    f"Claude kept the placement's grid: {'yes' if r['grid_kept'] else 'no'}. "
                    f"Tools: {calls}; {r['kept_steps']} kept steps, {m.get('turns')} turns, {m.get('wall_s')} s. "
                    f"Netlist read back from the drawing: placed {match(r['placed'])} · code-only {match(k['l1'])} · "
                    f"Claude {match(r['claude'])}. "
                    f"Graph match (stage 6): placed {exact(r['placed'])} · code-only {exact(k['l1'])} · "
                    f"Claude {exact(r['claude'])}. "
                    f"Detour ratio (stage 4): placed {ev(r['placed'], 'detour_ratio')} · code-only "
                    f"{ev(k['l1'], 'detour_ratio')} · Claude {ev(r['claude'], 'detour_ratio')}; hints left: "
                    f"code-only {hints(k['l1'])} · Claude {hints(r['claude'])}."
                    + (" Claude's session replayed from the cache." if r.get("cached") else ""))
            diffs = r["claude"].get("mismatches") or []
            if diffs:
                nums += "<br>Claude's drawing differs from the netlist: " + "; ".join(html.escape(x) for x in diffs[:4])
            cards.append(f"""
    <article class="pair" id="c-{cid}">
      <header class="pair-head"><span class="rule-chip">{r['devices']}</span>
        <div class="pair-title"><h3>{cid} · {html.escape(name)}</h3><p class="nums">{nums}</p></div></header>
      <div class="figs four">{fig(gallery_png(cid), "Original", True)}{fig(ROOT / "results" / "runs" / "l1_check_proto20" / f"{cid}_placed.png", "Placed")}{fig(ROOT / "results" / "runs" / "l1_check_proto20" / f"{cid}_l1.png", "Code-only L1")}{fig(ROOT / "results" / "runs" / "l1_claude_proto20" / f"{cid}_claude.png", "Claude L1")}</div>
      <p class="said"><strong>Claude:</strong> {said}</p>
    </article>""")
        sections.append(f"<h2>{label}</h2>\n<div class=\"grid\" style=\"grid-template-columns: 1fr\">{''.join(cards)}</div>")
    t = cl["totals"]
    errors = "".join(f"<li>{html.escape(c)}: {html.escape(e[:300])}</li>" for c, e in cl.get("errors", {}).items())
    page = f"""<title>Claude L1 Agent</title>
<meta name="claude:viewport-fit-sides" content="cover">
{FONTS}
<style>
{STYLE}{EXTRA}</style>
<main>
  <header class="intro">
    <h1>Claude L1 Agent</h1>
    <p>Claude runs the L1 stage itself. Through seven tools it looks at the drawing and its numbers, tries edit batches
      (the code applies, re-routes and measures them on a copy), looks at pictures, reads the netlist back, keeps,
      reverts and decides when to stop. The code refuses only what is wrong: broken connectivity, more shorts or more
      symmetry or grouping faults than at the start, or edits that are not geometric. Same placement and router as
      the code-only agent; the code-only column is the default run (whose gate also keeps the grid, takes stage 4's
      hints, puts stage 6's shorts first and counts crowding in its tie-break). Claude's <code>look</code> gives it
      the same: the verifier's shorts first, the problems, stage 4's hints, and the crowding measures in its numbers.</p>
  </header>
  <table class="totals"><thead><tr><th>On the 20</th><th>Circuits</th><th>Placed</th><th>Code-only L1</th><th>Claude L1</th><th>Claude kept the grid</th></tr></thead>
  <tbody>{''.join(by_tier)}
  <tr><td><strong>All</strong></td><td>{t['circuits']}</td><td>{t['placed']:g}</td><td>{t['code_only_l1']:g}</td><td>{cmp(t['claude'], t['code_only_l1'])}</td><td>{t['grid_kept']}</td></tr></tbody></table>
  <p class="nums">Re-evaluated with the stand-ins for stage 1 (parser), 4 (evaluation heuristics) and 6 (typed graph
    match): graph match with the original on placed {sum(bool(r['placed'].get('exact')) for r in rows)}, code-only
    {sum(bool(code[r['circuit']]['l1'].get('exact')) for r in rows)}, Claude {sum(bool(r['claude'].get('exact')) for r in rows)} of {len(rows)}.
    Stage 4 over the 20 (placed / code-only / Claude): congested tiles {tot(rows, lambda r: r['placed'], 'congested_tiles'):g} /
    {tot(rows, lambda r: code[r['circuit']]['l1'], 'congested_tiles'):g} / {tot(rows, lambda r: r['claude'], 'congested_tiles'):g};
    pairs off their axis {tot(rows, lambda r: r['placed'], 'axis_offsets'):g} / {tot(rows, lambda r: code[r['circuit']]['l1'], 'axis_offsets'):g} /
    {tot(rows, lambda r: r['claude'], 'axis_offsets'):g}; stage regions overlapping {tot(rows, lambda r: r['placed'], 'stage_overlaps'):g} /
    {tot(rows, lambda r: code[r['circuit']]['l1'], 'stage_overlaps'):g} / {tot(rows, lambda r: r['claude'], 'stage_overlaps'):g};
    nets taking a long way round {sum(((r['placed'].get('evaluation') or {}).get('hints') or {}).get('detour', 0) for r in rows)} /
    {sum(((code[r['circuit']]['l1'].get('evaluation') or {}).get('hints') or {}).get('detour', 0) for r in rows)} /
    {sum(((r['claude'].get('evaluation') or {}).get('hints') or {}).get('detour', 0) for r in rows)}.
    Claude's sessions replayed from the cache: {sum(bool(r.get('cached')) for r in rows)} of {len(rows)}.</p>
  <p class="nums">Netlist read back from the drawing (stage 6, geometry only) matches the original: placed
    {sum(bool(r['placed'].get('netlist_matches')) for r in rows)}, code-only {sum(bool(code[r['circuit']]['l1'].get('netlist_matches')) for r in rows)},
    Claude {sum(bool(r['claude'].get('netlist_matches')) for r in rows)} of {len(rows)}.
    Rubric after L1: code-only {t['rubric_code_only']:.3f}, Claude {t['rubric_claude']:.3f}. Connectivity verified on
    {t['verify_ok']} of {t['circuits']}. Claude Code's cost estimate {t['cost_estimate_usd']:.2f} USD (on the subscription, not billed per call).
    Weighted problems: an overlap 4, a wire through a part or two nets touching 3, a name tag on a pin 2, a crossing or a name in the way 1.
    Green: Claude lower than code-only; red: higher.</p>
  {f'<p>Errors:</p><ul>{errors}</ul>' if errors else ''}
  {''.join(sections)}
  <p class="foot">Built by <code>scripts/reports/make_l1_claude_page.py</code> from <code>results/l1_claude_proto20.json</code> and
    <code>results/l1_check_proto20.json</code>; each session's tool calls are in <code>results/runs/l1_claude_proto20/&lt;id&gt;_session.json</code>.</p>
</main>
"""
    OUT.write_text(standalone(page), encoding="utf-8")
    print(OUT, f"{OUT.stat().st_size / 1e6:.1f} MB", len(rows), "circuits")


if __name__ == "__main__":
    main()
