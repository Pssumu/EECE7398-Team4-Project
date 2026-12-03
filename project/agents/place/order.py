"""
Column ordering by barycentric sweeps (proposal stage 3): the crossing-reduction step of layered
graph drawing (Sugiyama et al. 1981), applied to a finished layout, so the L1 agents can call it as
an edit (REORDER, agents/dsl) in any iteration and the L1 gate keeps it only if the drawing improves.

    reorder(netlist, layout, structure, "AX1")            # sweeps over one symmetry group
    reorder(netlist, layout, structure, "S1", swap=0)     # exchange the first two columns of stage S1
    scopes(netlist, layout, structure) -> [(scope, number of columns), ...]

A scope is a symmetry group "AXk" (the columns of its left half; the right half moves as their
mirror image, so the group stays symmetric) or a stage "Sk" ("bias" for the devices in no stage):
its columns, each symmetry group in it moving as one block. A column is every device whose channel
(pin line) sits at one x. One sweep moves each column to the mean x of the pins it connects to,
outside the column; sweeps repeat until the order settles (at most SWEEPS). Each column keeps its
own arrangement and the ports at its pins (a port at the drawing's edge stays at the edge); the
scope keeps its width (the same gaps, in the same places), so nothing else moves.
"""
from __future__ import annotations

import copy

from agents.dsl.geometry import channel_x
from agents.ir import SYMBOLS, Layout, Netlist, Structure, bbox, pin_position
from agents.rubric.structure_lite import CHANNEL, rails

SWEEPS = 4


class _Scene:
    def __init__(self, n: Netlist, layout: Layout, s: Structure | None):
        self.n, self.layout, self.s = n, layout, s
        self.dev = {d.id: d for d in n.devices}
        self.pl = {p.device: p for p in layout.placements if p.device in self.dev}
        self.cx = {i: (channel_x(p, self.dev[i].type) if self.dev[i].type in CHANNEL and p.rotation % 180 == 0
                       else p.x) for i, p in self.pl.items()}
        supply, ground = rails(n)
        self.rail = supply | ground
        self.on_net: dict[str, list[str]] = {}
        for d in n.devices:
            if d.id in self.pl:
                for pin, net in d.pins.items():
                    if net not in self.rail and pin in SYMBOLS[d.type].pins:
                        self.on_net.setdefault(net, []).append(d.id)

    def column(self, x) -> list[str]:
        return sorted(i for i, v in self.cx.items() if v == x)

    def extent(self, ids) -> tuple[int, int]:
        boxes = [bbox(self.pl[i], self.dev[i].type) for i in ids]
        return min(b[0] for b in boxes), max(b[2] for b in boxes)

    # ------------------------------------------------------------ the units of a scope
    def units(self, scope: str):
        """(units left to right, mirror map unit index -> partner unit, or None)."""
        groups = {g.id: g for g in (self.s.symmetry if self.s else [])}
        if scope in groups:
            g = groups[scope]
            pairs = [(a, b) for a, b in g.pairs if a in self.pl and b in self.pl and self.cx[a] != self.cx[b]]
            if not pairs:
                raise ValueError(f"{scope} has no pair drawn side by side")
            a0, b0 = pairs[0]
            axis2 = self.cx[a0] + self.cx[b0]                   # twice the axis
            if any(self.cx[a] + self.cx[b] != axis2 for a, b in pairs):
                raise ValueError(f"{scope} is not drawn as one mirror image")
            left = sorted({min(self.cx[a], self.cx[b]) for a, b in pairs})
            units = [self.column(x) for x in left]
            mirror = [self.column(axis2 - x) for x in left]
            return units, mirror
        stages = {st.id: set(st.devices) for st in (self.s.stages if self.s else [])}
        if scope == "bias":
            members = {i for i in self.pl if not any(i in m for m in stages.values())}
        elif scope in stages:
            members = {i for i in stages[scope] if i in self.pl}
        else:
            known = sorted(groups) + sorted(stages) + ["bias"]
            raise ValueError(f"unknown scope {scope!r} (one of {', '.join(known)})")
        xs = sorted({self.cx[i] for i in members})
        cols = [self.column(x) for x in xs]
        # a symmetry group with devices here moves as one block: its columns and any in between
        blocks = []
        for g in groups.values():
            ids = {i for p in g.pairs for i in p} | set(g.on_axis)
            ids = {i for i in ids if i in members}
            if len(ids) >= 2:
                lo, hi = min(self.cx[i] for i in ids), max(self.cx[i] for i in ids)
                blocks.append((lo, hi))
        units, k = [], 0
        while k < len(xs):
            span = next(((lo, hi) for lo, hi in blocks if lo <= xs[k] <= hi), None)
            if span is None:
                units.append(cols[k])
                k += 1
                continue
            unit = []
            while k < len(xs) and xs[k] <= span[1]:
                unit += cols[k]
                k += 1
            units.append(unit)
        return units, None

    # ------------------------------------------------------------ moving units
    def pack(self, units, order) -> dict[int, int]:
        """dx per unit (by index) so the units sit in `order`, in the same slots and gaps."""
        ext = [self.extent(u) for u in units]
        slots = sorted(range(len(units)), key=lambda k: ext[k][0])
        gaps = [ext[slots[i + 1]][0] - ext[slots[i]][1] for i in range(len(slots) - 1)]
        x = ext[slots[0]][0]
        dx = {}
        for i, k in enumerate(order):
            dx[k] = x - ext[k][0]
            x += ext[k][1] - ext[k][0] + (gaps[i] if i < len(gaps) else 0)
        return dx

    def barycenter(self, unit, pos) -> float | None:
        inside = set(unit)
        xs = [pos[j] for i in unit for pin, net in self.dev[i].pins.items()
              if net in self.on_net and pin in SYMBOLS[self.dev[i].type].pins
              for j in self.on_net[net] if j not in inside]
        return sum(xs) / len(xs) if xs else None


def scopes(n: Netlist, layout: Layout, s: Structure | None) -> list[tuple[str, int]]:
    """Scopes REORDER can work on in this layout, with their number of columns (at least two)."""
    sc = _Scene(n, layout, s)
    out = []
    names = [g.id for g in (s.symmetry if s else [])] + [st.id for st in (s.stages if s else [])] + ["bias"]
    for name in names:
        try:
            units, _ = sc.units(name)
        except ValueError:
            continue
        if len(units) >= 2:
            out.append((name, len(units)))
    return out


def reorder(n: Netlist, layout: Layout, s: Structure | None, scope: str, swap: int = -1) -> Layout:
    sc = _Scene(n, layout, s)
    units, mirror = sc.units(scope)
    if len(units) < 2:
        raise ValueError(f"{scope} has fewer than two columns to order")
    current = sorted(range(len(units)), key=lambda k: sc.extent(units[k])[0])
    if swap >= 0:
        if swap >= len(units) - 1:
            raise ValueError(f"swap={swap}: {scope} has {len(units)} columns (0 to {len(units) - 2})")
        order = current[:]
        order[swap], order[swap + 1] = order[swap + 1], order[swap]
        dx = sc.pack(units, order)
    else:
        pos = dict(sc.cx)
        order, dx = current, {k: 0 for k in current}
        for _ in range(SWEEPS):
            here = {k: sum(pos[i] for i in units[k]) / len(units[k]) for k in range(len(units))}
            bc = {k: (b if (b := sc.barycenter(units[k], pos)) is not None else here[k]) for k in range(len(units))}
            new = sorted(order, key=lambda k: (bc[k], here[k]))
            if new == order:
                break                                       # settled
            order = new
            dx = sc.pack(units, order)
            pos = dict(sc.cx)
            for k, d in dx.items():
                for i in units[k]:
                    pos[i] += d
                for i in (mirror[k] if mirror else []):
                    pos[i] -= d
    moved = {i: d for k, d in dx.items() for i in units[k]}
    if mirror:
        moved.update({i: -d for k, d in dx.items() for i in mirror[k]})
    out = copy.deepcopy(layout)
    out.wires = []
    if not any(moved.values()):
        return out
    pins = {}
    for d in n.devices:
        if d.id in sc.pl:
            for pin, net in d.pins.items():
                if pin in SYMBOLS[d.type].pins:
                    pins.setdefault(net, []).append((d.id, pin_position(sc.pl[d.id], d.type, pin)))
    boxes = [bbox(sc.pl[i], sc.dev[i].type) for i in sc.pl]
    left, right = min(b[0] for b in boxes), max(b[2] for b in boxes)
    for q in [*out.ports, *out.labels]:                    # a port or name tag follows the pin it sits at,
        if q in out.ports and (q.x < left or q.x > right):  # except a port at the drawing's edge: it stays there
            continue
        near = min(pins.get(q.net, []), key=lambda ip: (abs(ip[1][1] - q.y), abs(ip[1][0] - q.x)), default=None)
        if near is not None:
            q.x += moved.get(near[0], 0)
    for p in out.placements:
        p.x += moved.get(p.device, 0)
    return out
