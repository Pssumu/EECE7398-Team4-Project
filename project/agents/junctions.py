"""The one shared rule for where a junction dot is drawn (geometry convention, decision 1 = B).

members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 2: the router, the renderer and the Layout-layer
verifier all call this one function; Layout gets no `junctions` field. The SVG-layer verifier does
NOT call it: it reads the dots actually drawn (project/acceptance/svg.py).

Rule: on one net, a point gets a dot when 3 or more arms meet there. Arms are the directions in
which a wire or rail leaves the point (a wire passing through gives 2, a wire ending there gives 1)
plus 1 for each visible pin anchored there. So
  - a T (a wire end or a visible pin on the middle of another wire or rail) gets a dot;
  - two wire ends meeting end to end (or a corner) get none;
  - a 4-way meeting gets one dot;
  - a wire split into collinear pieces gives the same arms, so the same dots; two wires of one
    net crossing in their middles count as a 4-way meeting (a dot), the same as when both are
    split there (Yaohui's answer to question 5, 2026-12-03);
  - wires of different nets never get a dot from each other (a crossing stays a crossing).
So two wires of one net can never cross without connecting (routers avoid such a crossing).

Based on Yaohui's circuitviz.alessio._junctions (members/Yeyaohui11/routing-schemdraw), which the
shared fixtures v0.1 were built with; the result is the same (tests/test_acceptance_fixtures.py).
Visible pins follow Placement.show_body (MOS body rule B + M1).
"""
from __future__ import annotations

from agents.ir import Layout, Netlist
from agents.loop.mocks import visible_pins


def net_segments(layout: Layout) -> dict[str, list[tuple[tuple[int, int], tuple[int, int]]]]:
    """net -> non-degenerate segments of its wires and rails."""
    segments: dict[str, list] = {}
    for w in layout.wires:
        segments.setdefault(w.net, []).extend((tuple(a), tuple(b)) for a, b in zip(w.points, w.points[1:]) if a != b)
    for r in layout.rails:
        if r.x_min != r.x_max:
            segments.setdefault(r.net, []).append(((r.x_min, r.y), (r.x_max, r.y)))
    return segments


def junctions(n: Netlist, layout: Layout) -> list[tuple[int, int]]:
    """Sorted grid points where a junction dot must be drawn."""
    pins = visible_pins(n, layout)
    found: set[tuple[int, int]] = set()
    for net, segs in net_segments(layout).items():
        terminals = [tuple(p) for _, _, p in pins.get(net, [])]
        candidates = {p for seg in segs for p in seg} | set(terminals)
        candidates |= {(p.x, p.y) for p in layout.ports if p.net == net}
        candidates |= {(p.x, p.y) for p in layout.labels if p.net == net}
        # two pieces of the net crossing in their middles: the same 4 arms as when both are split
        # there, so the same dot (Yaohui, YAOHUI_ALIGN_CN.md question 5, 2026-12-03)
        horiz = [(a, b) for a, b in segs if a[1] == b[1]]
        vert = [(a, b) for a, b in segs if a[0] == b[0]]
        for ha, hb in horiz:
            for va, vb in vert:
                x, y = va[0], ha[1]
                if min(ha[0], hb[0]) <= x <= max(ha[0], hb[0]) and min(va[1], vb[1]) <= y <= max(va[1], vb[1]):
                    candidates.add((x, y))
        for x, y in candidates:
            directions = set()
            for a, b in segs:
                if a[1] == b[1] == y and min(a[0], b[0]) <= x <= max(a[0], b[0]):
                    if min(a[0], b[0]) < x:
                        directions.add((-1, 0))
                    if max(a[0], b[0]) > x:
                        directions.add((1, 0))
                elif a[0] == b[0] == x and min(a[1], b[1]) <= y <= max(a[1], b[1]):
                    if min(a[1], b[1]) < y:
                        directions.add((0, -1))
                    if max(a[1], b[1]) > y:
                        directions.add((0, 1))
            arms = len(directions) + sum(p == (x, y) for p in terminals)
            if arms >= 3:
                found.add((x, y))
    return sorted(found)
