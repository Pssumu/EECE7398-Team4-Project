"""
Remove loops a net's own wires make (2026-12-07).

    tidy(n, layout) -> Layout: the same drawing with every same-net wire loop opened

The router joins a net pin to pin (agents/loop/mocks.py), so two paths of one net can cross or
touch and close a loop: ag-86's tail node drew a small box above M1. Such a loop is never needed.
For each net whose wires (split at every point where they meet) hold a cycle, one edge of a cycle
is removed at a time: the one that leaves the shortest wiring, then the fewest corners, after
dropping the dangling ends that reach no terminal (a pin, port, label, wire end or rail point of the
net). Connectivity stays as it was; nets without a loop are left untouched.

A net that is a bar of pins at one height plus one pin above or below the bar is redrawn as one
straight bar and one straight drop onto it (_tee), when that is clear and no longer: the router's
two pin-to-pin L shapes left a staggered step under ag-92's pair.
"""
from __future__ import annotations

import copy
from collections import defaultdict

from agents.ir import Layout, Netlist, Wire


def _on(p, a, b) -> bool:
    return (a[0] == b[0] == p[0] and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])) or \
        (a[1] == b[1] == p[1] and min(a[0], b[0]) <= p[0] <= max(a[0], b[0]))


def _graph(segs):
    """Nodes at every end, corner and meeting point; edges between neighbouring nodes on a segment."""
    pts = {p for s in segs for p in s}
    for a, b in segs:
        for c, d in segs:
            if a[0] == b[0] and c[1] == d[1]:          # vertical a-b, horizontal c-d
                x, y = a[0], c[1]
                if min(a[1], b[1]) <= y <= max(a[1], b[1]) and min(c[0], d[0]) <= x <= max(c[0], d[0]):
                    pts.add((x, y))
    edges = set()
    for a, b in segs:
        on = sorted(p for p in pts if _on(p, a, b))
        edges |= {(u, v) for u, v in zip(on, on[1:])}
    return edges


def _prune(edges, terminals):
    edges = set(edges)
    while True:
        deg = defaultdict(int)
        for u, v in edges:
            deg[u] += 1
            deg[v] += 1
        loose = {e for e in edges if any(deg[p] == 1 and p not in terminals for p in e)}
        if not loose:
            return edges
        edges -= loose


def _parts(edges) -> int:
    par = {}

    def f(x):
        par.setdefault(x, x)
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for u, v in edges:
        par[f(u)] = f(v)
    return len({f(x) for x in list(par)})


def _corners(edges) -> int:
    nbr = defaultdict(set)
    for u, v in edges:
        nbr[u].add(v)
        nbr[v].add(u)
    return sum(1 for p, q in nbr.items() if len(q) == 2 and len({x[0] for x in q} | {p[0]}) > 1
               and len({x[1] for x in q} | {p[1]}) > 1)


def _length(edges) -> int:
    return sum(abs(u[0] - v[0]) + abs(u[1] - v[1]) for u, v in edges)


def _cyclic(edges) -> bool:
    nodes = {p for e in edges for p in e}
    return len(edges) > len(nodes) - _parts(edges)


def _paths(edges):
    """The edges as polylines between nodes that are not plain pass-throughs."""
    nbr = defaultdict(set)
    for u, v in edges:
        nbr[u].add(v)
        nbr[v].add(u)
    stops = {p for p, q in nbr.items() if len(q) != 2}
    left = {frozenset(e) for e in edges}
    out = []
    for start in sorted(stops) + sorted(nbr):
        for nxt in sorted(nbr[start]):
            if frozenset((start, nxt)) not in left:
                continue
            path = [start, nxt]
            left.discard(frozenset((start, nxt)))
            while path[-1] not in stops and path[-1] != start:
                cur = path[-1]
                step = next((q for q in sorted(nbr[cur]) if frozenset((cur, q)) in left), None)
                if step is None:
                    break
                left.discard(frozenset((cur, step)))
                path.append(step)
            simple = [path[0]]                          # drop points in the middle of a straight run
            for i in range(1, len(path) - 1):
                a, b, c = simple[-1], path[i], path[i + 1]
                if not ((a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1])):
                    simple.append(b)
            simple.append(path[-1])
            out.append(simple)
    return out


def _cuts(seg, box) -> bool:
    """Does an axis-parallel segment run through the open box?"""
    (ax, ay), (bx, by) = seg
    x0, y0, x1, y1 = box
    if ay == by:
        return y0 < ay < y1 and max(min(ax, bx), x0) < min(max(ax, bx), x1)
    return x0 < ax < x1 and max(min(ay, by), y0) < min(max(ay, by), y1)


def _meets(s, t) -> bool:
    """Do two axis-parallel segments share any point?"""
    (a, b), (c, d) = s, t
    return max(min(a[0], b[0]), min(c[0], d[0])) <= min(max(a[0], b[0]), max(c[0], d[0])) and \
        max(min(a[1], b[1]), min(c[1], d[1])) <= min(max(a[1], b[1]), max(c[1], d[1]))


def _tee(n: Netlist, layout: Layout, net: str, terminals: set, others: list, boxes: list):
    """A net of a bar of pins at one height plus one pin above or below the bar's span: one straight
    bar and one straight drop onto it (a tail source under its pair, ag-92), when both lines are
    clear of every symbol and of every other net's wires and pins. None otherwise."""
    pts = sorted(terminals)
    for c in pts:
        bar = [p for p in pts if p != c]
        if len(bar) < 2 or len({y for _, y in bar}) != 1:
            continue
        y = bar[0][1]
        xl, xr = min(x for x, _ in bar), max(x for x, _ in bar)
        if c[1] == y or not xl < c[0] < xr:
            continue
        lines = [((xl, y), (xr, y)), (c, (c[0], y))]
        if any(_cuts(s, b) for s in lines for b in boxes):
            continue
        if any(_meets(s, t) for s in lines for t in others):
            continue
        return [Wire(net, [(xl, y), (xr, y)]), Wire(net, [c, (c[0], y)])]
    return None


def tidy(n: Netlist, layout: Layout) -> Layout:
    from agents.loop.mocks import _boxes, visible_pins
    by_net = defaultdict(list)
    for w in layout.wires:
        by_net[w.net].append(w)
    pins = visible_pins(n, layout)
    changed = {}
    for net, ws in by_net.items():
        segs = [(tuple(a), tuple(b)) for w in ws for a, b in zip(w.points, w.points[1:]) if tuple(a) != tuple(b)]
        edges = _graph(segs)
        rails = [r for r in layout.rails if r.net == net]
        named = [q for q in [*layout.ports, *layout.labels] if q.net == net]
        own = {tuple(pos) for _, _, pos in pins.get(net, [])}
        if not rails and not named and len(own) >= 3:
            others = [(tuple(a), tuple(b)) for w in layout.wires if w.net != net for a, b in zip(w.points, w.points[1:])]
            others += [(pos, pos) for m, ps in pins.items() if m != net for _, _, pos in ps]
            others += [((q.x, q.y), (q.x, q.y)) for q in [*layout.ports, *layout.labels] if q.net != net]
            others += [((r.x_min, r.y), (r.x_max, r.y)) for r in layout.rails if r.net != net]
            tee = _tee(n, layout, net, own, others, [b for _, b in _boxes(n, layout)])
            if tee is not None and _length(_graph([(w.points[0], w.points[-1]) for w in tee])) <= _length(edges):
                changed[net] = tee
                continue
        if not _cyclic(edges):
            continue
        terminals = {tuple(w.points[0]) for w in ws} | {tuple(w.points[-1]) for w in ws}
        terminals |= own | {(q.x, q.y) for q in named}
        terminals |= {p for e in edges for p in e if any(p[1] == r.y and r.x_min <= p[0] <= r.x_max for r in rails)}
        parts = _parts(edges)
        while _cyclic(edges):
            best = None
            for e in sorted(edges):
                rest = _prune(edges - {e}, terminals)
                if _parts(rest) != parts or not terminals & {p for x in rest for p in x} >= \
                        terminals & {p for x in edges for p in x}:
                    continue
                key = (_length(rest), _corners(rest), e)
                if best is None or key < best[0]:
                    best = (key, rest)
            if best is None:
                break
            edges = best[1]
        changed[net] = [Wire(net, [tuple(p) for p in path]) for path in _paths(edges)]
    if not changed:
        return layout
    out = copy.copy(layout)
    out.wires = [w for w in layout.wires if w.net not in changed] + [w for net in sorted(changed) for w in changed[net]]
    return out
