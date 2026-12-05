"""
Structure analysis helpers (net roles, rails, switches) and the rule-based recogniser that filled
agents.ir.Structure before stage 2 became a graph method. Since 2026-12-01 analyze() runs the graph
analysis of agents/graph/ (typed graph, block library, signal-flow layering); the rules below are
kept as analyze_rules(), which the graph method reproduces (tests/test_graph.py).

What it finds (from connectivity only, never from the drawing):
  net roles     by name: VIN*, INP/INN, VIP, RFIN... -> input; VOUT*, OUT*, VO*, IOUT, VREF -> output;
                VB*, VBIAS, IBIAS, VCM*, VCTRL... -> bias; CLK, CK, PHI -> clock; VDD... / VSS, GND, 0 -> supply / ground
  diff pair     two MOS of one type sharing a source net that is not a rail, with different gates and
                drains (a cross-coupled pair, each gate on the other's drain, is kept as a symmetric pair
                but not called a differential pair)
  tail source   the transistor whose drain sits on that shared source net
  mirror        MOS of one type sharing gate and source nets, one of them diode-connected (G = D)
  symmetry      per diff pair: the pair, then every same-type pair hanging off its two drain nets
                (loads, cascodes), followed upward; the tail is on the axis. pairs[0] is the diff pair
  stages        stage 1 = transistors whose gate (base) is on an input net; transistors sharing a
                channel net (D/S, C/E) with a stage's transistors join it; stage k+1 = transistors whose
                gate is on a channel net of stage k. Passives join the lowest neighbouring stage.
                Devices in no stage are listed as bias_devices.
"""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations

from agents.ir import (Block, BlockKind, DeviceType, NetRole, Netlist, Stage, StageRole, Structure,
                       SymmetryGroup)
from agents.spice import GROUND_NAMES, SUPPLY_NAMES

MOS = (DeviceType.NMOS, DeviceType.PMOS)
BJT = (DeviceType.NPN, DeviceType.PNP)
CHANNEL = {DeviceType.NMOS: ("D", "S"), DeviceType.PMOS: ("D", "S"), DeviceType.NPN: ("C", "E"),
           DeviceType.PNP: ("C", "E")}
CONTROL = {DeviceType.NMOS: "G", DeviceType.PMOS: "G", DeviceType.NPN: "B", DeviceType.PNP: "B"}
CARRY = (DeviceType.RESISTOR, DeviceType.INDUCTOR, DeviceType.DIODE, DeviceType.VSOURCE, DeviceType.ISOURCE)


def rails(n: Netlist) -> tuple[set[str], set[str]]:
    """(supply nets, ground nets), exactly as the netlist gives them: Netlist.supply_nets /
    ground_nets, which come from the parser's role hints (netlist_ir.adapter). Since 2026-12-03 the
    names are no longer guessed here (members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1, update
    point 8); a net in both lists counts as ground (the gallery tags every rail label "vdd")."""
    ground = set(n.ground_nets)
    supply = set(n.supply_nets) - ground
    return supply, ground


def body_shown(d, supply: set[str], ground: set[str]) -> bool:
    """MOS body rule B + M1 (SHARED_WORK item 1): the body is drawn unless it is on the device's
    default rail (NMOS: ground, PMOS: supply) and there is exactly one such net. Placement
    (place/initial.py) and the rubric (R15) use this one rule; acceptance applies the same rule."""
    rail = ground if d.type is DeviceType.NMOS else supply
    return "B" in d.pins and (len(rail) != 1 or d.pins["B"] not in rail)


def switches(n: Netlist, roles: dict[str, NetRole] | None = None) -> set[str]:
    """MOS used as pass switches: gate on a clock net and neither D nor S on a rail. Textbooks draw
    them horizontally (Razavi ag-386 to ag-394), so the upright-MOS and branch-column rules skip them
    (and the placement lays them flat). Drawn upright like any other, so not switches here:
      - a clocked tail or reset device tied to a rail (ag-1046);
      - one stacked on another transistor's channel: an end on an internal net that joins the
        channel of a transistor that is not clocked, where nothing else hangs but channels,
        gates, resistors, inductors and sources (the clocked devices in the stacks of a latch or a
        TSPC gate, ag-740, ag-568; the LO pair of a mixer on its RF device, ag-500, ag-508).
        A capacitor on the node makes it a sampling node (ag-394);
      - a reset or feedback switch between internal nodes or outputs, bridging the lines it joins
        (ag-1039, Allen fig.): only a switch on a signal path lies flat, i.e. one reached from a
        free end (a port or input only switches touch: a sampler's input, ag-386 to ag-394; the
        inputs of a sampled comparator, ag-1038) through switches."""
    supply, ground = rails(n)
    role = lambda net: (roles or {}).get(net) or net_role(net)     # noqa: E731
    clocked = {d.id for d in n.devices if d.type in MOS and role(d.pins["G"]) is NetRole.CLOCK and
               not ({d.pins["D"], d.pins["S"]} & (supply | ground))}
    outside = set(n.ports) | {m for m in n.nets() if role(m) in (NetRole.INPUT, NetRole.OUTPUT)}
    term: dict[str, list] = {}
    for d in n.devices:
        for pin, net in d.pins.items():
            if not (d.type in MOS and pin == "B"):
                term.setdefault(net, []).append((d, pin))

    def stacked(d) -> bool:
        for pin in ("D", "S"):
            net = d.pins[pin]
            others = [(o, q) for o, q in term.get(net, []) if o.id != d.id]
            if net not in outside and others and \
                    all(o.type in CARRY or o.type in CHANNEL for o, _ in others) and \
                    any(o.type in CHANNEL and q in CHANNEL[o.type] and o.id not in clocked for o, q in others):
                return True
        return False
    cand = {d.id: d for d in n.devices if d.id in clocked and not stacked(d)}
    inputs = set(n.ports) | {m for m in n.nets() if role(m) is NetRole.INPUT}
    reached = {m for m in inputs if term.get(m) and all(o.id in cand and q in ("D", "S") for o, q in term[m])}
    flat: set[str] = set()
    grew = True
    while grew:                                    # along the signal path, switch by switch
        grew = False
        for i, d in cand.items():
            if i not in flat and {d.pins["D"], d.pins["S"]} & reached:
                flat.add(i)
                reached |= {d.pins["D"], d.pins["S"]}
                grew = True
    return flat


def net_role(name: str) -> NetRole | None:
    s = re.sub(r"[_\s]", "", name.lower())
    if s in SUPPLY_NAMES:
        return NetRole.SUPPLY
    if s in GROUND_NAMES:
        return NetRole.GROUND
    # clocks: CLK, CK, PHI1, ... and the dataset's own names VCLK1-4, VLATCH1-2 (a latch phase), and
    # a mixer's local oscillator VLO, LO1, ... (it switches its MOS like a clock)
    if re.match(r"^(v?clk|v?ck|v?phi|φ|clock|v?latch|v?lo\d*([+\-pn]|bar|dc)?$|v?lo_?bar)", s):
        return NetRole.CLOCK
    if re.match(r"^(v?out|vo\d*[+\-pn]?$|vo[pn]|iout|dout|rfout|vif|dcout|vref)", s):
        return NetRole.OUTPUT
    if re.match(r"^(v?b(ias)?\d*[np]?$|vb[a-z]?\d|v[np]b|ibias|ib\d|vcm|vctrl|vcont|vgg|bias)", s):
        return NetRole.BIAS
    if re.match(r"^(v?in|vi\d|vi[pnm]|vi$|iin|inp|inn|rfin|vrf|rf[+\-])", s):
        return NetRole.INPUT
    return None


def channel_nets(n: Netlist, dev) -> list[str]:
    if dev.type in CHANNEL:
        return [dev.pins[p] for p in CHANNEL[dev.type] if p in dev.pins]
    return list(dev.pins.values())


def net_stages(n: Netlist, s: Structure) -> dict[str, int]:
    """Net -> stage number it belongs to: 0 for input nets, k for a channel net of a stage-k transistor."""
    supply, ground = rails(n)
    out = {net: 0 for net, r in s.net_roles.items() if r is NetRole.INPUT}
    devs = {d.id: d for d in n.devices}
    for st in s.stages:
        for i in st.devices:
            if devs[i].type in CHANNEL:
                for net in channel_nets(n, devs[i]):
                    if net not in supply | ground:
                        out[net] = min(out.get(net, st.order + 1), st.order + 1)
    return out


def _attached(n: Netlist, x, y, na: str, nb: str) -> bool:
    """x hangs off net na and y off net nb as mirror images of each other.
    Transistors: same type and a shared gate (load, cascode) or gates cross-coupled to na/nb.
    Passives: same type and their other terminals on the same net (e.g. both resistors to VDD)."""
    if x.type != y.type or na not in channel_nets(n, x) or nb not in channel_nets(n, y):
        return False
    if x.type in CONTROL:
        gx, gy = x.pins.get(CONTROL[x.type]), y.pins.get(CONTROL[y.type])
        return gx == gy or {gx, gy} == {na, nb}
    ox = sorted(m for m in x.pins.values() if m != na)
    oy = sorted(m for m in y.pins.values() if m != nb)
    return ox == oy


def analyze(n: Netlist) -> Structure:
    """Proposal stage 2, since 2026-12-01 the graph analysis of agents/graph/analysis.py (same
    stages, pairs and symmetry as the rules below, plus more block kinds). analyze_rules is the
    rule version, kept for the equivalence test (tests/test_graph.py)."""
    from agents.graph.analysis import analyze as graph_analyze
    return graph_analyze(n)


def analyze_rules(n: Netlist) -> Structure:
    supply, ground = rails(n)
    rail = supply | ground
    devs = {d.id: d for d in n.devices}
    mos = [d for d in n.devices if d.type in MOS]
    roles = {net: r for net in n.nets() if (r := net_role(net))}
    for net in supply:
        roles[net] = NetRole.SUPPLY
    for net in ground:
        roles[net] = NetRole.GROUND

    blocks: list[Block] = []
    symmetry: list[SymmetryGroup] = []

    # ---- differential and cross-coupled pairs, tails
    by_source = defaultdict(list)
    sw = switches(n, roles)
    for d in mos:
        if d.pins["S"] not in rail and d.id not in sw:
            by_source[(d.type, d.pins["S"])].append(d)
    for (_, s_net), group in sorted(by_source.items()):
        if len(group) != 2:
            continue
        a, b = sorted(group, key=lambda d: d.id)
        if a.pins["G"] == b.pins["G"] or a.pins["D"] == b.pins["D"] or a.pins["G"] in rail or b.pins["G"] in rail:
            continue
        # a real pair hangs on one tail: exactly one other device touches the shared source net
        # (a switch and its dummy, or a follower with feedback, also share a node but have no tail)
        # ... and its shared source is an internal node, never a port (ag-263: two MOS on the output)
        others = [t for t in n.devices if t.id not in (a.id, b.id) and s_net in t.pins.values()]
        if s_net in n.ports or roles.get(s_net) in (NetRole.INPUT, NetRole.OUTPUT) or \
                len(others) != 1 or others[0].type is DeviceType.CAPACITOR or \
                (others[0].type in CHANNEL and others[0].pins[CHANNEL[others[0].type][0]] != s_net):
            continue                       # a capacitor carries no tail current
        tail = others[0]
        cross = a.pins["G"] == b.pins["D"] and b.pins["G"] == a.pins["D"]
        kind = BlockKind.OTHER if cross else BlockKind.DIFF_PAIR
        blocks.append(Block(f"B{len(blocks) + 1}", kind, [a.id, b.id],
                            {a.id: "cross-coupled" if cross else "input", b.id: "cross-coupled" if cross else "input"}))
        blocks.append(Block(f"B{len(blocks) + 1}", BlockKind.TAIL_SOURCE, [tail.id], {tail.id: "tail"}))
        on_axis = [tail.id]
        pairs = [(a.id, b.id)]
        # follow same-type pairs hanging off the two drain nets, upward through the branches
        frontier, used = [(a.pins["D"], b.pins["D"])], {a.id, b.id, *on_axis}
        while frontier:
            na, nb = frontier.pop()
            if na in rail or nb in rail or na == nb:
                continue
            for u, v in combinations([d for d in n.devices if d.id not in used], 2):
                hit = next(((x, y) for x, y in ((u, v), (v, u)) if _attached(n, x, y, na, nb)), None)
                if hit:
                    x, y = hit
                    pairs.append((x.id, y.id))
                    used |= {x.id, y.id}
                    ox = [m for m in channel_nets(n, x) if m != na]
                    oy = [m for m in channel_nets(n, y) if m != nb]
                    if ox and oy:
                        frontier.append((ox[0], oy[0]))
        symmetry.append(SymmetryGroup(f"AX{len(symmetry) + 1}", pairs, on_axis))

    # ---- current mirrors (shared gate and source, one diode-connected)
    by_gate = defaultdict(list)
    for d in mos:
        if d.pins["G"] not in rail:
            by_gate[(d.type, d.pins["G"], d.pins["S"])].append(d)
    for (_, g, _), group in sorted(by_gate.items()):
        refs = [d for d in group if d.pins["D"] == g]
        if len(group) >= 2 and refs:
            ref = sorted(refs, key=lambda d: d.id)[0]
            blocks.append(Block(f"B{len(blocks) + 1}", BlockKind.CURRENT_MIRROR,
                                [d.id for d in sorted(group, key=lambda d: d.id)],
                                {d.id: "reference" if d is ref else "output" for d in group}))

    # ---- stages: gate-driven propagation from the inputs
    inputs = {net for net, r in roles.items() if r is NetRole.INPUT}
    stage_of: dict[str, int] = {}
    driving = set(inputs)
    k = 0
    while driving:
        k += 1
        new = [d.id for d in n.devices if d.id not in stage_of and d.type in CONTROL
               and d.pins.get(CONTROL[d.type]) in driving]
        if not new:
            break
        for i in new:
            stage_of[i] = k
        changed = True
        while changed:                     # transistors sharing a channel net join the stage
            changed = False
            nets_k = {m for i, s in stage_of.items() if s == k for m in channel_nets(n, devs[i])} - rail
            for d in n.devices:
                if d.id not in stage_of and d.type in CHANNEL and set(channel_nets(n, d)) & nets_k:
                    stage_of[d.id] = k
                    changed = True
        driving = {m for i, s in stage_of.items() if s == k for m in channel_nets(n, devs[i])} - rail
    changed = True                         # passives: lowest neighbouring stage, through any pin
    while changed:                         # of a stage device or of an already placed passive
        changed = False
        for d in n.devices:
            if d.id not in stage_of and d.type not in CHANNEL:
                near = [stage_of[o.id] for o in n.devices if o.id in stage_of
                        and (set(d.pins.values()) - rail) & set(o.pins.values())]
                if near:
                    stage_of[d.id] = min(near)
                    changed = True
    # Devices joined to a stage by a current path (transistor channels, any passive terminal, not
    # through a rail) belong to it, e.g. a second tail source behind a degeneration resistor (ag-220).
    # Only devices with no such path to any stage are auxiliary (bias generators, start-up).
    def conduct(d):
        return set(channel_nets(n, d)) - rail if d.type in CHANNEL else set(d.pins.values()) - rail
    comp: dict[str, int] = {}
    for d in n.devices:
        if d.id in comp:
            continue
        todo, k = [d], len(comp)
        while todo:
            x = todo.pop()
            if x.id in comp:
                continue
            comp[x.id] = k
            todo += [o for o in n.devices if o.id not in comp and conduct(o) & conduct(x)]
    for d in n.devices:
        if d.id not in stage_of:
            peers = [stage_of[o.id] for o in n.devices if comp[o.id] == comp[d.id] and o.id in stage_of]
            if peers:
                stage_of[d.id] = min(peers)
    n_stages = max(stage_of.values(), default=0)
    stages = []
    for s in range(1, n_stages + 1):
        members = sorted(i for i, v in stage_of.items() if v == s)
        role = StageRole.INPUT if s == 1 else StageRole.OUTPUT if s == n_stages else StageRole.GAIN
        stages.append(Stage(f"S{s}", s - 1, role, [], members))
    bias = sorted(d.id for d in n.devices if d.id not in stage_of)
    differential = any(b.kind is BlockKind.DIFF_PAIR for b in blocks) and \
        sum(1 for r in roles.values() if r is NetRole.OUTPUT) >= 2
    return Structure(n.name, blocks, stages, symmetry, [], bias, roles, differential)
