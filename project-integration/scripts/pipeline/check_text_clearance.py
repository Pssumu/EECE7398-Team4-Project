"""
Do the names in our stand-in pictures keep clear of the drawing? Before (the fixed text spots used
until 2026-12-01) and after (agents/loop/text_place.py picks the spot), on all 189 gallery layouts,
each routed by the stand-in router as the loop does.

Both are measured on the drawn picture itself: every text's box as matplotlib lays it out, in grid
units, tested against the same things (wires, rails, symbol boxes, dots, other names) with the same
spacing (text_place.CLEAR, NAME_CLEAR). For "after" it also checks that each drawn text lies inside
the box the code planned for it, i.e. that the Level 1 count "text_clashes" describes the picture.

    python scripts/pipeline/check_text_clearance.py           -> results/text_clearance.json,
                                                         pictures for the review page in results/runs/text_clearance/
No model calls.
"""
from __future__ import annotations

import json
import statistics as st
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval.gallery_adapter import load_gallery  # noqa: E402
from agents.eval.judge_calibration import dataset_circuits  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.loop.text_place import FONT, Text, hits, obstacles, place_text, text_clashes  # noqa: E402

OUT = ROOT / "results" / "text_clearance.json"
PICS = ROOT / "results" / "runs" / "text_clearance"
MEASURE_TOL = 0.01         # grid units (0.1 px at grid 10): how far a box measured on the picture may be off.
                           # ISSUES_CN I-04: the transform round trip gives 2.299999999999997 for 2.3 (ag-1170)
                           # and a glyph can be ~0.008 wider than text_size says (ag-146); a text exactly CLEAR
                           # from a wire or dot then counted as a clash on the picture but not in the metric.
REVIEW_WORST = 8           # pictures kept for the review page: the most clashes before, ...


def drawn(fig, ax, kinds: list[tuple[str, str]]) -> list[Text]:
    """The texts as drawn: (kind, owner) given in drawing order, boxes from matplotlib's layout."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    assert len(ax.texts) == len(kinds), (len(ax.texts), len(kinds))
    out = []
    for t, (kind, owner) in zip(ax.texts, kinds):
        e = t.get_window_extent(r)
        (x0, y0), (x1, y1) = inv.transform([(e.x0, e.y0), (e.x1, e.y1)])
        out.append(Text(kind, owner, t.get_text(), (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))))
    return out


def fixed_kinds(n, layout):
    """Drawing order of the texts in MockEnv(text="fixed"): rails, device names, net labels, ports."""
    types = {d.id: d.type for d in n.devices}
    return ([("rail", r.net) for r in layout.rails]
            + [("device", p.device) for p in layout.placements if p.device in types]
            + [("net", lb.net) for lb in layout.labels] + [("port", p.net) for p in layout.ports])


def clashes(texts: list[Text], obs) -> list[tuple[Text, list[str]]]:
    """Clashes of the measured boxes, each shrunk by MEASURE_TOL (a miss by less than that is not counted)."""
    out = []
    for i, t in enumerate(texts):
        x0, y0, x1, y1 = t.box
        box = (x0 + MEASURE_TOL, y0 + MEASURE_TOL, x1 - MEASURE_TOL, y1 - MEASURE_TOL)
        h = hits(box, obs, texts[:i] + texts[i + 1:])
        if h:
            out.append((t, h))
    return out


def what(h: str) -> str:
    return "name" if " name " in h else h.split()[0]


def tally(found):
    kinds = Counter(t.kind for t, _ in found)
    touched = Counter(w for _, hs in found for w in {what(h) for h in hs})
    beyond_box = sum(1 for _, hs in found if {what(h) for h in hs} != {"symbol"})   # not only a symbol's box
    return dict(kinds), dict(touched), beyond_box


def main() -> None:
    import matplotlib.pyplot as plt
    t0 = time.time()
    old, new = MockEnv(text="fixed"), MockEnv()
    PICS.mkdir(parents=True, exist_ok=True)
    rows, overshoot, sizes, old_em = [], 0.0, [], []
    sets = {rec["id"]: index.parent.name for index in (ROOT / "datasets").glob("*/index.json")
            for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]}
    agg = {"before": [], "after": []}
    for cid, path in dataset_circuits():
        n, layout, _ = load_gallery(path)
        layout = new.route(n, layout)
        obs = obstacles(n, layout)

        fig, ax = old.draw(n, layout)                 # before: the fixed spots, measured as drawn
        before_texts = drawn(fig, ax, fixed_kinds(n, layout))
        plt.close(fig)
        heights = [t.box[3] - t.box[1] for t in before_texts if t.kind in ("net", "device", "rail")]
        if heights:                                    # 8 pt text, in grid units (layout box ~0.98 em)
            old_em.append(st.median(heights) / 0.98)
        before = clashes(before_texts, obs)

        planned = place_text(n, layout, obs)           # after: the code's spots ...
        fig, ax = new.draw(n, layout)                  # ... and the picture drawn from them
        after_texts = drawn(fig, ax, [(t.kind, t.owner) for t in planned])
        sizes.append(tuple(round(v) for v in fig.get_size_inches() * fig.dpi))
        for p, d in zip(planned, after_texts):         # the drawing stays inside the plan
            overshoot = max(overshoot, p.box[0] - d.box[0], p.box[1] - d.box[1],
                            d.box[2] - p.box[2], d.box[3] - p.box[3])
        after = clashes(after_texts, obs)
        assert len(after) == len(text_clashes(n, layout)), cid      # the metric counts the same
        agg["before"] += before
        agg["after"] += after
        beyond = sum(1 for _, hs in before if {what(h) for h in hs} != {"symbol"})
        rows.append({"circuit": cid, "set": sets[cid], "devices": len(layout.placements), "names": len(planned),
                     "before": len(before), "before_beyond_symbol_box": beyond, "after": len(after),
                     "after_detail": [{"kind": t.kind, "text": t.text, "touches": h} for t, h in after]})
        fig.savefig(PICS / f"{cid}_after.png", dpi=fig.dpi)   # kept only for the review page (below)
        old.render(n, layout, str(PICS / f"{cid}_before.png"))

    keep = {r["circuit"] for r in sorted(rows, key=lambda r: -r["before"])[:REVIEW_WORST]}
    keep |= {r["circuit"] for r in rows if r["after"]}
    for f in PICS.glob("*.png"):
        if f.stem.rsplit("_", 1)[0] not in keep:
            f.unlink()

    names = sum(r["names"] for r in rows)
    kb, wb, bb = tally(agg["before"])
    ka, wa, ba = tally(agg["after"])
    report = {
        "_about": "Names (rail, port, device, net) closer than CLEAR to a wire, rail, symbol box or dot, "
                  "or closer than NAME_CLEAR to another name, in the stand-in picture of each of the 189 "
                  "gallery layouts (routed by the stand-in router). before: MockEnv(text='fixed'), the "
                  "drawing until 2026-12-01; after: MockEnv() with agents/loop/text_place.py. Both "
                  "measured on the drawn text. scripts/pipeline/check_text_clearance.py, no model calls.",
        "circuits": len(rows), "names": names,
        "before": {"names_clashing": len(agg["before"]), "circuits_with_a_clash": sum(r["before"] > 0 for r in rows),
                   "names_on_a_wire_dot_or_name": bb,
                   "circuits_with_one": sum(r["before_beyond_symbol_box"] > 0 for r in rows),
                   "by_kind": kb, "touching": wb},
        "after": {"names_clashing": len(agg["after"]), "circuits_with_a_clash": sum(r["after"] > 0 for r in rows),
                  "names_on_a_wire_dot_or_name": ba, "by_kind": ka, "touching": wa},
        "old_text_size_grid_units": {"min": round(min(old_em), 2), "median": round(st.median(old_em), 2),
                                     "max": round(max(old_em), 2), "new": FONT},
        "new_picture_px": {"min": min(sizes), "median_width": st.median(w for w, _ in sizes),
                           "max": max(sizes)},
        "drawn_outside_plan_max_grid_units": round(overshoot, 4),
        "review_pictures": sorted(keep),
        "seconds": round(time.time() - t0, 1),
        "per_circuit": rows,
    }
    OUT.write_text(json.dumps(report, indent=1), encoding="utf-8")
    show = {k: v for k, v in report.items() if k != "per_circuit"}
    print(json.dumps(show, indent=1))
    print("still clashing:", [(r["circuit"], r["after"]) for r in rows if r["after"]])


if __name__ == "__main__":
    main()
