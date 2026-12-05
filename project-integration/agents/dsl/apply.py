"""
Apply edits to a layout:  apply(edits, netlist, layout, structure) -> ApplyResult

Edits run one by one on a copy. An edit is rejected, with a reason for the model, when it does not
parse, names something unknown, breaks a precondition (MIRROR on a pair the structure does not call
symmetric, STACK on devices not in series, ...), changes nothing, or would add a problem that
agents.ir.check_layout reports (problems already there, e.g. a source drawing's diagonal crossover
wires, are not held against it). Rejected edits leave the layout as it was; with atomic=True one
rejection cancels the whole batch.

Connectivity cannot change: operators move, turn and restyle symbols, ports, labels and rails, and
never touch the netlist or a pin's net. A geometric edit invalidates the routing, so all wires are
dropped and the router must run again (only the router writes wires). Name labels sitting on a
device's pin travel with the device.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from agents.dsl.edits import (Align, Edit, EditError, Flip, Labelize, MirrorPair, Move, Name, OrderStages,
                              PlaceBias, Reorder, Rotate, SetPortStyle, ShowBody, Space, Stack, Swap, parse_edit)
from agents.dsl.geometry import FLIP_H, FLIP_V, channel_x, gate_side, rot_matrix, transform_orientation
from agents.ir import (BlockKind, DeviceType, Layout, NetLabel, Netlist, PortStyle, Rail, Structure, bbox,
                       check_layout, pin_position)
from agents.rubric.structure_lite import CHANNEL, rails

MOS = (DeviceType.NMOS, DeviceType.PMOS)
STYLE_ONLY = (Name, SetPortStyle, ShowBody)          # edits that keep the routing


@dataclass
class ApplyResult:
    layout: Layout
    applied: list[Edit] = field(default_factory=list)
    rejected: list[tuple[object, str]] = field(default_factory=list)   # (edit or raw JSON, reason)


class _Ctx:
    def __init__(self, n: Netlist, layout: Layout, s: Structure | None) -> None:
        self.n, self.layout, self.s = n, layout, s
        self.dev = {d.id: d for d in n.devices}
        self.pl = {p.device: p for p in layout.placements}

    def device(self, i: str):
        if i not in self.dev:
            raise EditError(f"unknown device {i!r}")
        if i not in self.pl:
            raise EditError(f"device {i!r} is not placed")
        return self.dev[i], self.pl[i]

    def devices(self, ids, at_least: int = 1):
        if len(set(ids)) != len(ids):
            raise EditError("a device is listed twice")
        if len(ids) < at_least:
            raise EditError(f"needs at least {at_least} devices")
        return [self.device(i) for i in ids]

    def cx(self, i: str) -> int:
        return channel_x(self.pl[i], self.dev[i].type)

    def change(self, i: str, fn) -> None:
        """Change a placement with fn(placement); name labels on its pins move along."""
        d, p = self.device(i)
        before = {net: pin_position(p, d.type, pin) for pin, net in d.pins.items() if pin in _pins(d)}
        fn(p)
        for net, old in before.items():
            new = pin_position(p, d.type, next(pin for pin, x in d.pins.items() if x == net and pin in _pins(d)))
            for lb in self.layout.labels:
                if lb.net == net and (lb.x, lb.y) == old:
                    lb.x, lb.y = new

    def shift(self, i: str, dx: int, dy: int) -> None:
        def go(p):
            p.x += dx
            p.y += dy
        self.change(i, go)

    def extent(self, ids) -> tuple[int, int]:
        boxes = [bbox(self.pl[i], self.dev[i].type) for i in ids]
        return min(b[0] for b in boxes), max(b[2] for b in boxes)


def _pins(d):
    from agents.ir import SYMBOLS
    return SYMBOLS[d.type].pins if d.type in SYMBOLS else {}


# ----------------------------------------------------------------------------- operators

def _move(c: _Ctx, e: Move) -> None:
    for item in e.items:
        kind, _, net = item.partition(":")
        if not net:
            c.shift(item, e.dx, e.dy)
            continue
        group = {"port": c.layout.ports, "label": c.layout.labels, "rail": c.layout.rails}.get(kind)
        if group is None:
            raise EditError(f"MOVE: {item!r} is neither a device nor port:/label:/rail:<net>")
        hit = [x for x in group if x.net == net]
        if not hit:
            raise EditError(f"MOVE: no {kind} on net {net!r}")
        for x in hit:
            if isinstance(x, Rail):
                x.x_min, x.x_max, x.y = x.x_min + e.dx, x.x_max + e.dx, x.y + e.dy
            else:
                x.x, x.y = x.x + e.dx, x.y + e.dy


def _align(c: _Ctx, e: Align) -> None:
    c.devices(e.devices, 2)
    ref = e.ref or e.devices[0]
    if ref not in e.devices:
        raise EditError(f"ALIGN: ref {ref!r} is not one of the devices")
    for i in e.devices:
        if i != ref:
            if e.axis == "row":
                c.shift(i, 0, c.pl[ref].y - c.pl[i].y)
            else:
                c.shift(i, c.cx(ref) - c.cx(i), 0)


def _symmetric(c: _Ctx, a: str, b: str) -> bool:
    if c.s is None:
        raise EditError("MIRROR needs the circuit structure (which pairs are symmetric)")
    pair = {a, b}
    return any(set(p) == pair for g in c.s.symmetry for p in g.pairs) or \
        any(pair <= set(bl.devices) and bl.kind in (BlockKind.DIFF_PAIR, BlockKind.CURRENT_MIRROR, BlockKind.OTHER)
            for bl in c.s.blocks)


def _set_gate_side(c: _Ctx, i: str, side: int) -> None:
    """Turn a transistor so its gate points left (-1) or right (+1), keeping its drain/source line."""
    d, p = c.device(i)
    if gate_side(p, d.type) not in (0, side):
        x0 = c.cx(i)
        c.change(i, lambda q: transform_orientation(q, FLIP_H))
        c.shift(i, x0 - c.cx(i), 0)


def _mirror(c: _Ctx, e: MirrorPair) -> None:
    (da, _), (db, _) = c.device(e.a), c.device(e.b)
    if da.type != db.type:
        raise EditError(f"MIRROR: {e.a} and {e.b} are different device types")
    if not _symmetric(c, e.a, e.b):
        raise EditError(f"MIRROR: the structure does not mark {e.a} and {e.b} as a symmetric pair")
    left, right = sorted((e.a, e.b), key=lambda i: (c.cx(i), i == e.b))
    if e.gates != "keep" and da.type in CHANNEL:
        _set_gate_side(c, left, -1 if e.gates == "outward" else 1)
    x_right = c.cx(right)
    lp = c.pl[left]

    def mirror_of_left(q):
        q.rotation, q.mirror = lp.rotation, lp.mirror
        transform_orientation(q, FLIP_H)
        q.y = lp.y
    c.change(right, mirror_of_left)
    c.shift(right, x_right - c.cx(right), 0)


def _flip(c: _Ctx, e: Flip) -> None:
    c.change(e.device, lambda p: transform_orientation(p, FLIP_H if e.direction == "horizontal" else FLIP_V))


def _rotate(c: _Ctx, e: Rotate) -> None:
    c.change(e.device, lambda p: transform_orientation(p, rot_matrix(e.degrees)))


def _swap(c: _Ctx, e: Swap) -> None:
    (da, pa), (db, pb) = c.devices([e.a, e.b], 2)
    if da.type != db.type:
        raise EditError(f"SWAP: {e.a} is a {da.type.value}, {e.b} a {db.type.value}")
    sa, sb = (pa.x, pa.y, pa.rotation, pa.mirror), (pb.x, pb.y, pb.rotation, pb.mirror)

    def put(state):
        def go(p):
            p.x, p.y, p.rotation, p.mirror = state
        return go
    c.change(e.a, put(sb))
    c.change(e.b, put(sa))


def _order_stages(c: _Ctx, e: OrderStages) -> None:
    if c.s is None or not c.s.stages:
        raise EditError("ORDER_STAGES needs the circuit's stages")
    stages = {st.id: [i for i in st.devices if i in c.pl] for st in c.s.stages}
    stages = {k: v for k, v in stages.items() if v}
    if sorted(e.order) != sorted(stages):
        raise EditError(f"ORDER_STAGES: order must list each stage once: {sorted(stages)}")
    start = min(c.extent(v)[0] for v in stages.values())
    for sid in e.order:
        lo, hi = c.extent(stages[sid])
        for i in stages[sid]:
            c.shift(i, start - lo, 0)
        start = hi + (start - lo) + e.gap


def _series(c: _Ctx, a: str, b: str) -> bool:
    supply, ground = rails(c.n)
    def conduct(d):
        nets = [d.pins[p] for p in CHANNEL[d.type] if p in d.pins] if d.type in CHANNEL else list(d.pins.values())
        return set(nets) - supply - ground
    return bool(conduct(c.dev[a]) & conduct(c.dev[b]))


def _stack(c: _Ctx, e: Stack) -> None:
    c.devices(e.devices, 2)
    for a, b in zip(e.devices, e.devices[1:]):
        if not _series(c, a, b):
            raise EditError(f"STACK: {a} and {b} share no node, so they are not in series")
    top = e.devices[0]
    for k, i in enumerate(e.devices[1:], 1):
        c.shift(i, c.cx(top) - c.cx(i), c.pl[top].y + k * e.pitch - c.pl[i].y)


def _place_bias(c: _Ctx, e: PlaceBias) -> None:
    if c.s is None:
        raise EditError("PLACE_BIAS needs the circuit structure")
    aux = [i for i in c.s.bias_devices if i in c.pl]
    core = [i for st in c.s.stages for i in st.devices if i in c.pl]
    if not aux or not core:
        raise EditError("PLACE_BIAS: no auxiliary devices or no signal stages in this circuit")
    (g0, g1), (k0, k1) = c.extent(aux), c.extent(core)
    dx = (k0 - e.gap - g1) if e.side == "left" else (k1 + e.gap - g0)
    for i in aux:
        c.shift(i, dx, 0)


def _space(c: _Ctx, e: Space) -> None:
    c.devices(e.devices, 2)
    key = (lambda i: c.pl[i].x) if e.axis == "x" else (lambda i: c.pl[i].y)
    order = sorted(e.devices, key=key)
    first = key(order[0])
    for k, i in enumerate(order[1:], 1):
        delta = first + k * e.pitch - key(i)
        c.shift(i, delta if e.axis == "x" else 0, delta if e.axis == "y" else 0)


def _net_pins(c: _Ctx, net: str) -> list[tuple[int, int]]:
    pts = []
    for d in c.n.devices:
        if d.id in c.pl:
            for pin, x in d.pins.items():
                if x == net and pin in _pins(d):
                    pts.append(pin_position(c.pl[d.id], d.type, pin))
    return pts


def _reorder(c: _Ctx, e: Reorder) -> None:
    """Stage 3's column ordering (agents/place/order.py), called by the L1 agents as an edit."""
    from agents.place.order import reorder
    try:
        new = reorder(c.n, c.layout, c.s, e.scope, e.swap)
    except ValueError as err:
        raise EditError(f"REORDER: {err}") from None
    c.layout.placements, c.layout.ports, c.layout.labels = new.placements, new.ports, new.labels


def _labelize(c: _Ctx, e: Labelize) -> None:
    supply, ground = rails(c.n)
    if e.net not in c.n.nets():
        raise EditError(f"LABELIZE: unknown net {e.net!r}")
    if e.net in supply | ground:
        raise EditError("LABELIZE: supply and ground use rails and ground symbols, not labels")
    pts = sorted(set(_net_pins(c, e.net)))
    if len(pts) < 2:
        raise EditError(f"LABELIZE: {e.net} has fewer than two pins")
    have = {(lb.x, lb.y) for lb in c.layout.labels if lb.net == e.net}
    c.layout.labels += [NetLabel(e.net, x, y) for x, y in pts if (x, y) not in have]
    c.layout.wires = [w for w in c.layout.wires if w.net != e.net]


def _name(c: _Ctx, e: Name) -> None:
    if e.net not in c.n.nets():
        raise EditError(f"NAME: unknown net {e.net!r}")
    if any(lb.net == e.net for lb in c.layout.labels) or any(p.net == e.net for p in c.layout.ports):
        raise EditError(f"NAME: {e.net} is already named")
    x, y = sorted(_net_pins(c, e.net))[0]
    c.layout.labels.append(NetLabel(e.net, x, y))


def _set_port_style(c: _Ctx, e: SetPortStyle) -> None:
    ports = [p for p in c.layout.ports if p.net == e.net]
    if not ports:
        raise EditError(f"SET_PORT_STYLE: no port on net {e.net!r}")
    for p in ports:
        p.style = PortStyle(e.style)


def _show_body(c: _Ctx, e: ShowBody) -> None:
    d, p = c.device(e.device)
    if d.type not in MOS:
        raise EditError(f"SHOW_BODY: {e.device} is not a MOS transistor")
    p.show_body = e.show


OPERATORS = {Move: _move, Align: _align, MirrorPair: _mirror, Flip: _flip, Rotate: _rotate, Swap: _swap,
             Reorder: _reorder,
             OrderStages: _order_stages, Stack: _stack, PlaceBias: _place_bias, Space: _space,
             Labelize: _labelize, Name: _name, SetPortStyle: _set_port_style, ShowBody: _show_body}


def apply_one(edit: Edit | dict, n: Netlist, layout: Layout, s: Structure | None = None) -> Layout:
    """One edit on a copy of the layout; EditError if it cannot be applied."""
    e = parse_edit(edit) if isinstance(edit, dict) else edit
    trial = copy.deepcopy(layout)
    OPERATORS[type(e)](_Ctx(n, trial, s), e)
    if trial == layout:
        raise EditError("the edit changes nothing")
    if not isinstance(e, STYLE_ONLY + (Labelize,)):
        trial.wires = []                     # geometry changed: the router must run again
    new = [p for p in check_layout(n, trial, s) if p not in set(check_layout(n, layout, s))]
    if new:                                  # only problems this edit introduces count against it
        raise EditError(f"the result would be invalid: {'; '.join(new[:3])}")
    return trial


def apply(edits, n: Netlist, layout: Layout, s: Structure | None = None, atomic: bool = False) -> ApplyResult:
    """Apply edits in order; rejected ones are reported with their reason and skipped."""
    out = ApplyResult(layout)
    for raw in edits:
        try:
            e = parse_edit(raw) if isinstance(raw, dict) else raw
            out.layout = apply_one(e, n, out.layout, s)
            out.applied.append(e)
        except EditError as err:
            out.rejected.append((raw, str(err)))
            if atomic:
                return ApplyResult(layout, [], out.rejected)
    return out
