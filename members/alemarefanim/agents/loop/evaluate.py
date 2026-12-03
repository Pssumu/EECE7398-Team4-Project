"""
Layout evaluation (proposal stage 4), a stand-in until Yaohui's arrives: the readability metrics of a
routed layout, the symmetry and grouping quality, and improvement recommendations from placement
and routing heuristics of IC and PCB design.

    e = evaluate(netlist, layout, structure)
    e.metrics           Level 1 metrics (MockEnv.metrics) + SYM / GRP faults + the measures below
    e.recommendations   recommend.py's problems and hints, then the heuristics' findings

The measures and the heuristic each one drives (all deterministic):
  congestion   RUDY-style routing demand: the drawing is cut into CELL x CELL tiles and each tile
               counts the nets whose wires pass through it. A tile with CONGESTED nets or more is a
               hot spot (wires packed together, crossings likely): spread the parts around it.
               metrics: congestion_max (nets in the busiest tile), congested_tiles
  detour       routing complexity: each wire the router drew against the Manhattan distance of its
               two ends (the half-perimeter bound of a two-point connection, which no path beats),
               summed per signal net. A net whose wires are DETOUR times that and at least SLACK
               units longer, or have EXTRA_BENDS more bends than L shapes need (and more than one per wire), takes\n               a long way round.
               metrics: hpwl (sum of those distances), detour_ratio (wire length / hpwl)
  symmetry     each SYM violation (matched pair off its row, halves crossed, pair not mirrored), plus
               pairs whose midpoint is off their group's axis (the axis is the first pair's midpoint).
               metrics: symmetry_score (share of SYM items met), axis_offsets
  grouping     each GRP violation (a device inside another stage's region), plus stages whose
               regions overlap.  metrics: grouping_score (share of GRP items met), stage_overlaps
The findings are hints (rules "L1.congestion", "L1.detour", "L1.symmetry", "L1.grouping"), not
counted problems: the weighted problem count of the L1 gate is unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from agents.ir import Layout, Netlist, Structure
from agents.loop.interfaces import Critique
from agents.loop.mocks import MockEnv, _segments, visible_pins
from agents.loop.recommend import recommend
from agents.rubric.checks import _Geo
from agents.rubric.structural import grp_regions, stage_regions, sym_matched

CELL = 4            # tile side for the congestion map (a MOS symbol is 4 x 4)
CONGESTED = 4       # nets through one tile that make it a hot spot
DETOUR = 1.6        # wire length over HPWL that counts as a detour ...
SLACK = 6           # ... when it is also at least this many units longer
EXTRA_BENDS = 3     # bends beyond the one an L needs, summed over a net's wires (and more than its wires + 1)
SEVERITY = {"congestion": 0.6, "detour": 0.4, "symmetry": 0.8, "grouping": 0.8}


@dataclass
class Evaluation:
    metrics: dict
    recommendations: list[Critique] = field(default_factory=list)


def _tiles(a, b):
    """The tiles a horizontal or vertical segment passes through."""
    (x0, y0), (x1, y1) = a, b
    tx = range(min(x0, x1) // CELL, max(x0, x1) // CELL + 1)
    ty = range(min(y0, y1) // CELL, max(y0, y1) // CELL + 1)
    return [(i, j) for i in tx for j in ty]


def congestion(n: Netlist, layout: Layout) -> tuple[dict, list[tuple[tuple, set]]]:
    tiles: dict[tuple, set] = {}
    for net, a, b in _segments(layout):
        if any(r.net == net and a[1] == b[1] == r.y for r in layout.rails):
            continue                                   # the rails themselves are not routing demand
        for t in _tiles(a, b):
            tiles.setdefault(t, set()).add(net)
    hot = sorted(((t, nets) for t, nets in tiles.items() if len(nets) >= CONGESTED), key=lambda x: -len(x[1]))
    return {"congestion_max": max((len(v) for v in tiles.values()), default=0),
            "congested_tiles": len(hot)}, hot


def detours(n: Netlist, layout: Layout) -> tuple[dict, list[tuple[str, float, float, int]]]:
    """Each wire (one connection the router drew) against the Manhattan distance of its two ends,
    which no Manhattan path can beat; summed per signal net."""
    rails = set(n.supply_nets) | set(n.ground_nets)
    per: dict[str, list[float]] = {}
    for w in layout.wires:
        if w.net in rails or len(w.points) < 2:
            continue
        a, b = w.points[0], w.points[-1]
        length = sum(abs(q[0] - p[0]) + abs(q[1] - p[1]) for p, q in zip(w.points, w.points[1:]))
        least = abs(b[0] - a[0]) + abs(b[1] - a[1])
        extra_bends = max(0, len(w.points) - 2) - (1 if a[0] != b[0] and a[1] != b[1] else 0)
        acc = per.setdefault(w.net, [0.0, 0.0, 0, 0])
        acc[0] += length
        acc[1] += least
        acc[2] += max(0, extra_bends)
        acc[3] += 1
    out = []
    for net, (length, least, extra, wires) in per.items():
        if (length >= DETOUR * max(least, 1) and length - least >= SLACK) or extra >= max(EXTRA_BENDS, wires + 1):
            out.append((net, length, least, extra))
    tot_len, tot_least = sum(v[0] for v in per.values()), sum(v[1] for v in per.values())
    return {"hpwl": tot_least, "detour_ratio": round(tot_len / tot_least, 3) if tot_least else 1.0}, out

def symmetry(n: Netlist, layout: Layout, s: Structure | None) -> tuple[dict, list[tuple[list, str]]]:
    r = sym_matched(n, layout, s)
    found = list(r.violations)
    offsets = 0
    if s is not None:
        g = _Geo(n, layout)
        for grp in s.symmetry:
            pairs = [p for p in grp.pairs if p[0] in g.pl and p[1] in g.pl]
            if len(pairs) < 2:
                continue
            axis = (g.channel_x(pairs[0][0]) + g.channel_x(pairs[0][1])) / 2
            for a, b in pairs[1:]:
                mid = (g.channel_x(a) + g.channel_x(b)) / 2
                if abs(mid - axis) > 1:
                    offsets += 1
                    found.append(([a, b], f"pair {a}/{b} is centred at x={mid:g}, off its group's axis x={axis:g}"))
    return {"symmetry_score": 1.0 if r.score is None else round(r.score, 3), "axis_offsets": offsets}, found


def grouping(n: Netlist, layout: Layout, s: Structure | None) -> tuple[dict, list[tuple[list, str]]]:
    r = grp_regions(n, layout, s)
    found = list(r.violations)
    overlaps = 0
    if s is not None and s.stages:
        regions = [(k, ids, box) for k, ids, box in stage_regions(n, layout, s)]
        for i, (k, ids, p) in enumerate(regions):
            for kk, ids2, q in regions[i + 1:]:
                if k != kk and max(p[0], q[0]) < min(p[2], q[2]) and max(p[1], q[1]) < min(p[3], q[3]):
                    overlaps += 1
                    found.append(([*ids, *ids2], f"the regions of stage {k} and stage {kk} overlap"))
    return {"grouping_score": 1.0 if r.score is None else round(r.score, 3), "stage_overlaps": overlaps}, found


def _near(n: Netlist, layout: Layout, tile: tuple) -> list[str]:
    g = _Geo(n, layout)
    cx, cy = (tile[0] + 0.5) * CELL, (tile[1] + 0.5) * CELL
    near = sorted(g.pl, key=lambda d: abs(g.channel_x(d) - cx) + abs(g.y(d) - cy))
    return near[:3]


def heuristics(n: Netlist, layout: Layout, s: Structure | None = None) -> tuple[dict, list[Critique]]:
    m: dict = {}
    recs: list[Critique] = []
    mc, hot = congestion(n, layout)
    m.update(mc)
    for t, nets in hot[:5]:
        x0, y0 = t[0] * CELL, t[1] * CELL
        devs = _near(n, layout, t)
        recs.append(Critique("L1.congestion", [*devs, *sorted(nets)],
                             f"{len(nets)} nets pass through the tile ({x0},{y0})-({x0 + CELL},{y0 + CELL}): "
                             f"{', '.join(sorted(nets))}; spread {', '.join(devs)} or move a port out of it",
                             SEVERITY["congestion"] * (len(nets) - CONGESTED + 1)))
    md, slow = detours(n, layout)
    m.update(md)
    for net, length, hpwl, bends in slow:
        recs.append(Critique("L1.detour", [net],
                             f"the wires of {net} run {length:g} units where {hpwl:g} would do, with {bends} bends "
                             f"more than L shapes need; bring its parts or port closer, or clear the direct path",
                             SEVERITY["detour"] * (length - hpwl) / max(hpwl, 1)))
    ms, sym = symmetry(n, layout, s)
    m.update(ms)
    for devs, msg in sym:
        recs.append(Critique("L1.symmetry", list(devs), msg, SEVERITY["symmetry"]))
    mg, grp = grouping(n, layout, s)
    m.update(mg)
    for devs, msg in grp:
        recs.append(Critique("L1.grouping", list(devs), msg, SEVERITY["grouping"]))
    return m, sorted(recs, key=lambda c: (-c.severity, c.rule, c.targets))


def evaluate(n: Netlist, layout: Layout, s: Structure | None = None, env: MockEnv | None = None) -> Evaluation:
    env = env or MockEnv()
    m = dict(env.metrics(n, layout))
    hm, hrecs = heuristics(n, layout, s)
    m.update(hm)
    return Evaluation(m, recommend(n, layout, s) + hrecs)


def recommend_with_heuristics(n: Netlist, layout: Layout, s: Structure | None = None) -> list[Critique]:
    """recommend() plus the heuristics' findings: a drop-in recommend_fn for the L1 loop."""
    return recommend(n, layout, s) + heuristics(n, layout, s)[1]
