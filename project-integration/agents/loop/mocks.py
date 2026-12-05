"""
Stand-ins for the teammates' modules (plan step 4), good enough to run the loop end to end.

    MockEnv().route(n, layout)    L-shaped router (Yaohui's router later)
    MockEnv().metrics(n, layout)  Level 1 metrics, lower is better (Yaohui's metrics later)
    MockEnv().verify(n, layout)   per-net connectivity check, plus the netlist read back from the
                                  drawing and matched pin by pin (agents/verify: opens, shorts, hints)
    MockEnv().render(n, layout)   matplotlib drawing with textbook symbols (agents/loop/symbols.py;
                                  Yaohui's Schemdraw renderer later)

Router: per net, the attachment points are its visible pins (a MOS body only when drawn), its ports,
labels and rails. Points that carry the net's name (labels, ports, rails) count as joined already, as
on a printed schematic; the rest are joined greedily by the shortest connections (Kruskal). A rail is
reached by a vertical drop (and a run along the rail's line if the pin is beyond its end). Each
connection's path (MockEnv(router=...)):
  "maze"   (default with text="placed", since 2026-12-02): an L shape when one is clean (no symbol,
           no other net's wire, pin or name tag on it), otherwise a Manhattan maze search on the grid
           (agents/loop/maze.py, Lee's algorithm with A*): never through a symbol or its outline,
           along another net's wire or over its pins, tags, wire ends and bends; a crossing costs 1,
           a bend 0.4, a unit of length 0.1, so a wire leaves its pin outward. A drop to a rail
           that would hit something is searched the same way. Only if no path exists, the
           "detour" candidates.
  "detour" (default 2026-12-01 to 12-02): the L whose bend crosses fewer device
           bodies and other nets; when both L's hit something, also paths with a detour (one or two
           units beside either end, or halfway), so two nets do not run on one line: a wire through a
           symbol costs 3, touching another net's wire, pin or name tag 2, a crossing 1, and each
           extra bend and unit of length a little (detours of 1 to 3 units). Running on another net's wire is a routing
           problem, so the router avoids it instead of leaving it to the agents.
  "l":     the L whose bend crosses fewer device bodies and other nets (the router before
           2026-12-01; always used with text="fixed", so the old pictures are reproduced exactly).

Verify: every net's pins must be joined by that net's own wires, labels, ports and rails. Wires of
different nets touching or overlapping are not treated as shorts here; they are counted as the Level 1
metric "net_contacts" (Zhaoting's geometric extraction will judge them for real).

Text (MockEnv(text=...)):
  "placed" (default, since 2026-12-01): code picks where each name goes (agents/loop/text_place.py),
           text is sized in grid units (same size relative to the symbols in every circuit), and the
           Level 1 metric "text_clashes" counts names still closer than CLEAR to a wire, rail, symbol,
           dot or another name; the gate treats it as hard (never above the start).
  "fixed":  the drawing as before 2026-12-01, byte for byte (fixed spots, fixed point sizes) and no
           text_clashes count. Keep it for replaying the earlier model runs from the cache (the cache
           key includes the picture) and for their review pages, which must show what the model saw.
"""
from __future__ import annotations

import copy
from itertools import combinations

from agents.ir import (SYMBOLS, DeviceType, Layout, Netlist, PortStyle, Wire, bbox, check_layout,
                       pin_position)
from agents.loop.interfaces import VerifyResult
from agents.loop.maze import Grid
from agents.loop.text_place import FONT, JUNCTION_R, PORT_R, extent, place_text, text_clashes

MOS = (DeviceType.NMOS, DeviceType.PMOS)
HARD = ("net_contacts", "crossings", "through_symbols", "device_overlaps", "label_clashes", "text_clashes")
SOFT = ("wire_length", "bends", "area")
TEXT_MODES = ("placed", "fixed")
ROUTERS = ("maze", "detour", "l")
DETOUR = (1, -1, 2, -2, 3, -3)     # detour offsets beside either end of a connection

# "placed" pictures: inches per grid unit (about the old median scale), the long side kept between
# MIN_IN and MAX_IN (13 in at 120 dpi = 1560 px, about the largest picture the vision model takes
# without shrinking it)
INCH_PER_UNIT, MIN_IN, MAX_IN, DPI, MARGIN = 0.16, 4.0, 13.0, 120, 0.5


def junctions(layout: Layout) -> list[tuple[int, int]]:
    """Points where three or more wire ends or segments of one net meet (drawn as dots)."""
    out = set()
    by_net: dict[str, list] = {}
    for w in layout.wires:
        by_net.setdefault(w.net, []).extend(zip(w.points, w.points[1:]))
    for segs in by_net.values():
        pts = {q for a, b in segs for q in (a, b)}
        for q in pts:
            deg = 0
            for a, b in segs:
                if q in (a, b):
                    deg += 1
                elif min(a[0], b[0]) <= q[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= q[1] <= max(a[1], b[1])                         and (a[0] == b[0] == q[0] or a[1] == b[1] == q[1]):
                    deg += 2
            if deg >= 3:
                out.add(q)
    return sorted(out)


def visible_pins(n: Netlist, layout: Layout) -> dict[str, list[tuple[str, str, tuple[int, int]]]]:
    """net -> [(device, pin, position)] for every drawn pin."""
    pl = {p.device: p for p in layout.placements}
    out: dict[str, list] = {}
    for d in n.devices:
        if d.id not in pl or d.type not in SYMBOLS:
            continue
        for pin, net in d.pins.items():
            if pin not in SYMBOLS[d.type].pins:
                continue
            if d.type in MOS and pin == "B" and not pl[d.id].show_body:
                continue                      # body not drawn: implied by the symbol
            out.setdefault(net, []).append((d.id, pin, pin_position(pl[d.id], d.type, pin)))
    return out


def _boxes(n: Netlist, layout: Layout) -> list[tuple[str, tuple[int, int, int, int]]]:
    types = {d.id: d.type for d in n.devices}
    return [(p.device, bbox(p, types[p.device])) for p in layout.placements if p.device in types]


def _through(a, b, box) -> bool:
    """Does segment a-b pass through the box's interior?"""
    x0, y0, x1, y1 = box
    (ax, ay), (bx, by) = a, b
    if ay == by:
        return y0 < ay < y1 and max(min(ax, bx), x0) < min(max(ax, bx), x1)
    if ax == bx:
        return x0 < ax < x1 and max(min(ay, by), y0) < min(max(ay, by), y1)
    return False


def _on(p, a, b) -> bool:
    (x, y), (x0, y0), (x1, y1) = p, a, b
    if x0 == x1:
        return x == x0 and min(y0, y1) <= y <= max(y0, y1)
    if y0 == y1:
        return y == y0 and min(x0, x1) <= x <= max(x0, x1)
    return False


def _cross(s, t) -> bool:
    """Proper crossing of a horizontal and a vertical segment (not at an end of either)."""
    (a, b), (c, d) = s, t
    if a[1] == b[1] and c[0] == d[0]:
        h, v = (a, b), (c, d)
    elif a[0] == b[0] and c[1] == d[1]:
        h, v = (c, d), (a, b)
    else:
        return False
    (hx0, hy), (hx1, _) = sorted(h)
    (vx, vy0), (_, vy1) = sorted(v)
    return hx0 < vx < hx1 and vy0 < hy < vy1


def _contact(s, t) -> bool:
    """Segments that touch or overlap (an end of one on the other, or a shared stretch)."""
    (a, b), (c, d) = s, t
    return _on(a, c, d) or _on(b, c, d) or _on(c, a, b) or _on(d, a, b)


def _segments(layout: Layout):
    segs = [(w.net, a, b) for w in layout.wires for a, b in zip(w.points, w.points[1:]) if a != b]
    segs += [(r.net, (r.x_min, r.y), (r.x_max, r.y)) for r in layout.rails if r.x_min != r.x_max]
    return segs


class MockEnv:
    """Stand-in Env: route, metrics, verify, render. text: "placed" (default) or "fixed" (the
    drawing before 2026-12-01; see the module docstring)."""

    def __init__(self, text: str = "placed", router: str | None = None):
        if text not in TEXT_MODES:
            raise ValueError(f"text must be one of {TEXT_MODES}, not {text!r}")
        router = router or ("l" if text == "fixed" else "maze")
        if router not in ROUTERS:
            raise ValueError(f"router must be one of {ROUTERS}, not {router!r}")
        if text == "fixed" and router != "l":
            raise ValueError('text="fixed" reproduces the old pictures, so it uses the old router ("l")')
        self.text, self.router = text, router

    # ------------------------------------------------------------------ route
    def route(self, n: Netlist, layout: Layout) -> Layout:
        out = copy.deepcopy(layout)
        out.wires = []
        boxes = _boxes(n, out)
        pins = visible_pins(n, out)
        routed: list[tuple[str, tuple, tuple]] = []
        marks = [(net, pos) for net, ps in pins.items() for _, _, pos in ps] +             [(x.net, (x.x, x.y)) for x in [*out.labels, *out.ports]]      # points a wire must not run over
        grid = self._grid(n, out, boxes, pins) if self.router == "maze" else None
        for net in sorted(pins):
            named = [(x.x, x.y) for x in out.labels if x.net == net] + [(p.x, p.y) for p in out.ports if p.net == net]
            rails_ = [r for r in out.rails if r.net == net]
            points = sorted({p for _, _, p in pins[net]} | set(named))
            if len(points) + len(rails_) < 2:
                continue
            comp = {p: (0 if p in named else i + 1) for i, p in enumerate(points)}
            rail_comp = 0                                 # rails carry the name too
            edges = []
            for a, b in combinations(points, 2):
                edges.append((abs(a[0] - b[0]) + abs(a[1] - b[1]), a, b))
            for r in rails_:
                for p in points:
                    over = max(0, r.x_min - p[0], p[0] - r.x_max)
                    edges.append((abs(p[1] - r.y) + over, p, r))
            for _, a, b in sorted(edges, key=lambda e: e[0]):
                ca = comp[a]
                cb = rail_comp if not isinstance(b, tuple) else comp[b]
                if ca == cb:
                    continue
                if not isinstance(b, tuple):
                    path = self._rail_drop(a, b)
                    if grid is not None and self._path_cost(path, net, boxes, routed, marks) > 0:
                        path = grid.search(net, a, [(x, b.y) for x in range(b.x_min, b.x_max + 1)]) or path
                elif self.router == "l":
                    path = self._best_l(a, b, net, boxes, routed)
                elif self.router == "maze":
                    path = self._maze(a, b, net, boxes, routed, marks, grid)
                else:
                    path = self._best_path(a, b, net, boxes, routed, marks)
                if grid is not None:
                    grid.add_path(net, path)
                out.wires.append(Wire(net, path))
                routed += [(net, s, t) for s, t in zip(path, path[1:]) if s != t]
                for p, c in comp.items():
                    if c == cb:
                        comp[p] = ca
                if cb == rail_comp:
                    rail_comp = ca
        return out

    @staticmethod
    def _grid(n: Netlist, layout: Layout, boxes, pins) -> Grid:
        xs = [b[0] for _, b in boxes] + [b[2] for _, b in boxes] + [q.x for q in [*layout.ports, *layout.labels]] +              [x for r in layout.rails for x in (r.x_min, r.x_max)]
        ys = [b[1] for _, b in boxes] + [b[3] for _, b in boxes] + [q.y for q in [*layout.ports, *layout.labels]] +              [r.y for r in layout.rails]
        # wires stay inside the drawing: between the top and the bottom rail, and at most 2 units
        # beyond the outermost part or port (no loops around the outside, as the originals never do)
        top = min((r.y for r in layout.rails), default=min(ys) - 4)
        bottom = max((r.y for r in layout.rails), default=max(ys) + 4)
        top, bottom = min(top, min(ys)), max(bottom, max(ys))
        grid = Grid([b for _, b in boxes], (min(xs) - 2, top, max(xs) + 2, bottom))
        for net, ps in pins.items():
            for _, _, pos in ps:
                grid.add_mark(net, pos)
        for q in [*layout.ports, *layout.labels]:
            grid.add_mark(q.net, (q.x, q.y))
        for r in layout.rails:
            grid.add_path(r.net, [(r.x_min, r.y), (r.x_max, r.y)])
        return grid

    def _maze(self, a, b, net, boxes, routed, marks, grid) -> list[tuple[int, int]]:
        """An L shape when one is clean, else the maze search, else the detour candidates."""
        x0, x1 = min(a[0], b[0]), max(a[0], b[0])
        y0, y1 = min(a[1], b[1]), max(a[1], b[1])
        near = ([(i, q) for i, q in boxes if q[0] < x1 + 1 and q[2] > x0 - 1 and q[1] < y1 + 1 and q[3] > y0 - 1],
                [(o, u, v) for o, u, v in routed if o != net and min(u[0], v[0]) <= x1 and max(u[0], v[0]) >= x0
                 and min(u[1], v[1]) <= y1 and max(u[1], v[1]) >= y0],
                [(o, q) for o, q in marks if o != net and x0 <= q[0] <= x1 and y0 <= q[1] <= y1])
        ls = [self._clean([a, c, b]) for c in ((b[0], a[1]), (a[0], b[1]))]
        parts = [self._path_parts(p, net, *near) for p in ls]
        ok = [(cross, k) for k, (hard, cross) in enumerate(parts) if hard == 0]
        if ok:                                   # only crossings in the way: the L with fewer
            return ls[min(ok)[1]]
        band = (grid.x0, grid.y0, grid.x1, grid.y1)
        return grid.search(net, a, [b]) or self._best_path(a, b, net, boxes, routed, marks, band)

    @staticmethod
    def _path_parts(path, net, boxes, routed, marks) -> tuple[float, int]:
        """(cost of what must not happen: through a part 3, touching another net or its pin or tag 2,
        number of crossings) for a path."""
        segs = [(s, t) for s, t in zip(path, path[1:]) if s != t]
        hard = sum(_through(s, t, box) for s, t in segs for _, box in boxes) * 3.0
        hard += sum(_contact((s, t), (u, v)) * 2 for s, t in segs for o, u, v in routed if o != net)
        hard += sum(2 for o, q in marks if o != net and q not in (path[0], path[-1]) and any(_on(q, s, t) for s, t in segs))
        cross = sum(_cross((s, t), (u, v)) for s, t in segs for o, u, v in routed if o != net)
        return hard, cross

    @staticmethod
    def _rail_drop(p, r) -> list[tuple[int, int]]:
        x = min(max(p[0], r.x_min), r.x_max)
        path = [p, (p[0], r.y)] + ([(x, r.y)] if x != p[0] else [])
        return [q for i, q in enumerate(path) if i == 0 or q != path[i - 1]]

    @staticmethod
    def _best_l(a, b, net, boxes, routed) -> list[tuple[int, int]]:
        best = None
        for corner in ((b[0], a[1]), (a[0], b[1])):
            path = [q for i, q in enumerate([a, corner, b]) if i == 0 or q != [a, corner, b][i - 1]]
            segs = list(zip(path, path[1:]))
            cost = sum(_through(s, t, box) for s, t in segs for _, box in boxes) * 3 + \
                sum(_contact((s, t), (u, v)) * 2 + _cross((s, t), (u, v)) for s, t in segs for o, u, v in routed if o != net)
            if best is None or cost < best[0]:
                best = (cost, path)
        return best[1]

    @staticmethod
    def _path_cost(path, net, boxes, routed, marks) -> float:
        segs = [(s, t) for s, t in zip(path, path[1:]) if s != t]
        cost = sum(_through(s, t, box) for s, t in segs for _, box in boxes) * 3.0
        cost += sum(_contact((s, t), (u, v)) * 2 + _cross((s, t), (u, v)) for s, t in segs for o, u, v in routed if o != net)
        cost += sum(2 for o, q in marks if o != net and q not in (path[0], path[-1]) and any(_on(q, s, t) for s, t in segs))
        return cost

    @staticmethod
    def _clean(points):
        return [q for i, q in enumerate(points) if i == 0 or q != points[i - 1]]

    def _best_path(self, a, b, net, boxes, routed, marks, band=None) -> list[tuple[int, int]]:
        # every candidate stays within DETOUR of the box spanned by a and b: look only there
        k = max(DETOUR)
        x0, x1 = min(a[0], b[0]) - k, max(a[0], b[0]) + k
        y0, y1 = min(a[1], b[1]) - k, max(a[1], b[1]) + k
        boxes = [(i, q) for i, q in boxes if q[0] < x1 and q[2] > x0 and q[1] < y1 and q[3] > y0]
        routed = [(o, u, v) for o, u, v in routed if o != net and min(u[0], v[0]) <= x1 and max(u[0], v[0]) >= x0
                  and min(u[1], v[1]) <= y1 and max(u[1], v[1]) >= y0]
        marks = [(o, q) for o, q in marks if o != net and x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
        ls = [self._clean([a, c, b]) for c in ((b[0], a[1]), (a[0], b[1]))]
        best = min(((self._path_cost(p, net, boxes, routed, marks), k, p) for k, p in enumerate(ls)))
        if best[0] == 0:
            return best[2]
        base = abs(a[0] - b[0]) + abs(a[1] - b[1])
        cands = []
        for ym in sorted({e[1] + k for e in (a, b) for k in DETOUR} | {(a[1] + b[1]) // 2} - {a[1], b[1]}):
            cands.append(self._clean([a, (a[0], ym), (b[0], ym), b]))
        for xm in sorted({e[0] + k for e in (a, b) for k in DETOUR} | {(a[0] + b[0]) // 2} - {a[0], b[0]}):
            cands.append(self._clean([a, (xm, a[1]), (xm, b[1]), b]))
        if band is not None:                      # the maze router's fallback stays inside its band too
            cands = [p for p in cands if all(band[0] <= x <= band[2] and band[1] <= y <= band[3] for x, y in p)]
        for k, p in enumerate(cands, len(ls)):
            length = sum(abs(s[0] - t[0]) + abs(s[1] - t[1]) for s, t in zip(p, p[1:]))
            c = self._path_cost(p, net, boxes, routed, marks) + 0.3 * (len(p) - 3) + 0.05 * (length - base)
            if c < best[0] - 1e-9:
                best = (c, k, p)
        return best[2]

    # ------------------------------------------------------------------ metrics
    def metrics(self, n: Netlist, layout: Layout) -> dict[str, float]:
        segs = _segments(layout)
        boxes = _boxes(n, layout)
        m = dict.fromkeys(HARD + SOFT, 0.0)
        for (na, a, b), (nb, c, d) in combinations(segs, 2):
            if na != nb:
                m["crossings"] += _cross((a, b), (c, d))
                m["net_contacts"] += _contact((a, b), (c, d))
        m["through_symbols"] = float(sum(_through(a, b, box) for _, a, b in segs for _, box in boxes))
        for (_, p), (_, q) in combinations(boxes, 2):
            m["device_overlaps"] += max(p[0], q[0]) < min(p[2], q[2]) and max(p[1], q[1]) < min(p[3], q[3])
        tags = [(x.net, (x.x, x.y)) for x in [*layout.labels, *layout.ports]]
        pins = [(net, pos) for net, ps in visible_pins(n, layout).items() for _, _, pos in ps]
        m["label_clashes"] = float(sum(1 for net, pos in tags for o, q in tags + pins if q == pos and o != net))
        m["wire_length"] = float(sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for _, a, b in segs))
        m["bends"] = float(sum(max(0, len(w.points) - 2) for w in layout.wires))
        xs = [p.x for p in layout.placements] + [p.x for p in layout.ports]
        ys = [p.y for p in layout.placements] + [p.y for p in layout.ports]
        m["area"] = float((max(xs) - min(xs) + 8) * (max(ys) - min(ys) + 8)) if xs else 0.0
        if self.text == "placed":
            m["text_clashes"] = float(len(text_clashes(n, layout)))
        return m

    # ------------------------------------------------------------------ verify
    def verify(self, n: Netlist, layout: Layout) -> VerifyResult:
        diffs = [p for p in check_layout(n, layout) if "diagonal" not in p]
        segs = _segments(layout)
        for net, ps in visible_pins(n, layout).items():
            named = [(x.x, x.y) for x in layout.labels if x.net == net] + \
                    [(p.x, p.y) for p in layout.ports if p.net == net]
            own = [(a, b) for o, a, b in segs if o == net]
            nodes = sorted({pos for _, _, pos in ps} | set(named) | {q for s in own for q in s})
            if len({pos for _, _, pos in ps}) < 2 and not own:
                continue
            parent = {p: p for p in nodes}

            def find(p):
                while parent[p] != p:
                    parent[p] = parent[parent[p]]
                    p = parent[p]
                return p

            def join(p, q):
                parent[find(p)] = find(q)
            for p in named[1:]:
                join(p, named[0])
            rail_pts = [q for r in layout.rails if r.net == net for q in ((r.x_min, r.y), (r.x_max, r.y))]
            for s, t in own:
                for p in nodes:
                    if _on(p, s, t):
                        join(p, s)
            for q in rail_pts[1:]:             # rails carry the net's name: all one net
                join(q, rail_pts[0])
            if named and rail_pts:
                join(named[0], rail_pts[0])
            groups = {find(pos) for _, _, pos in ps}
            if len(groups) > 1:
                cut = sorted(f"{d}.{pin}" for d, pin, pos in ps if find(pos) != find(ps[0][2]))
                diffs.append(f"net {net}: {', '.join(cut)} not connected to {ps[0][0]}.{ps[0][1]}")
        # stage 6, strict: the netlist read back from the drawing by geometry alone (agents/verify)
        from agents.verify import verify_drawing
        rep = verify_drawing(n, layout)
        broken = [m for m in rep.mismatches if m.kind != "short"]
        diffs += [m.text() for m in broken if not any(m.nets[0] in d for d in diffs)]
        shorts = [m for m in rep.mismatches if m.kind == "short"]
        from agents.verify.match import typed_match
        exact = not rep.mismatches and typed_match(n, rep.drawn).same      # typed, pin-aware graph match
        return VerifyResult(not diffs, diffs + [m.text() for m in shorts], len(shorts), rep.mismatches, exact)

    # ------------------------------------------------------------------ render
    def render(self, n: Netlist, layout: Layout, path: str) -> str:
        fig, _ = self.draw(n, layout)
        if self.text == "fixed":
            import matplotlib.pyplot as plt
            fig.savefig(path, dpi=120, bbox_inches="tight")
            plt.close(fig)
        else:
            fig.savefig(path, dpi=DPI)
        return path

    def draw(self, n: Netlist, layout: Layout):
        """(figure, axes) of the picture, before saving (scripts/pipeline/check_text_clearance.py measures it)."""
        if self.text == "fixed":
            return self._draw_fixed(n, layout)
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        from agents.loop.symbols import draw_device
        texts = place_text(n, layout)
        x0, y0, x1, y1 = extent(n, layout, texts)
        x0, y0, x1, y1 = x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN
        rx, ry = x1 - x0, y1 - y0
        long = max(rx, ry)
        s = min(max(INCH_PER_UNIT, MIN_IN / long), MAX_IN / long)     # inches per grid unit
        pt = s * 72                                                     # points per grid unit
        fig = Figure(figsize=(rx * s, ry * s), dpi=DPI)
        FigureCanvasAgg(fig)
        ax = fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(x0, x1)
        ax.set_ylim(y1, y0)                                             # y down, as in the layout
        ax.set_aspect("equal")
        ax.axis("off")
        for r in layout.rails:
            ax.plot([r.x_min, r.x_max], [r.y, r.y], color="black", linewidth=3)
        for w in layout.wires:
            xs, ys = zip(*w.points)
            ax.plot(xs, ys, color="black", linewidth=1)
        types = {d.id: d.type for d in n.devices}
        for p in layout.placements:
            if p.device in types:
                draw_device(ax, p, types[p.device], None)
        for (x, y) in junctions(layout):
            ax.plot(x, y, "o", color="black", markersize=2 * JUNCTION_R * pt, markeredgewidth=0)
        for p in layout.ports:
            ax.plot(p.x, p.y, "o", markersize=2 * PORT_R * pt, color="black", markeredgewidth=1,
                    markerfacecolor="black" if p.style is PortStyle.FILLED else "white")
        for t in texts:
            ax.text(*t.centre, t.text, ha="center", va="center", fontsize=FONT * pt,
                    style="italic" if t.italic else "normal")
        return fig, ax

    def _draw_fixed(self, n: Netlist, layout: Layout):
        """The drawing before 2026-12-01 (fixed text spots and sizes), unchanged."""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 6))
        for r in layout.rails:
            ax.plot([r.x_min, r.x_max], [r.y, r.y], color="black", linewidth=3)
            ax.text(r.x_max + 0.5, r.y, r.net, va="center", fontsize=8)
        for w in layout.wires:
            xs, ys = zip(*w.points)
            ax.plot(xs, ys, color="black", linewidth=1)
        from agents.loop.symbols import draw_device
        types = {d.id: d.type for d in n.devices}
        for p in layout.placements:
            if p.device in types:
                draw_device(ax, p, types[p.device], p.device)
        for (x, y) in junctions(layout):                   # wire joins get a dot, crossings do not
            ax.plot(x, y, "o", color="black", markersize=3.5)
        for lb in layout.labels:
            ax.text(lb.x, lb.y - 0.4, lb.net, fontsize=8)
        for pt in layout.ports:
            ax.plot(pt.x, pt.y, "o", markersize=5, color="black",
                    markerfacecolor="black" if pt.style is PortStyle.FILLED else "white")
            ax.text(pt.x, pt.y - 0.6, pt.net, fontsize=7, ha="center")
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.axis("off")
        return fig, ax
