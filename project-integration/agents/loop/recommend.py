"""
Stand-in for the improvement recommendations of Yaohui's evaluation step (proposal stage 4): what
hurts readability in a routed layout, item by item, each grounded in device and net names and
located, so the L1 agent knows what to fix and where.

    recommend(n, layout) -> [Critique]     rule "L1.<kind>", most severe first

Kinds (the hard Level 1 metrics of MockEnv.metrics, item by item, plus long wires):
  overlap    two symbols overlap                          targets [device, device]
  through    a wire passes through a symbol               [device, net]
  contact    wires of two nets touch or run on each other [net, net]   (reads as a short)
  crossing   wires of two nets cross                      [net, net]
  label      a name tag sits on another net's pin or tag  [net, net]
  text       a name touches a wire, symbol, dot or name   [device or net]
  long       a wire runs more than 25 grid units in one straight line (R13's long wire)   [net]
  jog        a wire between two pins bends only because the pins are a little offset (at most
             JOG units across, more than that along) and one of the two parts can move by the offset
             without touching another part: lining the parts up makes it straight,
             with fewer bends and a shorter wire (added 2026-12-02 after ag-394)   [net, device, device]
Items of one kind on the same names are merged, with their places listed; the counts add up to
the metric (tests/test_l1.py checks this). Long wires and jogs are not counted problems: they only
point at a shorter, simpler drawing (the soft metrics).
"""
from __future__ import annotations

from itertools import combinations

from agents.ir import Layout, Netlist, Placement, bbox
from agents.loop.interfaces import Critique
from agents.loop.mocks import _boxes, _contact, _cross, _on, _segments, _through, visible_pins
from agents.loop.text_place import text_clashes

WEIGHT = {"overlap": 4.0, "through": 3.0, "contact": 3.0, "label": 2.0, "crossing": 1.0, "text": 1.0,
          "long": 0.5, "jog": 0.5}
METRIC = {"overlap": "device_overlaps", "through": "through_symbols", "contact": "net_contacts",
          "label": "label_clashes", "crossing": "crossings", "text": "text_clashes"}
LONG = 25
JOG = 3


def _crossing_point(s, t):
    (a, b), (c, d) = s, t
    return (c[0], a[1]) if a[1] == b[1] else (a[0], c[1])


def _contact_point(s, t):
    (a, b), (c, d) = s, t
    for p, (u, v) in ((a, t), (b, t), (c, s), (d, s)):
        if _on(p, u, v):
            return p
    return a


def bends(points) -> int:
    """Direction changes along a wire."""
    dirs = [(b[0] > a[0]) - (b[0] < a[0]) + 2 * ((b[1] > a[1]) - (b[1] < a[1]))
            for a, b in zip(points, points[1:]) if a != b]
    return sum(d != e for d, e in zip(dirs, dirs[1:]))


def _can_shift(n: Netlist, layout: Layout, pl: dict, dev: str, dx: int, dy: int) -> bool:
    types = {d.id: d.type for d in n.devices}
    q = pl[dev]
    box = bbox(Placement(dev, q.x + dx, q.y + dy, q.rotation, q.mirror), types[dev])
    return not any(box[0] <= b[2] and b[0] <= box[2] and box[1] <= b[3] and b[1] <= box[3]   # touching counts
                   for j, o in pl.items() if j != dev and j in types for b in [bbox(o, types[j])])


def jogs(n: Netlist, layout: Layout) -> list[tuple[str, str, str, tuple, tuple]]:
    """(net, device at one end, device at the other, end, end) for every wire that only bends
    because its two pins are slightly offset."""
    at = {}
    for net, ps in visible_pins(n, layout).items():
        for dev, _, pos in ps:
            at[(net, pos)] = dev
    pl = {q.device: q for q in layout.placements}
    out = []
    for w in layout.wires:
        a, b = w.points[0], w.points[-1]
        da, db = at.get((w.net, a)), at.get((w.net, b))
        if da is None or db is None or da == db or bends(w.points) == 0:
            continue
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        small, big = min(dx, dy), max(dx, dy)
        if not (1 <= small <= JOG and big > small):
            continue
        # two parts on one row joined with a small vertical offset (a gate to a drain): the offset is
        # the symbols' own shape, and lining them up would lift one off its row; same for a column
        if (dy == small and pl[da].y == pl[db].y) or (dx == small and pl[da].x == pl[db].x):
            continue
        # fixable only if one of the two parts can move by the offset without hitting another part
        # (a tail under its pair, joined in a T, cannot: it would run into the pair)
        shift = (b[0] - a[0], 0) if dx == small else (0, b[1] - a[1])
        if not any(_can_shift(n, layout, pl, dev, sign * shift[0], sign * shift[1])
                   for dev, sign in ((da, 1), (db, -1))):
            continue
        out.append((w.net, da, db, a, b))
    return out


def _what(h: str) -> str:
    kind, _, rest = h.partition(" ")
    if " name " in h:
        k, _, text = h.partition(" name ")
        return f"the {k} name {text}"
    return {"wire": "a wire", "symbol": "a symbol", "dot": "a junction dot or port circle"}.get(kind, h)


def issues(n: Netlist, layout: Layout) -> list[tuple[str, tuple[str, ...], tuple]]:
    """(kind, targets, where) for every single Level 1 problem; where = a point or a box."""
    out = []
    segs = _segments(layout)
    boxes = _boxes(n, layout)
    for (da, p), (db, q) in combinations(boxes, 2):
        if max(p[0], q[0]) < min(p[2], q[2]) and max(p[1], q[1]) < min(p[3], q[3]):
            out.append(("overlap", tuple(sorted((da, db))), (max(p[0], q[0]), max(p[1], q[1]))))
    for net, a, b in segs:
        for dev, box in boxes:
            if _through(a, b, box):
                out.append(("through", (dev, net), (a, b)))
    for (na, a, b), (nb, c, d) in combinations(segs, 2):
        if na == nb:
            continue
        pair = tuple(sorted((na, nb)))
        if _cross((a, b), (c, d)):
            out.append(("crossing", pair, _crossing_point((a, b), (c, d))))
        if _contact((a, b), (c, d)):
            out.append(("contact", pair, _contact_point((a, b), (c, d))))
    tags = [(x.net, (x.x, x.y)) for x in [*layout.labels, *layout.ports]]
    pins = [(net, pos) for net, ps in visible_pins(n, layout).items() for _, _, pos in ps]
    for net, pos in tags:
        for o, q in tags + pins:
            if q == pos and o != net:
                out.append(("label", (net, o), pos))
    for t, hit in text_clashes(n, layout):
        out.append(("text", (t.owner,), (t.kind, t.text, tuple(sorted({_what(h) for h in hit})))))
    for w in layout.wires:
        for a, b in zip(w.points, w.points[1:]):
            if abs(b[0] - a[0]) + abs(b[1] - a[1]) > LONG:
                out.append(("long", (w.net,), (a, b)))
    for net, da, db, a, b in jogs(n, layout):
        out.append(("jog", (net, da, db), (a, b)))
    return out


def _where(kind: str, places: list) -> str:
    if kind == "text":
        k, text, what = places[0]
        return f"the {k} name {text} touches {', '.join(what)}"
    fmt = lambda p: (f"from {p[0]} to {p[1]}" if kind in ("through", "long", "jog")       # noqa: E731
                     else f"at {p}")
    shown = "; ".join(fmt(p) for p in places[:4])
    return shown + (f"; and {len(places) - 4} more" if len(places) > 4 else "")


MESSAGE = {
    "overlap": lambda t: f"{t[0]} and {t[1]} overlap",
    "through": lambda t: f"a wire of {t[1]} passes through {t[0]}",
    "contact": lambda t: f"wires of {t[0]} and {t[1]} touch (looks like a short)",
    "crossing": lambda t: f"wires of {t[0]} and {t[1]} cross",
    "label": lambda t: f"the name tag of {t[0]} sits on a pin or tag of {t[1]}",
    "text": lambda t: f"the name of {t[0]} is in the way",
    "long": lambda t: f"a wire of {t[0]} runs more than {LONG} grid units",
    "jog": lambda t: f"the wire of {t[0]} between {t[1]} and {t[2]} bends only because their pins are slightly offset; line them up",
}


def recommend(n: Netlist, layout: Layout, s=None) -> list[Critique]:
    merged: dict[tuple, list] = {}
    for kind, targets, where in issues(n, layout):
        merged.setdefault((kind, targets), []).append(where)
    out = []
    for (kind, targets), places in merged.items():
        count = len(places)
        msg = f"{MESSAGE[kind](targets)}: {_where(kind, places)}"
        if count > 1 and kind != "text":
            msg = f"{msg} ({count} places)"
        out.append(Critique(f"L1.{kind}", list(targets), msg, WEIGHT[kind] * count))
    return sorted(out, key=lambda c: (-c.severity, c.rule, c.targets))
