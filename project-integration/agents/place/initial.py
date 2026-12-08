"""
Initial placement, proposal stage 3: netlist + structure -> layout by fixed rules, no search. It is
where the L1 agent starts, and the baseline B1. Stage 3 is Qian's in the proposal; Alessio writes it
on Qian's behalf (decided 2026-12-01). The agents only read the Layout.

    from agents.rubric.structure_lite import analyze
    layout = place(netlist, analyze(netlist))

Two steps, after AMSchem's split of a drawing plan from its geometry (AMScheme.pdf, Sec. III-A):
    plan(netlist, structure) -> Plan      what goes where, with no coordinates: columns left to
                                          right, rows, which way each gate points, which switches
                                          lie flat, which pins get a port
    ground(netlist, plan)    -> Layout    the plan on the grid: symbols, rails, ports
A symmetric block is planned as a whole, one half and then its mirror image (ports included), not
pair by pair. The plan is also what an agent can later propose instead of the code.

Rules (textbook conventions):
  rows      a device's row counts the devices between its upper terminal (NMOS drain, PMOS source,
            NPN collector, PNP emitter; for a two-terminal part the pin nearer the supply) and the
            supply, along current paths (capacitors carry no current). A two-terminal part on a rail
            has that end toward it (the ground end down), also in a circuit with no supply. A device
            that ends on ground goes to the bottom row, below the parts it hangs from; parts with no
            path to the supply count up from ground. So PMOS loads sit above the NMOS they feed, a
            tail source below its pair, and current sources on one bias line share the bottom row
            (R2, R11).
  columns   left to right: bias devices, then stage 1, 2, ... (R5, R7). A matched-pair group is one
            half and its mirror image about one axis, with its tails on the axis (SYM, R4); the two
            cross-coupled pairs of a latch share one block, a tail above and a tail below. In the
            half, each device hangs under a device that feeds it (R6), preferring one whose gate is
            not driven from a port; the column leading to the axis (the input pair's) goes next to
            it and columns of devices biased from a port go outermost, so their gates reach their
            ports with nothing in between (Razavi, fig. ag-88).
  gates     outward for a differential pair and for a pair biased from a port; inward when the pair
            drives its own gates (a mirror, a cross-coupled pair) or shares an internal bias line.
  switches  a clocked MOS between two signal nets (structure_lite.switches) lies flat in the signal
            path, its gate toward its clock (Razavi, figs. ag-386 to ag-394), unless it is stacked on
            another transistor's channel (a latch stack, a Gilbert-cell quad: upright).
            - a group of only switches and passives is one signal path, input on the left: a column
              of switches, the parts hanging from their output nodes, the next switches, ...;
              switches sharing a net are stacked with gates alternately up and down (a transmission
              gate, a passive mixer's quad), independent paths two rows apart;
            - in a larger circuit a switch takes the outermost column of its block (or of its group)
              with its free end outward, gate up, its channel at the height of the pins it feeds.
  symbols   transistors upright (R2); MOS body drawn only when not on its rail (R15); two-terminal
            parts vertical, the pin nearer the supply on top.
  rails     a supply rail above the top row and a ground rail below the bottom row, one per net (R1).
  ports     3 units outward from the pin they serve: inputs, bias and clocks at a gate (base),
            outputs at a drain or other pin; single-ended inputs and bias on the left, outputs on
            the right, a differential pair's two ports each on its own side; open circles for
            signals, filled dots for bias (R14).
            - a bias or clock line feeding both halves of a mirrored block gets a port on each side
              and one at each axis device, as Razavi draws V_b1 three times (fig. ag-88), instead of
              one wire across the middle;
            - each lying switch gets its clock port above (below) its gate; two stacked switches
              whose gates face each other on one clock share a port beside them;
            - a signal on a lying switch's channel gets its port on that line, beyond its last pin.
Nothing is labelled and nothing is routed here: the router draws every wire. Crossings, wires
through symbols and names in the way are left for the L1 agent (agents/l1/).
"""
from __future__ import annotations

from contextlib import contextmanager

from collections import deque
from dataclasses import dataclass, field

from agents.ir import (PIN_NAMES, SYMBOLS, DeviceType, Layout, Mirror, NetRole, Netlist, Placement,
                       PortPlacement, PortStyle, Rail, Side, Structure, bbox, pin_position)
from agents.rubric.checks import HIGH_END, LOW_END, differential_port_pairs, port_roles
from agents.rubric.structure_lite import CHANNEL, CONTROL, MOS, body_shown, channel_nets, rails, switches

PITCH_Y = 6          # row spacing: a MOS is 4 tall, so 2 units of wire between stacked devices
COLUMN_GAP = 4       # between the symbols of neighbouring columns (room for a gate lead and a name)
GROUP_GAP = 4        # extra space between groups (bias, stage 1, stage 2, ...)
ROW_AWARE = False    # columns need the gap only where their parts share a row (_column_xs)
COMPACT = dict(COLUMN_GAP=2, GROUP_GAP=2, ROW_AWARE=True)   # tried first by delivery (deliver_schematic --compact)


@contextmanager
def spacing(**values):
    """Place with other gaps for a while (names as the module constants above), e.g.
    `with spacing(**COMPACT): place(n, s)`. Delivery tries COMPACT first and keeps it when the
    drawing passes ordinary delivery (2026-12-07: proto20 median area -14% where it does)."""
    g = globals()
    old = {k: g[k] for k in values}
    g.update(values)
    try:
        yield
    finally:
        g.update(old)
PORT_OUT = 3         # a port sits this far outward from its pin
GATE_PORT_OUT = 1    # ... from an upright transistor's gate (base): its symbol already draws ~2.3 units
                     # of lead, so the lead looks as long as another port's (2026-12-07; was PORT_OUT)
PORT_ROOM = 2        # extra space where a port sits between two columns (the port and its name)
PORT_ROLES = (NetRole.INPUT, NetRole.OUTPUT, NetRole.BIAS, NetRole.CLOCK)
FROM_PORT = (NetRole.INPUT, NetRole.BIAS, NetRole.CLOCK)     # gate lines that come from a port
OTHER_END = {"D": "S", "S": "D"}
FAR = 10 ** 6


@dataclass
class Port:
    """One port symbol of `net`, `out` units from `device`'s `pin`, toward `side`."""
    net: str
    device: str
    pin: str
    side: Side
    out: int = PORT_OUT
    style: PortStyle = PortStyle.OPEN


@dataclass
class Plan:
    """A drawing plan without coordinates (AMSchem's DrawingIntent, decided by code)."""
    columns: list[list[str]] = field(default_factory=list)       # left to right, each top to bottom
    gap_before: list[bool] = field(default_factory=list)         # extra space before column k (a new group)
    row: dict[str, float] = field(default_factory=dict)          # device -> row, 0 = top
    upper: dict[str, str] = field(default_factory=dict)          # two-terminal part -> the net drawn on top
    group: dict[str, str | None] = field(default_factory=dict)   # device -> stage id (None: bias, ungrouped)
    gate_right: set[str] = field(default_factory=set)            # upright transistors whose gate points right
    flat: dict[str, tuple[str, bool]] = field(default_factory=dict)  # lying switch -> (pin on the left, gate up)
    align: dict[str, str] = field(default_factory=dict)          # lying switch -> net whose pins set its height
    half: dict[str, int] = field(default_factory=dict)           # mirrored blocks: -1 left, 0 axis, +1 right
    room: dict[int, int] = field(default_factory=dict)           # extra space before column k (a port in the gap)
    one_port: dict[str, tuple[str, str]] = field(default_factory=dict)  # bias line -> pair drawn with one port
    ports: list[Port] = field(default_factory=list)


# ----------------------------------------------------------------------------- rows

def _dc_graph(n: Netlist) -> dict[str, set[str]]:
    """net -> nets one current-carrying device away (transistor channels, resistors, sources...)."""
    adj: dict[str, set[str]] = {}
    for d in n.devices:
        if d.type is DeviceType.CAPACITOR:
            continue
        pins = CHANNEL.get(d.type, tuple(d.pins))
        nets = [d.pins[p] for p in pins if p in d.pins]
        for a in nets:
            for b in nets:
                if a != b:
                    adj.setdefault(a, set()).add(b)
    return adj


def _bfs(adj: dict[str, set[str]], sources: set[str], stop: set[str]) -> dict[str, int]:
    """Device count from the source nets, never passing through `stop` nets (the other rails)."""
    dist = {s: 0 for s in sources}
    todo = deque(sources)
    while todo:
        a = todo.popleft()
        if a in stop and a not in sources:
            continue
        for b in adj.get(a, ()):
            if b not in dist:
                dist[b] = dist[a] + 1
                todo.append(b)
    return dist


def _ends(d, top: dict[str, int], bot: dict[str, int], supply: set[str], ground: set[str]) -> tuple[str, str]:
    """(upper net, lower net) of a device. A two-terminal part: a supply end up, a ground end down,
    otherwise the end nearer the supply, then the one farther from ground, up."""
    if d.type in HIGH_END:
        return d.pins[HIGH_END[d.type]], d.pins[LOW_END[d.type]]
    a, b = (d.pins[p] for p in PIN_NAMES[d.type])

    def key(net):                                       # smaller = drawn higher
        if net in supply:
            return (0, 0, 0)
        if net in ground:
            return (2, 0, 0)
        return (1, top.get(net, FAR), -bot.get(net, FAR))
    return (a, b) if key(a) <= key(b) else (b, a)


def levels(n: Netlist) -> tuple[dict[str, int], dict[str, tuple[str, str]]]:
    """Row of every device (0 = top) and its (upper net, lower net)."""
    supply, ground = rails(n)
    adj = _dc_graph(n)
    top = _bfs(adj, set(supply), ground)
    bot = _bfs(adj, set(ground), supply)
    ends = {d.id: _ends(d, top, bot, supply, ground) for d in n.devices}
    lvl: dict[str, int] = {}
    for d in n.devices:
        up, _ = ends[d.id]
        if up in top and up not in ground:
            lvl[d.id] = top[up]
    bottom = max(lvl.values(), default=0)
    rest = {d.id: bot[ends[d.id][1]] for d in n.devices if d.id not in lvl and ends[d.id][1] in bot}
    bottom = max([bottom, *rest.values()])
    for i, b in rest.items():
        lvl[i] = bottom - b
    for d in n.devices:
        if d.id not in lvl:
            lvl[d.id] = 0                                  # no path to either rail
    to_ground = [d.id for d in n.devices if ends[d.id][1] in ground and ends[d.id][0] not in supply]
    # ... below the parts it hangs from where the supply does not reach its node (with no supply, a
    # sampling switch and its hold capacitor would otherwise share row 0); capacitors carry no current
    dev = {d.id: d for d in n.devices}
    for i in to_ground:
        up = ends[i][0]
        if up in top:
            continue
        above = [lvl[o] for o in dev if o not in to_ground and dev[o].type is not DeviceType.CAPACITOR
                 and up in channel_nets(n, dev[o])]
        bottom = max([bottom, *(a + 1 for a in above)])
    for i in to_ground:
        lvl[i] = bottom                                    # ends on ground: bottom row
    return lvl, ends


# ----------------------------------------------------------------------------- switches

def flat_switches(n: Netlist, s: Structure | None = None) -> set[str]:
    """Clocked switches drawn lying down: structure_lite.switches(), the same set the rubric leaves
    out of its upright-MOS and branch-column rules (a clocked device stacked on another transistor's
    channel is not one: it stays upright)."""
    return switches(n, s.net_roles if s else None)


def _chain(n: Netlist, p: Plan, ids: list[str], lying: set[str], dev: dict,
           roles: dict) -> tuple[list[list[str]], list[str]]:
    """A group of lying switches and passives as one signal path: (columns, parts left over)."""
    sws = [i for i in ids if i in lying]
    graph: dict[str, set[str]] = {}
    for i in sws:
        a, b = dev[i].pins["D"], dev[i].pins["S"]
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    starts = [m for m in graph if roles.get(m) is NetRole.INPUT] or \
             [m for m in graph if m in n.ports and roles.get(m) is not NetRole.OUTPUT] or [dev[sws[0]].pins["D"]]
    dist = _bfs(graph, set(starts), set())

    def left_pin(i):
        d = dev[i]
        return min(("D", "S"), key=lambda pin: (dist.get(d.pins[pin], FAR), roles.get(d.pins[pin]) is not NetRole.INPUT, pin))
    left = {i: left_pin(i) for i in sws}
    depth = {i: dist.get(dev[i].pins[left[i]], FAR) for i in sws}
    parts = [i for i in ids if i not in sws]
    done: set[str] = set()
    cols: list[list[str]] = []
    for dep in sorted(set(depth.values())):
        col = sorted((i for i in sws if depth[i] == dep),
                     key=lambda i: (dev[i].pins[left[i]], dev[i].pins[OTHER_END[left[i]]], i))
        r = k = None
        cluster: set[str] = set()
        for i in col:
            nets = {dev[i].pins["D"], dev[i].pins["S"]}
            if r is None:
                r, k = 0, 0
            elif nets & cluster:                           # shares a net: stacked, gate the other way
                r, k = r + 1, k + 1
            else:                                          # an independent path: two rows lower
                r, k, cluster = r + 2, 0, set()
            cluster |= nets
            p.row[i] = r
            p.flat[i] = (left[i], k % 2 == 0)
        cols.append(col)
        for i in col:                                      # the parts on each output node, one row below
            node = dev[i].pins[OTHER_END[left[i]]]
            for q in parts:
                if q not in done and node in dev[q].pins.values():
                    p.row[q] = p.row[i] + 1
                    cols.append([q])
                    done.add(q)
    return cols, [q for q in parts if q not in done]


def _free_end(d, inner: set[str]) -> str:
    """The channel pin of a lying switch that faces outward: the end not on the channel nets of the
    block or group around it (an input or a reference), else the drain."""
    return min(("D", "S"), key=lambda pin: (d.pins[pin] in inner, pin))


# ----------------------------------------------------------------------------- columns

def _columns(ids: list[str], lvl: dict, ends: dict, rail_nets: set[str], from_port=frozenset(),
             caps=frozenset()) -> list[list[str]]:
    """Greedy chains: each device hangs under a column whose lowest device feeds it, preferring a
    feeder that carries current (not a capacitor), then, in a mirrored block, one whose gate is not
    driven from a port (that one goes outermost, toward its port: Razavi, fig. ag-88). A capacitor
    carries no branch current: on its row it comes after the parts that do, so it never takes the
    place of a transistor in its branch (Razavi, fig. ag-177; R6 leaves capacitors out)."""
    cols: list[list[str]] = []
    for i in sorted(ids, key=lambda i: (lvl[i], i in caps)):
        up = ends[i][0]
        cands = [c for c in cols if up not in rail_nets and ends[c[-1]][1] == up and lvl[c[-1]] < lvl[i]]
        if cands:
            min(cands, key=lambda c: (c[-1] in caps, c[-1] in from_port)).append(i)
        else:
            cols.append([i])
    return cols


def _axis_columns(ids: list[str], lvl: dict, ends: dict, rail_nets: set[str]) -> list[list[str]]:
    """On-axis devices share one column, top to bottom, when their rows differ (the two tails of a
    latch, above and below); otherwise greedy chains."""
    if not ids:
        return []
    if len({lvl[i] for i in ids}) == len(ids):
        return [sorted(ids, key=lambda i: lvl[i])]
    return _columns(ids, lvl, ends, rail_nets)


def _one_port_gate(n: Netlist, a, b, roles: dict) -> str | None:
    """The bias line of a mirrored pair drawn as in the textbook: one port at the left gate and a line
    across to the right gate, which faces the same way (Razavi's V_b1 of ag-92's cascodes), instead of
    a port at each outward gate. Only a bias (not input, not clock) line from a port that reaches
    these two gates and nothing else (2026-12-07)."""
    if a.type not in CONTROL or b.type not in CONTROL:
        return None
    g = a.pins.get(CONTROL[a.type])
    if g != b.pins.get(CONTROL[b.type]) or roles.get(g) is not NetRole.BIAS:
        return None
    if any(m == g for d in n.devices for pin, m in d.pins.items() if d.id not in (a.id, b.id)):
        return None
    return g


def _faces_inward(a, b, roles: dict, internal: set | None = None) -> bool:
    """Gates face each other when the pair drives its own gates: a cross-coupled pair, or a shared
    gate line that does not come from a port (a mirror, an internal bias line), or two gates on nodes
    of the block itself (a later stage driven by the pair's drains: Razavi's ag-364 M9/M10). A
    differential pair and a pair biased from a port face outward, toward their ports."""
    if a.type not in CONTROL:
        return False
    ga, gb = a.pins.get(CONTROL[a.type]), b.pins.get(CONTROL[b.type])
    da, db = a.pins.get(CHANNEL[a.type][0]), b.pins.get(CHANNEL[b.type][0])
    if ga == db and gb == da:
        return True
    if ga == gb:
        return roles.get(ga) not in FROM_PORT
    return internal is not None and ga in internal and gb in internal    # driven from inside the block


# ----------------------------------------------------------------------------- plan

def plan(n: Netlist, s: Structure | None = None) -> Plan:
    supply, ground = rails(n)
    rail_nets = supply | ground
    roles = port_roles(n, s)
    dev = {d.id: d for d in n.devices if d.type in SYMBOLS}
    order = {d.id: k for k, d in enumerate(n.devices)}
    lvl, ends = levels(n)
    lying = flat_switches(n, s) & set(dev)
    caps = {i for i, d in dev.items() if d.type is DeviceType.CAPACITOR}
    from_port = {i for i, d in dev.items() if d.type in CONTROL and i not in lying
                 and roles.get(d.pins.get(CONTROL[d.type])) in FROM_PORT}
    p = Plan(row={i: float(lvl[i]) for i in dev},
             upper={i: ends[i][0] for i in dev if dev[i].type not in HIGH_END})

    # ---- groups, left to right: bias devices, then the stages in signal order
    groups: list[tuple[str | None, list[str]]] = []
    assigned: set[str] = set()
    if s is not None:
        bias = [i for i in s.bias_devices if i in dev]
        if bias:
            groups.append((None, bias))
        for st in sorted(s.stages, key=lambda st: st.order):
            groups.append((st.id, [i for i in st.devices if i in dev]))
    for _, ids in groups:
        assigned |= set(ids)
    if rest := [i for i in dev if i not in assigned]:
        groups.append((None, rest))
    # a fully differential circuit is one mirror image: the stages a symmetry group spans are planned
    # as one group, later stages outward from the axis (Razavi's ag-364; R5 and GRP allow it)
    stage_order = {i: st.order for st in (s.stages if s else []) for i in st.devices}
    stage_id = {i: st.id for st in (s.stages if s else []) for i in st.devices}
    if s is not None and s.differential:
        for g in s.symmetry:
            ids = {i for pr in g.pairs for i in pr} | set(g.on_axis)
            spans = [k for k, (gid, members) in enumerate(groups) if gid is not None and set(members) & ids]
            if len(spans) > 1:
                merged = [i for k in spans for i in groups[k][1]]
                groups = [grp for k, grp in enumerate(groups) if k not in spans[1:]]
                groups[spans[0]] = (groups[spans[0]][0], merged)

    used: set[str] = set()
    for gid, ids in groups:
        ids = sorted((i for i in ids if i not in used), key=order.get)
        if not ids:
            continue
        cols: list[list[str]] = []
        # a group of lying switches and passives only: one signal path
        if any(i in lying for i in ids) and all(i in lying or dev[i].type not in CONTROL for i in ids):
            chain, left_over = _chain(n, p, ids, lying, dev, roles)
            cols += chain
            used |= set(ids) - set(left_over)
            ids = left_over
        # matched-pair groups: one half, then its mirror image
        blocks: list[dict] = []
        for g in (s.symmetry if s else []):
            pairs = [(a, b) for a, b in g.pairs if a in ids and a not in used and b in dev and b not in used]
            paired = {x for pr in pairs for x in pr}
            axis = [t for t in g.on_axis if t in ids and t not in used and t not in paired]
            if not pairs:
                # its pairs are in a block already (each cross-coupled pair of a latch has its own
                # tail): its tail joins that block's axis
                host = next((b for b in blocks for a, c in g.pairs[:1] if a in b["side"] or c in b["side"]), None)
                if host is not None and axis:
                    host["axis"] += axis
                    used |= set(axis)
                continue
            nodes = {m for x in paired | set(axis) for m in channel_nets(n, dev[x])} - rail_nets - set(n.ports)
            for a, b in pairs:
                if a in lying:
                    continue
                g = _one_port_gate(n, dev[a], dev[b], roles)
                if g is not None:          # both gates left: one port at a, a line across to b
                    p.one_port[g] = (a, b)
                    continue
                p.gate_right.add(a if _faces_inward(dev[a], dev[b], roles, nodes) else b)
            blocks.append({"left": [a for a, _ in pairs], "partner": dict(pairs), "axis": axis,
                           "first": pairs[0][0], "side": paired})
            used |= paired | set(axis)
        for b in blocks:
            partner = b["partner"]
            lcols = _columns([a for a in b["left"] if a not in lying], lvl, ends, rail_nets, from_port, caps)
            axis_nets = {m for t in b["axis"] for m in channel_nets(n, dev[t])} - rail_nets

            def key(c, b=b, axis_nets=axis_nets):
                later = -max(stage_order.get(i, 0) for i in c)   # later stages outward (one block, several stages)
                if b["first"] in c or any(set(channel_nets(n, dev[i])) & axis_nets for i in c):
                    return later, 2                        # leads to the axis: next to it
                if any(i in from_port and i not in p.gate_right for i in c):
                    return later, 0                        # biased from a port: outermost
                return later, 1
            lcols.sort(key=key)
            for a in [a for a in b["left"] if a in lying]:   # a lying switch pair: outermost, free ends out
                c = partner[a]
                inner = {m for i in b["side"] | set(b["axis"]) if i not in (a, c) for m in channel_nets(n, dev[i])}
                fa, fc = _free_end(dev[a], inner), _free_end(dev[c], inner)
                p.flat[a], p.flat[c] = (fa, True), (OTHER_END[fc], True)      # mirror images, gates up
                p.align[a], p.align[c] = dev[a].pins[OTHER_END[fa]], dev[c].pins[OTHER_END[fc]]
                lcols.insert(0, [a])
            # tails on one row (two pairs' tails that are a pair themselves, ag-573): mirrored beside
            # the axis instead of side by side on it
            axis, by_row = [], {}
            for t in sorted(b["axis"], key=order.get):
                twin = by_row.pop(lvl[t], None)
                if twin is None:
                    by_row[lvl[t]] = t
                    axis.append(t)
                else:
                    axis.remove(twin)
                    partner[twin] = t
                    b["left"].append(twin)
                    p.gate_right.add(twin if _faces_inward(dev[twin], dev[t], roles) else t)
                    lcols.append([twin])
            b["axis"] = axis
            cols += lcols + _axis_columns(axis, lvl, ends, rail_nets) + \
                [[partner[a] for a in c] for c in reversed(lcols)]
            for a in b["left"]:
                p.half[a], p.half[partner[a]] = -1, 1
            for t in b["axis"]:
                p.half[t] = 0
        # lying switches left in a larger group: one column at its left, free ends out
        loose = [i for i in ids if i in lying and i not in used]
        if loose:
            inner = {m for i in ids if i not in loose for m in channel_nets(n, dev[i])}
            for i in loose:
                out = _free_end(dev[i], inner)
                p.flat[i] = (out, True)
                p.align[i] = dev[i].pins[OTHER_END[out]]
            cols.insert(0, loose)
            used |= set(loose)
        others = [i for i in ids if i not in used]
        cols += _columns(others, lvl, ends, rail_nets, caps=caps)
        used |= set(others)
        for k, c in enumerate(cols):
            p.columns.append(c)
            p.gap_before.append(k == 0 and len(p.columns) > 1)
            for i in c:
                p.group[i] = stage_id.get(i, gid)
    _bridge_columns(p, dev, rail_nets)
    # one port only when nothing stands between the pair on its row (else the line would run across
    # the drawing: ag-926); otherwise both gates face out to a port each, as before
    col_of = {i: k for k, c in enumerate(p.columns) for i in c}
    for g, (a, b) in list(p.one_port.items()):
        lo, hi = sorted((col_of[a], col_of[b]))
        if any(abs(p.row[i] - p.row[a]) < 1 for c in p.columns[lo + 1:hi] for i in c):
            del p.one_port[g]
            p.gate_right.add(b if col_of[b] > col_of[a] else a)
    p.ports = _plan_ports(n, s, p, dev, rail_nets, roles)
    # a port at a gate that faces a neighbouring column needs room in that gap (Razavi's ag-364 V_b3)
    # (in a mirrored block the gap is widened on both sides, so the block stays symmetric; never at the axis)
    col_of = {i: k for k, c in enumerate(p.columns) for i in c}
    partner = {x: y for g in (s.symmetry if s else []) for a, b in g.pairs for x, y in ((a, b), (b, a))}
    for spec in p.ports:
        k = col_of.get(spec.device)
        if k is None or spec.pin != CONTROL.get(dev[spec.device].type) or spec.device in p.flat \
                or p.half.get(spec.device) == 0:
            continue
        gap = k if spec.side is Side.LEFT else k + 1 if spec.side is Side.RIGHT else None
        if gap is None or not 0 < gap < len(p.columns):
            continue
        p.room[gap] = PORT_ROOM
        mate = col_of.get(partner.get(spec.device)) if spec.device in p.half else None
        if mate is not None:                     # the mirror image of that gap
            mirror = mate + 1 if spec.side is Side.LEFT else mate
            if 0 < mirror < len(p.columns):
                p.room[mirror] = PORT_ROOM
    if p.room:
        p.ports = _plan_ports(n, s, p, dev, rail_nets, roles)
    return p


def _bridge_columns(p: Plan, dev: dict, rail_nets: set) -> None:
    """A column holding only a two-terminal part between two signal nets (a coupling capacitor, a
    series resistor) goes between the columns of the parts it joins, in its group, instead of at
    the end (Razavi's C_C between Q9 and the output node, fig. ag-707)."""
    for k0 in range(len(p.columns)):
        col = p.columns[k0]
        if len(col) != 1 or col[0] in p.flat:
            continue
        i = col[0]
        d = dev[i]
        pins = [pn for pn in SYMBOLS[d.type].pins]
        if d.type in MOS or len(pins) != 2:
            continue
        nets = {d.pins.get(pn) for pn in pins}
        if len(nets) != 2 or nets & rail_nets:
            continue
        where = {m: {k for k, c in enumerate(p.columns) for j in c if j != i and p.group.get(j) == p.group.get(i)
                     and m in dev[j].pins.values()} for m in nets}
        a, b = where.values()
        if not a or not b:
            continue
        pairs = [(min(x, y), max(x, y)) for x in a for y in b if x != y]
        if not pairs:
            continue
        lo, hi = min(pairs, key=lambda xy: (xy[1] - xy[0], xy))
        if lo < k0 < hi:
            continue                                     # already between them
        gap = p.gap_before.pop(k0)
        p.columns.pop(k0)
        hi -= k0 < hi
        p.columns.insert(hi, [i])
        p.gap_before.insert(hi, False)
        if gap and k0 < len(p.gap_before):
            p.gap_before[k0] = True                      # the group's first column keeps its gap


# ----------------------------------------------------------------------------- ground

def ground(n: Netlist, p: Plan) -> Layout:
    """The plan on the grid."""
    supply, ground_nets = rails(n)
    dev = {d.id: d for d in n.devices if d.type in SYMBOLS}
    placements = _placements(n, p, dev)
    out = Layout(n.name, placements, produced_by="baseline_placement")
    pl = {q.device: q for q in placements}
    taken: set[tuple[int, int]] = set()
    for spec in p.ports:
        px, py = pin_position(pl[spec.device], dev[spec.device].type, spec.pin)
        dx, dy = {Side.LEFT: (-1, 0), Side.RIGHT: (1, 0), Side.TOP: (0, -1), Side.BOTTOM: (0, 1)}[spec.side]
        x, y = px + dx * spec.out, py + dy * spec.out
        while (x, y) in taken:
            if dx:
                y -= 2
            else:
                x += 2
        taken.add((x, y))
        out.ports.append(PortPlacement(spec.net, x, y, spec.side, spec.style))
    # rails: beyond the parts and beyond a clock port above (below) a lying switch, one per net
    # that has a visible pin (a supply reached only by hidden bodies gets none: Razavi, fig. ag-386)
    boxes = [bbox(q, dev[q.device].type) for q in placements]
    if boxes:
        x0, x1 = min(b[0] for b in boxes) - 1, max(b[2] for b in boxes) + 1
        y0 = min([b[1] for b in boxes] + [q.y - 1 for q in out.ports if q.side is Side.TOP])
        y1 = max([b[3] for b in boxes] + [q.y + 1 for q in out.ports if q.side is Side.BOTTOM])
        seen = {m for d in dev.values() for pin, m in d.pins.items() if pin in SYMBOLS[d.type].pins
                and not (d.type in MOS and pin == "B" and not pl[d.id].show_body)}
        for k, net in enumerate(sorted(supply & seen)):
            out.rails.append(Rail(net, y0 - 2 - 2 * k, x0, x1))
        for k, net in enumerate(sorted(ground_nets & seen)):
            out.rails.append(Rail(net, y1 + 2 + 2 * k, x0, x1))
    return out


def place(n: Netlist, s: Structure | None = None) -> Layout:
    return ground(n, plan(n, s))


def _width(t: DeviceType) -> int:
    spec = SYMBOLS[t]
    return spec.height if t is DeviceType.DIODE else spec.width      # a diode is turned upright


def _column_xs(p: Plan, dev: dict) -> list[int]:
    """x of each column. Neighbouring columns keep COLUMN_GAP between their symbols (plus group gap
    and port room). With ROW_AWARE (the compact try), that holds between the real boxes of parts
    that share a row, in any two columns; columns sharing no row just keep their order, and a
    column sharing no row with any other (a tail source under a pair, ag-120) is centred between
    its neighbours (2026-12-07)."""
    halves = [max(_width(dev[i].type) for i in c) / 2 for c in p.columns]
    extra = [(GROUP_GAP if p.gap_before[k] else 0) + p.room.get(k, 0) for k in range(len(p.columns))]

    def need(j, k):
        return round(halves[j] + COLUMN_GAP + halves[k]) + sum(extra[j + 1:k + 1])

    xs: list[int] = []
    if not ROW_AWARE:
        for k in range(len(p.columns)):
            xs.append(xs[-1] + need(k - 1, k) if k else 0)
        return xs
    boxes = []                                          # each part's box, column at x = 0
    for c in p.columns:
        col = []
        for i in c:
            q = _symbol(dev[i], 0, round(p.row[i] * PITCH_Y), p, (set(), set()))
            x0, y0, x1, y1 = bbox(q, dev[i].type)
            if i in p.flat or i in p.align:             # moved later: shares every row
                y0, y1 = -FAR, FAR
            col.append((x0, y0 - 1, x1, y1 + 1))
        boxes.append(col)

    def share(j, k):
        return any(a[1] < b[3] and b[1] < a[3] for a in boxes[j] for b in boxes[k])

    def need_boxes(j, k):                               # real boxes: a MOS sits 1 off its column
        return max(a[2] - b[0] for a in boxes[j] for b in boxes[k] if a[1] < b[3] and b[1] < a[3]) \
            + COLUMN_GAP + sum(extra[j + 1:k + 1])

    for k in range(len(p.columns)):
        if not k:
            xs.append(0)
            continue
        x = xs[-1] + 2
        for j in range(k):
            if share(j, k):
                x = max(x, xs[j] + need_boxes(j, k))
        xs.append(x)
    for k in range(1, len(p.columns) - 1):
        if not any(share(j, k) for j in range(len(p.columns)) if j != k):
            mid = round((xs[k - 1] + xs[k + 1]) / 2)
            if xs[k - 1] < mid < xs[k + 1]:
                xs[k] = mid
    return xs


def _placements(n: Netlist, p: Plan, dev: dict) -> list[Placement]:
    supply, ground = rails(n)
    xs: dict[str, int] = {}
    for c, x in zip(p.columns, _column_xs(p, dev)):
        for i in c:
            xs[i] = x
    out: dict[str, Placement] = {}
    for c in p.columns:
        for i in c:
            q = _symbol(dev[i], xs[i], round(p.row[i] * PITCH_Y), p, (supply, ground))
            q.group = p.group.get(i)
            out[i] = q
    # lying switches inside a larger circuit: the channel at the height of the pins they feed,
    # one row apart at least within a column
    for c in p.columns:
        prev = None
        for i in sorted((i for i in c if i in p.align), key=lambda i: _target(n, p, i, dev, out)):
            y = _target(n, p, i, dev, out)
            if prev is not None:
                y = max(y, prev + PITCH_Y)
            out[i].y = y
            prev = y
    _shunts_on_line(n, p, dev, out, supply, ground)
    _parallel_ends(dev, out, supply, ground)
    _bridges(dev, out, supply, ground, p)
    _lying_bridges(dev, out, supply, ground, p)
    _centre_on_bars(dev, out, supply, ground, p)
    return [out[i] for c in p.columns for i in c]


def _two_terminal(d) -> list[str] | None:
    pins = list(SYMBOLS[d.type].pins)
    return pins if d.type not in MOS and len(pins) == 2 else None


def _free(box, out: dict, dev: dict, skip: str, margin: int = 0) -> bool:
    return not any(box[0] - margin < b[2] and b[0] < box[2] + margin and box[1] - margin < b[3] and b[1] < box[3] + margin
                   for j, o in out.items() if j != skip for b in [bbox(o, dev[j].type)])


def _parallel_ends(dev: dict, out: dict[str, Placement], supply: set, ground: set) -> None:
    """Two-terminal parts in parallel (the same two nets) side by side on one row: their ends line
    up, so each node is one straight bar (Razavi's LC tanks, fig. ag-413). The end away from the
    rail moves to the one farthest from the rail (the longest part sets it); with no rail, the
    lower ends line up."""
    groups: dict[tuple, list[str]] = {}
    for i, q in out.items():
        pins = _two_terminal(dev[i])
        if pins and q.rotation % 180 == 0:
            groups.setdefault((frozenset(dev[i].pins.get(pn) for pn in pins), q.y), []).append(i)
    for (nets, _), ids in groups.items():
        if len(ids) < 2 or len(nets) != 2:
            continue
        free_net = next((m for m in nets if m not in supply | ground), None)
        if free_net is None:
            continue
        up = any(m in supply for m in nets)                 # the rail above: line up the lower ends
        if not any(m in supply | ground for m in nets):
            up = True
        end = {}
        for i in ids:
            pins = _two_terminal(dev[i])
            end[i] = pin_position(out[i], dev[i].type, next(pn for pn in pins if dev[i].pins.get(pn) == free_net))[1]
        target = max(end.values()) if up else min(end.values())
        for i in ids:
            dy = target - end[i]
            if dy and _free(bbox(Placement(i, out[i].x, out[i].y + dy, out[i].rotation, out[i].mirror), dev[i].type),
                            out, dev, i):
                out[i].y += dy


def _bridges(dev: dict, out: dict[str, Placement], supply: set, ground: set, p: Plan) -> None:
    """A two-terminal part between two signal nets (a coupling or feedback capacitor, a series
    resistor) that sits outside the span of the parts it joins moves into the gap between them,
    upright, spanning the two pins' heights (Razavi's C_C between Q9 and the output, fig. ag-707).
    Only into free space, never next to a pin of another net, and only when it gets closer."""
    pins_of: dict[str, list[tuple[str, tuple[int, int]]]] = {}
    for j, o in out.items():
        for pn, m in dev[j].pins.items():
            if pn in SYMBOLS[dev[j].type].pins and not (dev[j].type in MOS and pn == "B"):
                pins_of.setdefault(m, []).append((j, pin_position(o, dev[j].type, pn)))
    step = {Side.LEFT: (-1, 0), Side.RIGHT: (1, 0), Side.TOP: (0, -1), Side.BOTTOM: (0, 1)}
    ports = []                                          # where ground() will put the ports (and their wire in)
    for spec in p.ports:
        if spec.device in out:
            (px, py), (dx, dy) = pin_position(out[spec.device], dev[spec.device].type, spec.pin), step[spec.side]
            ports.append((spec.device, [(px + dx * k, py + dy * k) for k in range(spec.out + 1)]))
    for i, q in out.items():
        pins = _two_terminal(dev[i])
        if not pins or q.rotation % 180 or i in p.flat:
            continue
        nets = [dev[i].pins.get(pn) for pn in pins]
        if len(set(nets)) != 2 or any(m in supply | ground for m in nets):
            continue
        others = [[pos for j, pos in pins_of.get(m, []) if j != i] for m in nets]
        if not all(others):
            continue
        here = [pin_position(q, dev[i].type, pn) for pn in pins]
        cost = lambda ends: sum(min(abs(a[0] - b[0]) + abs(a[1] - b[1]) for b in o) for a, o in zip(ends, others))  # noqa: E731
        best, best_cost = None, cost(here)
        xs_a, xs_b = sorted({x for x, _ in others[0]}), sorted({x for x, _ in others[1]})
        lo, hi = min(xs_a + xs_b), max(xs_a + xs_b)
        for x in range(lo + 2, hi - 1, 2):
            for top in sorted({y for _, y in others[0] + others[1]}):
                for flip in (False, True):
                    cand = Placement(i, x, 0, 180 if flip else 0, q.mirror)
                    off = pin_position(cand, dev[i].type, pins[0])[1] - cand.y
                    cand.y = top - min(off, pin_position(cand, dev[i].type, pins[1])[1] - cand.y)
                    ends = [pin_position(cand, dev[i].type, pn) for pn in pins]
                    c = cost(ends)
                    if c >= best_cost - 4:
                        continue
                    box = bbox(cand, dev[i].type)
                    if not _free(box, out, dev, i, margin=1):
                        continue
                    if any(box[0] - 2 <= x <= box[2] + 2 and box[1] - 2 <= y <= box[3] + 2
                           for j, pts in ports if j != i for x, y in pts):
                        continue
                    if any(abs(px - ex) + abs(py - ey) <= 1 for m, ps in pins_of.items() if m not in nets
                           for _, (px, py) in ps for ex, ey in ends):
                        continue
                    best, best_cost = cand, c
        if best is not None:
            q.x, q.y, q.rotation = best.x, best.y, best.rotation


def _centre_on_bars(dev: dict, out: dict[str, Placement], supply: set, ground: set, p: Plan) -> None:
    """A transistor alone in its column whose drain (source) net is otherwise a bar of pins at one
    height moves under (over) the middle of that bar: a tail source meets the pair's source line in
    its middle (Razavi's M7 in ag-92). Only into free space (2026-12-07)."""
    pins_of: dict[str, list[tuple[str, tuple[int, int]]]] = {}
    for j, o in out.items():
        for pn, m in dev[j].pins.items():
            if pn in SYMBOLS[dev[j].type].pins and not (dev[j].type in MOS and pn == "B"):
                pins_of.setdefault(m, []).append((j, pin_position(o, dev[j].type, pn)))
    for c in p.columns:
        if len(c) != 1:
            continue
        i = c[0]
        d, q = dev[i], out[i]
        if d.type not in CHANNEL or i in p.flat or q.rotation % 180:
            continue
        for pn in CHANNEL[d.type]:
            m = d.pins.get(pn)
            if m is None or m in supply | ground:
                continue
            px, py = pin_position(q, d.type, pn)
            bar = [pos for j, pos in pins_of.get(m, []) if j != i]
            if len(bar) < 2 or len({y for _, y in bar}) != 1:
                continue
            xl, xr = min(x for x, _ in bar), max(x for x, _ in bar)
            if (xl + xr) % 2 or not xl < px < xr:
                continue
            dx = (xl + xr) // 2 - px
            if not dx:
                break
            cand = Placement(i, q.x + dx, q.y, q.rotation, q.mirror)
            if _free(bbox(cand, d.type), out, dev, i, margin=1):
                q.x += dx
            break


LIE_TYPES = (DeviceType.RESISTOR, DeviceType.CAPACITOR, DeviceType.INDUCTOR)


def _lying_bridges(dev: dict, out: dict[str, Placement], supply: set, ground: set, p: Plan) -> None:
    """A resistor, capacitor or inductor between two signal nets lies down between two pins of its
    nets at one height, so each side is one straight wire (Razavi's resistor between the cascode
    sources, fig. ag-92; upright it needed two bends). Not on a port's net; only into free space,
    clear of port leads, with no pin of another net on the line, and only when the wiring gets no
    longer (2026-12-07)."""
    pins_of: dict[str, list[tuple[str, tuple[int, int]]]] = {}
    for j, o in out.items():
        for pn, m in dev[j].pins.items():
            if pn in SYMBOLS[dev[j].type].pins and not (dev[j].type in MOS and pn == "B"):
                pins_of.setdefault(m, []).append((j, pin_position(o, dev[j].type, pn)))
    step = {Side.LEFT: (-1, 0), Side.RIGHT: (1, 0), Side.TOP: (0, -1), Side.BOTTOM: (0, 1)}
    leads = set()                                       # where ground() will put the ports' wire in
    for spec in p.ports:
        if spec.device in out:
            (px, py), (dx, dy) = pin_position(out[spec.device], dev[spec.device].type, spec.pin), step[spec.side]
            leads |= {(px + dx * k, py + dy * k) for k in range(1, spec.out + 1)}
    port_nets = {spec.net for spec in p.ports}
    for i, q in out.items():
        d = dev[i]
        if d.type not in LIE_TYPES or q.rotation % 180 or i in p.flat:
            continue
        pins = list(SYMBOLS[d.type].pins)
        nets = [d.pins.get(pn) for pn in pins]
        if len(set(nets)) != 2 or any(m in supply | ground or m in port_nets for m in nets):
            continue
        others = [[pos for j, pos in pins_of.get(m, []) if j != i] for m in nets]
        if not all(others):
            continue
        here = [pin_position(q, d.type, pn) for pn in pins]
        best_cost = sum(min(abs(a[0] - b[0]) + abs(a[1] - b[1]) for b in o) for a, o in zip(here, others))
        best = None
        half = SYMBOLS[d.type].height // 2
        for k in (0, 1):                                # the net on the left
            for lx, y in others[k]:
                for rx, ry in others[1 - k]:
                    if ry != y or rx - lx < 2 * half + 2:
                        continue
                    cx = (lx + rx) // 2
                    for rot in (90, 270):
                        cand = Placement(i, cx, y, rot, Mirror.NONE)
                        ends = [pin_position(cand, d.type, pn) for pn in pins]
                        if ends[k][0] > ends[1 - k][0]:
                            continue
                        c = (ends[k][0] - lx) + (rx - ends[1 - k][0])
                        if c > best_cost or (best is not None and c == best_cost
                                             and abs(y - q.y) >= abs(best.y - q.y)):
                            continue
                        box = bbox(cand, d.type)
                        if not _free(box, out, dev, i, margin=1):
                            continue
                        if any(box[0] - 2 <= px <= box[2] + 2 and box[1] - 2 <= py <= box[3] + 2
                               for px, py in leads):
                            continue
                        if any(b[1] < y < b[3] and b[0] < rx and lx < b[2]
                               for j, o in out.items() if j != i for b in [bbox(o, dev[j].type)]):
                            continue
                        if any(py == y and lx <= px <= rx for m, ps in pins_of.items() if m not in nets
                               for _, (px, py) in ps):
                            continue
                        if any(py == y and lx <= px <= rx for px, py in leads):
                            continue
                        best, best_cost = cand, c
        if best is not None:
            q.x, q.y, q.rotation, q.mirror = best.x, best.y, best.rotation, best.mirror


def _shunts_on_line(n: Netlist, p: Plan, dev: dict, out: dict[str, Placement], supply: set, ground: set) -> None:
    """A two-terminal part hanging off a lying switch's line (one end on the line, the other on a
    rail) moves so that end sits exactly on the line: the wire then meets it with no jog, as
    Razavi draws the sampling capacitors (fig. ag-394). Only toward the line, and only where it
    overlaps nothing."""
    line_y: dict[str, set[int]] = {}
    for i in p.flat:
        if i in out:
            for pin in ("D", "S"):
                line_y.setdefault(dev[i].pins.get(pin), set()).add(pin_position(out[i], dev[i].type, pin)[1])
    if not line_y:
        return
    for i, q in out.items():
        d = dev[i]
        pins = list(SYMBOLS[d.type].pins)
        if d.type in MOS or i in p.flat or len(pins) != 2:
            continue
        nets = [d.pins.get(pin) for pin in pins]
        on_rail = [m for m in nets if m in supply | ground]
        line = [m for m in nets if m in line_y and m not in supply | ground]
        if len(on_rail) != 1 or len(line) != 1 or len(line_y[line[0]]) != 1:
            continue
        y_line = next(iter(line_y[line[0]]))
        py = pin_position(q, d.type, pins[nets.index(line[0])])[1]
        down = on_rail[0] in ground                    # the rail end below: the part hangs under the line
        if py == y_line or (down and py < y_line) or (not down and py > y_line):
            continue
        dy = y_line - py
        box = bbox(Placement(i, q.x, q.y + dy, q.rotation, q.mirror), d.type)
        if any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3]
               for j, o in out.items() if j != i for b in [bbox(o, dev[j].type)]):
            continue
        q.y += dy


def _target(n: Netlist, p: Plan, i: str, dev: dict, out: dict[str, Placement]) -> int:
    """y of a lying switch whose channel lines up with the pins of its aligned net."""
    net = p.align[i]
    ys = [pin_position(out[o.id], o.type, pin)[1] for o in dev.values() if o.id in out and o.id not in p.align
          for pin, m in o.pins.items() if m == net and pin in SYMBOLS[o.type].pins
          and not (o.type in MOS and pin == "B")]
    if not ys:
        return out[i].y
    channel = round(sum(ys) / len(ys))
    return channel - (1 if p.flat[i][1] else -1)


def _symbol(d, cx: int, y: int, p: Plan, rails_of: tuple[set[str], set[str]]) -> Placement:
    """Placement whose channel (or pin line) is at x = cx, centred on row y."""
    q = Placement(d.id, cx, y)
    if d.id in p.flat:                                     # lying switch, channel horizontal
        left, up = p.flat[d.id]
        low = "S" if d.type is DeviceType.NMOS else "D"    # the pin at offset (1, 2) of the symbol
        if left == low:
            q.rotation, q.mirror = 90, (Mirror.NONE if up else Mirror.HORIZONTAL)
        else:
            q.rotation, q.mirror = 270, (Mirror.HORIZONTAL if up else Mirror.NONE)
    elif d.type in MOS:
        right = d.id in p.gate_right
        q.mirror = Mirror.HORIZONTAL if right else Mirror.NONE
        q.x = cx + (1 if right else -1)                    # the channel is 1 unit beside the centre
    elif d.type in CHANNEL:
        q.mirror = Mirror.HORIZONTAL if d.id in p.gate_right else Mirror.NONE
    elif d.type is DeviceType.DIODE:
        q.rotation = 90 if d.pins["A"] == p.upper[d.id] else 270      # anode up when it is the upper net
    else:
        first = PIN_NAMES[d.type][0]
        q.rotation = 0 if d.pins[first] == p.upper[d.id] else 180
    if d.type in MOS:                                      # body rule B + M1 (SHARED_WORK item 1)
        # B: hidden only when on the default rail; M1: with more than one ground (supply) net,
        # every NMOS (PMOS) body is drawn; with none, there is no default rail to imply
        q.show_body = body_shown(d, *rails_of)
    return q


# ----------------------------------------------------------------------------- ports

def _plan_ports(n: Netlist, s: Structure | None, p: Plan, dev: dict, rail_nets: set[str],
                roles: dict) -> list[Port]:
    placed = {q.device: q for q in _placements(n, p, dev)}
    nets = [m for m in dict.fromkeys([*n.ports, *(m for m, r in roles.items() if r in PORT_ROLES)])
            if m not in rail_nets and m in n.nets()]
    xs = [pin_position(placed[d.id], d.type, pin)[0] for d in dev.values() for pin in SYMBOLS[d.type].pins]
    mid = (min(xs) + max(xs)) / 2 if xs else 0
    diff = {m for role in (NetRole.INPUT, NetRole.OUTPUT)
            for pair in differential_port_pairs([x for x in nets if roles.get(x) is role]) for m in pair}
    col_of = {i: k for k, c in enumerate(p.columns) for i in c}
    out: list[Port] = []
    for net in nets:
        role = roles.get(net)
        style = PortStyle.FILLED if role is NetRole.BIAS else PortStyle.OPEN
        pins = [(d, pin) for d in dev.values() for pin, m in d.pins.items()
                if m == net and pin in SYMBOLS[d.type].pins and not (d.type in MOS and pin == "B" and not placed[d.id].show_body)]
        if not pins:
            continue
        at = {(d.id, pin): pin_position(placed[d.id], d.type, pin) for d, pin in pins}
        control = [(d, pin) for d, pin in pins if CONTROL.get(d.type) == pin]

        def gate_side(d, pin):
            px = at[(d.id, pin)][0]
            return Side.LEFT if px < placed[d.id].x else Side.RIGHT

        if role in (NetRole.INPUT, NetRole.BIAS, NetRole.CLOCK) and control:
            lying = [(d, pin) for d, pin in control if d.id in p.flat]
            upright = [(d, pin) for d, pin in control if d.id not in p.flat]
            for d, pin in lying:                            # each lying switch: a port at its gate
                up = p.flat[d.id][1]
                mate = next((o for o, _ in lying if o.id != d.id and col_of[o.id] == col_of[d.id]
                             and p.row[o.id] == p.row[d.id] + (1 if not up else -1) and p.flat[o.id][1] != up), None)
                if mate is not None and not up:             # gates facing each other: one port beside
                    out.append(Port(net, d.id, pin, Side.LEFT, style=style))
                elif mate is None:
                    out.append(Port(net, d.id, pin, Side.TOP if up else Side.BOTTOM, style=style))
            if not upright:
                continue
            halves = {p.half.get(d.id) for d, _ in upright}
            if net in p.one_port and len(upright) == 2 and halves == {-1, 1}:
                d, pin = min(upright, key=lambda dp: (at[(dp[0].id, dp[1])][0], dp[0].id))
                out.append(Port(net, d.id, pin, gate_side(d, pin), GATE_PORT_OUT, style=style))
                continue
            if role is not NetRole.INPUT and -1 in halves and 1 in halves:
                # feeds both halves of a mirrored block: a port on each side and at each axis device
                for h, pick in ((-1, min), (1, max)):
                    d, pin = pick((dp for dp in upright if p.half.get(dp[0].id) == h),
                                  key=lambda dp: (at[(dp[0].id, dp[1])][0], dp[0].id))
                    out.append(Port(net, d.id, pin, gate_side(d, pin), GATE_PORT_OUT, style=style))
                for d, pin in upright:
                    if p.half.get(d.id) == 0:
                        out.append(Port(net, d.id, pin, gate_side(d, pin), GATE_PORT_OUT, style=style))
                continue
            pins = upright
        elif role is NetRole.OUTPUT:
            pins = [(d, pin) for d, pin in pins if CONTROL.get(d.type) != pin] or pins
        # a signal path (the net reaches only lying switches and passives): the port on a switch's
        # line, outward from that pin, beyond the net's last pin that way (Razavi, fig. ag-394)
        on_line = [(d, pin) for d, pin in pins if d.id in p.flat and pin in ("D", "S")]
        if on_line and all(d.id in p.flat or d.type not in CONTROL for d, _ in pins):
            def outward(dp):
                return Side.LEFT if dp[1] == p.flat[dp[0].id][0] else Side.RIGHT
            lefts = [dp for dp in on_line if outward(dp) is Side.LEFT]
            rights = [dp for dp in on_line if outward(dp) is Side.RIGHT]
            if role is NetRole.INPUT:                        # the side the role asks for, if there is a pin
                cands = lefts or rights
            elif role is NetRole.OUTPUT:
                cands = rights or lefts
            else:
                cands = lefts or rights
            if outward(cands[0]) is Side.LEFT:
                d, pin = min(cands, key=lambda dp: (at[(dp[0].id, dp[1])][0], at[(dp[0].id, dp[1])][1], dp[0].id))
                reach = at[(d.id, pin)][0] - min(at[k][0] for k in at)
                out.append(Port(net, d.id, pin, Side.LEFT, reach + PORT_OUT, style=style))
            else:
                d, pin = max(cands, key=lambda dp: (at[(dp[0].id, dp[1])][0], -at[(dp[0].id, dp[1])][1], dp[0].id))
                reach = max(at[k][0] for k in at) - at[(d.id, pin)][0]
                out.append(Port(net, d.id, pin, Side.RIGHT, reach + PORT_OUT, style=style))
            continue
        # otherwise not on a lying switch's line, which its body would hide
        pins = [dp for dp in pins if not (dp[0].id in p.flat and dp[1] in ("D", "S"))] or pins
        if net in diff:
            side = None                                      # each half on its own side
        elif role is NetRole.OUTPUT:
            side = Side.RIGHT
        elif role in (NetRole.INPUT, NetRole.BIAS, NetRole.CLOCK):
            side = Side.LEFT
        else:
            side = None
        key = lambda dp: (at[(dp[0].id, dp[1])][0], dp[0].id)    # noqa: E731
        if side is Side.LEFT:
            d, pin = min(pins, key=key)
        elif side is Side.RIGHT:
            d, pin = max(pins, key=key)
        else:
            d, pin = min(pins, key=lambda dp: (-abs(at[(dp[0].id, dp[1])][0] - mid), dp[0].id))
        px, _ = at[(d.id, pin)]
        if CONTROL.get(d.type) == pin and d.id not in p.flat:
            port_side = gate_side(d, pin)                    # outward from the gate (base)
        elif side is not None:
            port_side = side
        else:
            port_side = Side.LEFT if px < mid else Side.RIGHT
        lead = GATE_PORT_OUT if CONTROL.get(d.type) == pin and d.id not in p.flat else PORT_OUT
        out.append(Port(net, d.id, pin, port_side, lead, style=style))
    return out
