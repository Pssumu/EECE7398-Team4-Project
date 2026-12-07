"""
Short supply rails at delivery (2026-12-07).

    trim_rails(n, layout) -> Layout: each rail cut to its contacts plus RAIL_PAD on each side

Placement draws a rail across the whole drawing (agents/place/initial.ground), which the router
needs: a pin drops straight onto it. Once routed, a rail only has to reach the points that touch
it, as in the textbook: one contact gets a short bar (Razavi's V_DD in ag-177), two get a bar a
little past both (ag-309). Delivery tries the trimmed drawing first and keeps the full rail when the
trimmed one fails acceptance (deliver_schematic.py), so L1 and L2 are unchanged. A rail is not cut
when that leaves more names touching something (the rail's name moves in beside the drawing and
can push a port's name onto a wire: ag-177).
"""
from __future__ import annotations

import copy

from agents.ir import Layout, Netlist, Rail

RAIL_PAD = 1          # grid beyond the outermost contact


MAX_PAD = 8           # longest extra reach tried on each side before keeping the full rail


def trim_rails(n: Netlist, layout: Layout) -> Layout:
    from agents.loop.mocks import visible_pins
    pins = visible_pins(n, layout)
    limit = _clashes(n, layout)
    cur = layout
    for k, r in enumerate(layout.rails):
        xs = [x for w in layout.wires if w.net == r.net for x, y in w.points
              if y == r.y and r.x_min <= x <= r.x_max]
        xs += [pos[0] for _, _, pos in pins.get(r.net, []) if pos[1] == r.y and r.x_min <= pos[0] <= r.x_max]
        xs += [q.x for q in [*layout.ports, *layout.labels] if q.net == r.net and q.y == r.y
               and r.x_min <= q.x <= r.x_max]
        if not xs:
            continue
        lo, hi = min(xs), max(xs)
        # shortest first; on a tie the right end grows first (the rail's name sits there)
        pads = sorted(((a, b) for a in range(RAIL_PAD, MAX_PAD + 1) for b in range(RAIL_PAD, MAX_PAD + 1)),
                      key=lambda ab: (ab[0] + ab[1], ab[0]))
        for a, b in pads:
            x0, x1 = max(r.x_min, lo - a), min(r.x_max, hi + b)
            if (x0, x1) == (r.x_min, r.x_max):
                break
            cand = copy.copy(cur)
            cand.rails = list(cur.rails)
            cand.rails[k] = Rail(r.net, r.y, x0, x1)
            if _clashes(n, cand) <= limit:
                cur = cand
                break
    return cur


def _clashes(n: Netlist, layout: Layout) -> int:
    from circuitviz.formal_svg import port_text_fits
    from circuitviz.quality import labels
    try:            # placed as render_svg places them (a port's name within reach of its circle)
        fits = lambda v, b, x, y: port_text_fits(v, b, x, y, layout.grid)   # noqa: E731
        return len(labels(n, layout, port_fits=fits)[1])
    except ValueError:
        return 10 ** 6
