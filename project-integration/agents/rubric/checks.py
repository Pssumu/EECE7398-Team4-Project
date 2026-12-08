"""
Rubric code checks (docs/DEVELOPMENT_PLAN.md step 2, rubric v0.2). One function per convention:

    check(netlist, layout, structure) -> CheckResult(score in [0, 1] or None, items, violations)

score None means "does not apply" (e.g. no differential pair for R4, no wires for R12). Every score
is the fraction of passed items, so a violation always names the devices (or nets) involved; the
critic agent turns those into critiques. Thresholds and weights live in rubric.yaml.

Implemented: R1-R6, R11-R15, and the code parts of R7 and R9. R8 (feedback paths) and R10 belong
to the vision model (plan step 5): Razavi draws feedback as a routing pattern (ag-276: a vertical
divider with a return wire along the bottom), which no element-orientation rule captures.

The rubric scores drawing conventions. The symmetry and grouping that are part of correctness
(matched pairs on one row, half circuits not crossed, stages not mixed) are checked separately in
agents/rubric/structural.py (SYM, GRP); the gate never lets them get worse. R4, R5, R7 and R11
keep the habits around them (gates outward, tail centred, stages left to right, bias on one side,
bias-line rows), which textbooks also break.

Geometry: grid units, y grows downward ("above" = smaller y). Pin positions come from agents.ir
(same symbols as the gallery). "Channel x" of a transistor is the x of its drain/source (collector/
emitter) line.
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from agents.ir import (BlockKind, DeviceType, Layout, NetRole, Netlist, PortStyle, Structure, bbox,
                       pin_position)
from agents.rubric.structure_lite import CHANNEL, CONTROL, MOS, body_shown, rails, switches

RUBRIC_FILE = Path(__file__).with_name("rubric.yaml")


@dataclass
class CheckResult:
    id: str
    score: float | None                     # None = not applicable
    items: int = 0
    violations: list[tuple[list[str], str]] = field(default_factory=list)   # (devices / nets, why)


def _result(cid: str, passed: int, items: int, violations) -> CheckResult:
    return CheckResult(cid, (passed / items) if items else None, items, violations)


class _Geo:
    """Pin and placement lookups for one netlist + layout."""

    def __init__(self, n: Netlist, layout: Layout) -> None:
        self.n = n
        self.dev = {d.id: d for d in n.devices}
        self.pl = {p.device: p for p in layout.placements if p.device in self.dev}

    def pin(self, dev_id: str, pin: str) -> tuple[int, int]:
        return pin_position(self.pl[dev_id], self.dev[dev_id].type, pin)

    def channel_x(self, dev_id: str) -> float:
        d = self.dev[dev_id]
        if d.type in CHANNEL:
            return self.pin(dev_id, CHANNEL[d.type][0])[0]
        return self.pl[dev_id].x

    def gate_side(self, dev_id: str) -> int:
        """-1 if the gate (base) points left of the channel, +1 if right, 0 otherwise."""
        d = self.dev[dev_id]
        if d.type not in CONTROL:
            return 0
        gx = self.pin(dev_id, CONTROL[d.type])[0]
        return (gx > self.channel_x(dev_id)) - (gx < self.channel_x(dev_id))

    def y(self, dev_id: str) -> int:
        return self.pl[dev_id].y

    def bbox(self, dev_id: str):
        return bbox(self.pl[dev_id], self.dev[dev_id].type)

    def placed(self) -> list[str]:
        return list(self.pl)

    def extent(self) -> tuple[float, float, float]:
        xs = [x for i in self.placed() for x in (self.bbox(i)[0], self.bbox(i)[2])]
        return min(xs), max(xs), (min(xs) + max(xs)) / 2


# ----------------------------------------------------------------------------- R1

def r1_supply_top_ground_bottom(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Supply symbols above all parts; each ground symbol at or below the ground pin nearest to it."""
    g = _Geo(n, layout)
    supply, ground = rails(n)
    if not g.placed():
        return _result("R1", 0, 0, [])
    top = min(g.bbox(i)[1] for i in g.placed())
    markers = [(m.net, m.x, m.y) for m in [*layout.labels, *layout.ports]] + \
              [(r.net, (r.x_min + r.x_max) / 2, r.y) for r in layout.rails]
    gpins = [g.pin(d.id, p) for d in n.devices if d.id in g.pl for p, net in d.pins.items() if net in ground]
    passed = items = 0
    bad = []
    for net, x, y in markers:
        if net in supply:
            items += 1
            if y <= top:
                passed += 1
            else:
                bad.append(([net], f"supply symbol at y={y} is below the top of the parts (y={top})"))
        elif net in ground and gpins:
            items += 1
            px, py = min(gpins, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)
            if y >= py:
                passed += 1
            else:
                bad.append(([net], f"ground symbol at y={y} is above the ground pin it serves (y={py})"))
    return _result("R1", passed, items, bad)


# ----------------------------------------------------------------------------- R2

HIGH_END = {DeviceType.NMOS: "D", DeviceType.PMOS: "S", DeviceType.NPN: "C", DeviceType.PNP: "E"}
LOW_END = {DeviceType.NMOS: "S", DeviceType.PMOS: "D", DeviceType.NPN: "E", DeviceType.PNP: "C"}


def r2_mos_orientation(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """MOS upright (D and S on one vertical line), PMOS source up, NMOS source down; and, in a
    branch, higher potential drawn higher (Razavi p. 9, p. 34): where one transistor's low end
    (NMOS S, PMOS D, NPN E, PNP C) meets another's high end, the first is drawn above. Two high or
    two low ends meeting (a folded-cascode node, a differential pair's sources) set no order.
    Clocked switches are left out: textbooks draw them horizontally."""
    g = _Geo(n, layout)
    supply, ground = rails(n)
    passed = items = 0
    bad = []
    sw = switches(n, s.net_roles if s else None)
    mos = [d for d in n.devices if d.type in MOS and d.id in g.pl and d.id not in sw]
    for d in mos:
        (dx, dy), (sx, sy) = g.pin(d.id, "D"), g.pin(d.id, "S")
        items += 1
        upright = dx == sx and ((sy > dy) if d.type is DeviceType.NMOS else (sy < dy))
        if upright:
            passed += 1
        else:
            bad.append(([d.id], f"{d.type.value.upper()} not drawn upright with "
                                f"{'source down' if d.type is DeviceType.NMOS else 'source up'}"))
    trans = [d for d in n.devices if d.type in HIGH_END and d.id in g.pl and d.id not in sw]
    for up in trans:
        for down in trans:
            net = up.pins.get(LOW_END[up.type])
            if up is down or net in supply or net in ground or net != down.pins.get(HIGH_END[down.type]):
                continue
            items += 1
            if g.y(up.id) < g.y(down.id):
                passed += 1
            else:
                bad.append(([up.id, down.id], f"{up.id} feeds {down.id} through {net} (higher potential) "
                                              f"but is not drawn above it"))
    return _result("R2", passed, items, bad)


# ----------------------------------------------------------------------------- R3

def _stem(name: str) -> str:
    return re.sub(r"(\+|-|p|n|m|1|2|_bar|bar|b)$", "", re.sub(r"[_\s]", "", name.lower()))


def port_roles(n: Netlist, s: Structure | None) -> dict[str, NetRole]:
    from agents.rubric.structure_lite import net_role
    roles = dict(s.net_roles) if s else {}
    for net in n.ports:
        if net not in roles and (r := net_role(net)):
            roles[net] = r
    return roles


def differential_port_pairs(nets: list[str]) -> list[tuple[str, str]]:
    stems: dict[str, list[str]] = {}
    for net in sorted(set(nets)):
        stems.setdefault(_stem(net), []).append(net)
    return [tuple(v) for v in stems.values() if len(v) == 2]


def r3_signal_flow(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Single-ended: inputs not on the right, outputs not on the left, outputs right of inputs.
    Differential port pairs: mirrored on both sides of the axis, or both on the input (left) /
    output (non-left) side."""
    g = _Geo(n, layout)
    if not g.placed():
        return _result("R3", 0, 0, [])
    roles = port_roles(n, s)
    lo, hi, axis = g.extent()
    band = 0.15 * (hi - lo)
    side = lambda x: "left" if x < axis - band else "right" if x > axis + band else "centre"
    ports: dict[str, list[tuple[int, int]]] = {}
    for p in layout.ports:
        if roles.get(p.net) in (NetRole.INPUT, NetRole.OUTPUT):
            ports.setdefault(p.net, []).append((p.x, p.y))
    passed = items = 0
    bad = []
    paired: set[str] = set()

    def pair_axis(a: str, b: str) -> float:
        """Axis of the device pair these two ports drive (inputs: gates) or come from (outputs:
        drains), so a block beside another block is judged on its own axis (e.g. ag-1046)."""
        for d1 in n.devices:
            for d2 in n.devices:
                if d1.type == d2.type and d1.type in CONTROL and d1.id in g.pl and d2.id in g.pl:
                    p1 = d1.pins.get(CONTROL[d1.type]) if roles[a] is NetRole.INPUT else d1.pins.get(CHANNEL[d1.type][0])
                    p2 = d2.pins.get(CONTROL[d2.type]) if roles[a] is NetRole.INPUT else d2.pins.get(CHANNEL[d2.type][0])
                    if (p1, p2) == (a, b):
                        return (g.channel_x(d1.id) + g.channel_x(d2.id)) / 2
        return axis

    for role in (NetRole.INPUT, NetRole.OUTPUT):
        nets = [net for net in ports if roles[net] is role]
        for a, b in differential_port_pairs(nets):
            paired |= {a, b}
            xa, xb = ports[a][0][0], ports[b][0][0]
            ax = pair_axis(a, b)
            mirrored = (xa - ax) * (xb - ax) < 0
            same_side_ok = (side(xa) == side(xb) == "left") if role is NetRole.INPUT else \
                ("left" not in (side(xa), side(xb)))
            items += 1
            if mirrored or same_side_ok:
                passed += 1
            else:
                bad.append(([a, b], f"differential {role.value}s {a}/{b} neither mirrored nor on the "
                                    f"{'left' if role is NetRole.INPUT else 'output'} side"))
    single_in = [(net, x) for net, pts in ports.items() if net not in paired and roles[net] is NetRole.INPUT for x, _ in pts]
    single_out = [(net, x) for net, pts in ports.items() if net not in paired and roles[net] is NetRole.OUTPUT for x, _ in pts]
    for net, x in single_in:
        items += 1
        if side(x) != "right":
            passed += 1
        else:
            bad.append(([net], f"input {net} on the right side"))
    for net, x in single_out:
        items += 1
        if side(x) != "left":
            passed += 1
        else:
            bad.append(([net], f"output {net} on the left side"))
    all_in = [x for pts in (ports[k] for k in ports if roles[k] is NetRole.INPUT) for x, _ in pts]
    all_out = [x for pts in (ports[k] for k in ports if roles[k] is NetRole.OUTPUT) for x, _ in pts]
    if all_in and all_out:
        items += 1
        if statistics.mean(all_out) >= statistics.mean(all_in) - band:
            passed += 1
        else:
            bad.append(([], "outputs lie left of the inputs: signal flows right to left"))
    return _result("R3", passed, items, bad)


# ----------------------------------------------------------------------------- R4

def r4_symmetry(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Per symmetry group: the differential pair as mirror images with gates outward (toward the
    inputs), every other pair centred on a shared axis, on-axis devices (tail) centred on the rail
    side of the pair (below an NMOS pair, above a PMOS pair).
    Other pairs may face either way: Razavi draws cascode pairs fed by one bias line with both
    gates on the same side (ag-364 M3/M4, M7/M8) and mirror loads with gates facing each other.
    The branches may have their own axis beside the pair (folded cascode: Razavi ag-329, the gallery
    guide), so the first pair after the differential pair may set a second axis."""
    g = _Geo(n, layout)
    if s is None:
        return _result("R4", 0, 0, [])
    diff = {frozenset(b.devices) for b in s.blocks if b.kind is BlockKind.DIFF_PAIR}
    passed = items = 0
    bad = []
    for grp in s.symmetry:
        pairs = [p for p in grp.pairs if p[0] in g.pl and p[1] in g.pl]
        if not pairs:
            continue
        a0, b0 = pairs[0]
        axis = (g.channel_x(a0) + g.channel_x(b0)) / 2
        axes = [axis]
        for k, (a, b) in enumerate(pairs):
            if frozenset((a, b)) in diff:
                left, right = sorted((a, b), key=g.channel_x)
                items += 1
                if (g.gate_side(left), g.gate_side(right)) == (-1, 1):
                    passed += 1
                else:
                    bad.append(([a, b], "gates of the differential pair do not face outward"))
            if k:
                items += 1
                mid = (g.channel_x(a) + g.channel_x(b)) / 2
                if any(abs(mid - ax) <= 1 for ax in axes):
                    passed += 1
                elif k == 1:
                    passed += 1
                    axes.append(mid)              # branches beside the pair: their own axis
                else:
                    bad.append(([a, b], f"pair centred at x={mid}, axis at x={' or '.join(map(str, axes))}"))
        # the tail sits on the rail side of its pair: below an NMOS/NPN pair, above a PMOS/PNP pair
        # (Allen & Holberg ag-1028: M8 above the PMOS pair M6/M7; the vision critic pointed it out)
        up = g.dev[a0].type in (DeviceType.PMOS, DeviceType.PNP)
        for t in grp.on_axis:
            if t not in g.pl:
                continue
            items += 1
            side_ok = g.y(t) < max(g.y(a0), g.y(b0)) if up else g.y(t) > min(g.y(a0), g.y(b0))
            if abs(g.channel_x(t) - axis) <= 1 and side_ok:
                passed += 1
            else:
                bad.append(([t, a0, b0], f"tail not centred {'above' if up else 'below'} its pair"))
    return _result("R4", passed, items, bad)


# ----------------------------------------------------------------------------- R5

def r5_stages(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Stages ordered left to right (or outward from the axis when every stage is centred on it,
    as in fully differential circuits) and not interleaved."""
    g = _Geo(n, layout)
    if s is None or len(s.stages) < 2 or not g.placed():
        return _result("R5", 0, 0, [])
    lo, hi, axis = g.extent()
    # transistors only: compensation and coupling passives legitimately sit between stages
    stages = [[i for i in st.devices if i in g.pl and g.dev[i].type in CHANNEL]
              for st in sorted(s.stages, key=lambda st: st.order)]
    stages = [st for st in stages if st]
    if len(stages) < 2:
        return _result("R5", 0, 0, [])
    centred = all(abs(statistics.mean(g.channel_x(i) for i in st) - axis) <= 0.1 * (hi - lo) for st in stages)
    pos = (lambda i: abs(g.channel_x(i) - axis)) if centred else g.channel_x
    passed = items = 0
    bad = []
    for k in range(len(stages) - 1):
        items += 1
        if statistics.mean(map(pos, stages[k + 1])) > statistics.mean(map(pos, stages[k])):
            passed += 1
        else:
            bad.append((stages[k + 1], f"stage {k + 2} is not {'outside' if centred else 'right of'} stage {k + 1}"))
    spans = [(min(map(pos, st)), max(map(pos, st))) for st in stages]
    for k, st in enumerate(stages):
        for i in st:
            items += 1
            inside = [j + 1 for j, (a, b) in enumerate(spans) if j != k and a < pos(i) < b]
            if not inside:
                passed += 1
            else:
                bad.append(([i], f"device of stage {k + 1} sits inside stage {inside[0]}"))
    return _result("R5", passed, items, bad)


# ----------------------------------------------------------------------------- R6

def series_edges(n: Netlist) -> list[tuple[str, str, str, str, str]]:
    """(net, dev_a, pin_a, dev_b, pin_b) for nets that join exactly two channel terminals, one of
    them a transistor's: the links of a current branch. Capacitors carry no branch current (a load
    capacitor is drawn beside its node) and clocked switches are horizontal, so both are left out."""
    supply, ground = rails(n)
    sw = switches(n)
    term: dict[str, list[tuple[str, str]]] = {}
    for d in n.devices:
        if d.type is DeviceType.CAPACITOR or d.id in sw:
            continue
        pins = CHANNEL.get(d.type, tuple(d.pins))
        for p in pins:
            if p in d.pins:
                term.setdefault(d.pins[p], []).append((d.id, p))
    out = []
    types = {d.id: d.type for d in n.devices}
    for net, ts in term.items():
        if net in supply or net in ground or len(ts) != 2 or ts[0][0] == ts[1][0]:
            continue
        (a, pa), (b, pb) = ts
        if types[a] in CHANNEL or types[b] in CHANNEL:
            out.append((net, a, pa, b, pb))
    return out


def r6_branch_columns(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Each branch link (two devices in series, one a transistor) is stacked: the joined pins share x."""
    g = _Geo(n, layout)
    passed = items = 0
    bad = []
    for net, a, pa, b, pb in series_edges(n):
        if a not in g.pl or b not in g.pl:
            continue
        items += 1
        (xa, ya), (xb, yb) = g.pin(a, pa), g.pin(b, pb)
        if xa == xb and g.y(a) != g.y(b):
            passed += 1
        else:
            bad.append(([a, b], f"{a} and {b} are in series (net {net}) but not stacked in one column"))
    return _result("R6", passed, items, bad)


# ----------------------------------------------------------------------------- R11

def row_groups(n: Netlist, s: Structure | None) -> list[list[str]]:
    """Devices that should share a row: MOS of one type sharing both the gate and the source net
    (mirrors, current sources on one bias line). A gate net alone is not enough: one control line
    may drive devices with different roles (ag-1133). Matched pairs on one row is part of
    structural correctness (agents/rubric/structural.py, SYM), so those pairs are not repeated here."""
    supply, ground = rails(n)
    matched = {frozenset(p) for grp in (s.symmetry if s else []) for p in grp.pairs}
    by_gate: dict[tuple, list[str]] = {}
    for d in n.devices:
        if d.type in MOS and d.pins["G"] not in supply | ground:
            by_gate.setdefault((d.type, d.pins["G"], d.pins["S"]), []).append(d.id)
    groups = [v for v in by_gate.values() if len(v) >= 2 and frozenset(v) not in matched]
    seen, out = set(), []
    for grp in groups:
        key = frozenset(grp)
        if key not in seen:
            seen.add(key)
            out.append(grp)
    return out


def r11_rows(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Devices on one bias line (same gate and source) share a row."""
    g = _Geo(n, layout)
    passed = items = 0
    bad = []
    for grp in row_groups(n, s):
        grp = [i for i in grp if i in g.pl]
        if len(grp) < 2:
            continue
        row = statistics.median_low(g.y(i) for i in grp)
        for i in grp:
            items += 1
            if g.y(i) == row:
                passed += 1
            else:
                bad.append(([i, *[j for j in grp if j != i]], f"{i} is off the row of {', '.join(j for j in grp if j != i)}"))
    return _result("R11", passed, items, bad)


# ----------------------------------------------------------------------------- R12

def _on_segment(p, a, b) -> bool:
    (x, y), (x0, y0), (x1, y1) = p, a, b
    if x0 == x1:
        return x == x0 and min(y0, y1) <= y <= max(y0, y1)
    if y0 == y1:
        return y == y0 and min(x0, x1) <= x <= max(x0, x1)
    return False


def r12_wiring(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """No four-way joins; no wire end touching a wire of another net; matched inputs, equal leads."""
    if not layout.wires:
        return _result("R12", 0, 0, [])
    segs = [(w.net, a, b) for w in layout.wires for a, b in zip(w.points, w.points[1:])]
    ends = [(w.net, p) for w in layout.wires for p in (w.points[0], w.points[-1])]
    passed = items = 0
    bad = []
    by_net: dict[str, list] = {}
    for net, a, b in segs:
        by_net.setdefault(net, []).append((a, b))
    for net, ss in by_net.items():
        points = {p for a, b in ss for p in (a, b)}
        for p in points:
            degree = sum((a == p) + (b == p) + 2 * (a != p and b != p and _on_segment(p, a, b)) for a, b in ss)
            if degree >= 3:
                items += 1
                if degree == 3:
                    passed += 1
                else:
                    bad.append(([net], f"four-way join of {net} at {p}"))
    for net, p in ends:
        items += 1
        other = [o for o, a, b in segs if o != net and _on_segment(p, a, b)]
        if not other:
            passed += 1
        else:
            bad.append(([net, other[0]], f"wire end of {net} at {p} touches a wire of {other[0]}"))
    roles = port_roles(n, s)
    ins = [p.net for p in layout.ports if roles.get(p.net) is NetRole.INPUT]
    port_at = {p.net: (p.x, p.y) for p in layout.ports}
    g = _Geo(n, layout)
    axis = g.extent()[2] if g.placed() else 0
    for a, b in differential_port_pairs(ins):
        if (port_at[a][0] - axis) * (port_at[b][0] - axis) >= 0:
            continue        # both inputs on one side (e.g. Razavi ag-142): one lead must go around
        lead = []
        for net in (a, b):
            ws = [w for w in layout.wires if w.net == net and port_at[net] in (w.points[0], w.points[-1])]
            lead.append(sum(abs(x1 - x0) + abs(y1 - y0) for x0, y0, x1, y1 in
                            ((p[0], p[1], q[0], q[1]) for p, q in zip(ws[0].points, ws[0].points[1:])))
                        if ws else None)
        if None not in lead:
            items += 1
            if abs(lead[0] - lead[1]) <= 1:
                passed += 1
            else:
                bad.append(([a, b], f"input leads of {a}/{b} differ: {lead[0]} vs {lead[1]}"))
    return _result("R12", passed, items, bad)


# ----------------------------------------------------------------------------- R13

PART_AREA = 36            # one part = 60 x 60 px = 6 x 6 grid units (Analog Canvas drawing guide)
MARGIN = 8                # + 80 px on each axis


def r13_compactness(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Area use, nearest-neighbour spacing, no long wires across the sheet, aspect ratio.
    Each part is scored 0-1 and the score is their mean (items = number of parts scored)."""
    g = _Geo(n, layout)
    pts = [(g.pl[i].x, g.pl[i].y) for i in g.placed()]
    if len(pts) < 2:
        return _result("R13", 0, 0, [])
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    w, h = max(xs) - min(xs) + MARGIN, max(ys) - min(ys) + MARGIN
    util = len(pts) * PART_AREA / (w * h)
    nn = statistics.median(min(math.dist(p, q) for q in pts if q is not p) for p in pts)
    parts = {"area use": min(1.0, max(0.0, (util - 0.20) / 0.25)),        # 0.45 -> 1, 0.20 -> 0
             "spacing": min(1.0, max(0.0, (12 - nn) / 6)),                 # median NN 6 -> 1, 12 -> 0
             "aspect": 1.0 if max(w, h) / min(w, h) <= 3.5 else 3.5 / (max(w, h) / min(w, h))}
    if layout.wires:
        long_ = [wi.net for wi in layout.wires
                 if any(abs(b[0] - a[0]) + abs(b[1] - a[1]) > 25 for a, b in zip(wi.points, wi.points[1:]))]
        parts["no long wires"] = 1 - len(long_) / len(layout.wires)
    bad = [([], f"{k}: {v:.2f}") for k, v in parts.items() if v < 1]
    detail = f" (area use {util:.2f}, median spacing {nn:.1f}, aspect {max(w, h) / min(w, h):.1f})"
    if bad:
        bad[0] = (bad[0][0], bad[0][1] + detail)
    return CheckResult("R13", statistics.mean(parts.values()), len(parts), bad)


# ----------------------------------------------------------------------------- R7

def aux_devices(n: Netlist, s: Structure, g: "_Geo") -> list[str]:
    """Auxiliary devices R7 places: those in no stage, except mirror halves of a signal-path device
    (same gate and source net). A mirror's halves belong side by side (R4, R11), which is where
    Allen & Holberg draw M10 next to M11 (Fig. P6.3-13, ag-988)."""
    core = {i for st in s.stages for i in st.devices}
    key = lambda d: (d.type, d.pins.get("G"), d.pins.get("S")) if d.type in MOS else None
    core_keys = {key(d) for d in n.devices if d.id in core and key(d)}
    return [d.id for d in n.devices if d.id in s.bias_devices and d.id in g.pl and key(d) not in core_keys]


def r7_auxiliary_side(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Code part of R7: devices outside every signal stage (bias generators, start-up) sit together
    on one side of the signal path: all left of it or all right of it (Razavi ag-344 left, ag-383
    right). The "bias nets labelled" half is left to the vision model."""
    g = _Geo(n, layout)
    if s is None or not s.stages or not s.bias_devices:
        return _result("R7", 0, 0, [])
    core = [i for st in s.stages for i in st.devices if i in g.pl]
    aux = aux_devices(n, s, g)
    if not core or not aux:
        return _result("R7", 0, 0, [])
    lo, hi = min(map(g.channel_x, core)), max(map(g.channel_x, core))
    side = {i: "left" if g.channel_x(i) < lo else "right" if g.channel_x(i) > hi else "inside" for i in aux}
    counts = {k: sum(v == k for v in side.values()) for k in ("left", "right")}
    major = "right" if counts["right"] > counts["left"] else "left"
    passed = sum(v == major for v in side.values())
    bad = [([i], f"{i} (auxiliary) is {'inside the signal path' if v == 'inside' else 'on the ' + v + ' side'}, "
                 f"the others are on the {major}") for i, v in side.items() if v != major]
    return _result("R7", passed, len(aux), bad)


# ----------------------------------------------------------------------------- R9

def important_nodes(n: Netlist, s: Structure) -> set[str]:
    """Internal nodes a textbook names: each node passing a stage's output to the next stage
    (Razavi X, Y in ag-142 and ag-364). Tail nodes are named only sometimes (P in ag-364, not in
    ag-84, ag-142, ag-329), so they are not required."""
    supply, ground = rails(n)
    out = set()
    order = {i: st.order for st in s.stages for i in st.devices}
    for d in n.devices:
        if d.id in order and d.type in CHANNEL:
            for net in (d.pins[p] for p in CHANNEL[d.type] if p in d.pins):
                if any(order.get(o.id) == order[d.id] + 1 and o.type in CONTROL and o.pins.get(CONTROL[o.type]) == net
                       for o in n.devices):
                    out.add(net)
    return {net for net in out if net not in supply | ground and net not in n.ports}


def r9_named_nodes(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Code part of R9: important internal nodes carry a name label (AMSchem "critical-net
    exposure"; Razavi names X, Y, P). Labels instead of long wires is covered by R13."""
    if s is None:
        return _result("R9", 0, 0, [])
    nodes = important_nodes(n, s)
    named = {lb.net for lb in layout.labels} | {p.net for p in layout.ports}
    bad = [([net], f"internal node {net} is not named") for net in sorted(nodes - named)]
    return _result("R9", len(nodes & named), len(nodes), bad)


# ----------------------------------------------------------------------------- R14

# R14's target style per port role. Level 2 overrides it (agents/rubric/l2_rules.py L2_PORT_STYLE:
# clocks filled, the Razavi house style); this one stays the rubric's and Level 1's.
PORT_STYLE = {NetRole.INPUT: PortStyle.OPEN, NetRole.OUTPUT: PortStyle.OPEN,
              NetRole.CLOCK: PortStyle.OPEN, NetRole.BIAS: PortStyle.FILLED}


def port_style_check(n: Netlist, layout: Layout, s: Structure | None,
                     target: dict[NetRole, PortStyle]) -> CheckResult:
    """R14 with a given target style per role; ports without a style or a listed role are not scored."""
    roles = port_roles(n, s)
    passed = items = 0
    bad = []
    for p in layout.ports:
        role = roles.get(p.net)
        if p.style is None or role not in target:
            continue
        want = target[role]
        items += 1
        if p.style is want:
            passed += 1
        else:
            bad.append(([p.net], f"{role.value} port {p.net} drawn as {p.style.value}, expected {want.value}"))
    return _result("R14", passed, items, bad)


def r14_port_styles(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """Signal inputs, outputs and clocks as open circles; bias inputs as filled dots (Razavi)."""
    return port_style_check(n, layout, s, PORT_STYLE)


# ----------------------------------------------------------------------------- R15

def r15_body(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    """MOS bodies drawn by rule B + M1 (SHARED_WORK item 1), the same rule placement and acceptance
    use (structure_lite.body_shown): a body on its default rail (NMOS: ground, PMOS: supply) is not
    drawn when the circuit has exactly one such net; every other body is drawn.
    Changed 2026-12-03 (Codex review, finding 9): the old rule also rewarded drawing rail bodies "for
    contrast" when some body was off the rail (Razavi ag-22); that is no longer the team's rule."""
    g = _Geo(n, layout)
    supply, ground = rails(n)
    passed = items = 0
    bad = []
    for d in n.devices:
        if d.type not in MOS or "B" not in d.pins:
            continue
        p = g.pl.get(d.id)
        if p is None or p.show_body is None:
            continue
        items += 1
        want = body_shown(d, supply, ground)
        if p.show_body == want:
            passed += 1
        else:
            bad.append(([d.id], f"{d.id} body to {d.pins['B']}: "
                                f"{'drawn, but rule B + M1 leaves it out' if p.show_body else 'not drawn, but rule B + M1 needs it'}"))
    return _result("R15", passed, items, bad)


# ----------------------------------------------------------------------------- registry

CHECKS = {
    "R1": r1_supply_top_ground_bottom, "R2": r2_mos_orientation, "R3": r3_signal_flow,
    "R4": r4_symmetry, "R5": r5_stages, "R6": r6_branch_columns, "R7": r7_auxiliary_side,
    "R9": r9_named_nodes, "R11": r11_rows, "R12": r12_wiring,
    "R13": r13_compactness, "R14": r14_port_styles, "R15": r15_body,
}


def load_rubric(path: Path = RUBRIC_FILE) -> list[dict]:
    """rubric.yaml as a list of criteria (small YAML subset: '- key: value' blocks)."""
    items, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)(-\s+)?(\w+):\s*(.*)$", line)
        if not m:
            continue
        if m.group(2):
            cur = {}
            items.append(cur)
        value = m.group(4).strip().strip('"')
        cur[m.group(3)] = float(value) if re.fullmatch(r"[\d.]+", value) else value
    return items


def score_all(n: Netlist, layout: Layout, s: Structure | None = None,
              rubric: list[dict] | None = None,
              checks: dict | None = None) -> tuple[dict[str, CheckResult], float | None]:
    """All implemented checks (CHECKS unless another registry is given: Level 2's,
    agents/rubric/l2_rules.py l2_checks), and their weighted mean over the ones that apply."""
    rubric = rubric or load_rubric()
    weights = {r["id"]: float(r.get("weight", 1.0)) for r in rubric}
    results = {cid: fn(n, layout, s) for cid, fn in (CHECKS if checks is None else checks).items()}
    applied = [(weights.get(cid, 1.0), r.score) for cid, r in results.items() if r.score is not None]
    total = sum(w * v for w, v in applied) / sum(w for w, _ in applied) if applied else None
    return results, total
