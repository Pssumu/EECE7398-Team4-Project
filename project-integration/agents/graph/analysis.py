"""
Graph-based structure analysis, proposal stage 2: netlist -> Structure (structure.json).

    from agents.graph import analyze, write_structure
    s = analyze(netlist)
    write_structure(s, "structure.json")

Steps (each on the typed device-net graph of typed_graph.py):
  1. net roles: rails, ports, inputs, outputs, bias lines, clocks, by name (structure_lite.net_role)
  2. coupled groups: devices joined through drain/source nets, rails excluded (channel-connected
     components; capacitors and gates do not join), with the resistors, sources and diodes on them
  3. signal flow: a directed graph between the transistor groups, A -> B when a net of A is a gate
     (base) in B; stages are its layers counted from the groups the inputs drive (breadth first), so
     stage k+1 is what stage k drives. Each stage lists the nets it is driven by and the nets it
     drives (or outputs), and its blocks: blocks -> stages -> circuit is the hierarchy.
     Passives join the lowest neighbouring stage; devices on a current path to a stage join it;
     the rest is the bias network.
  4. blocks: the library of blocks.py by subgraph matching (differential and cross-coupled pairs
     with their tails, cross-coupled pairs on a rail, cascode links -> cascode chains); current
     mirrors (transistors sharing gate and source, one diode-connected); and single devices by
     their place in the signal flow: common source, source follower, common gate, active loads
     (current-source and diode loads), passive loads, compensation capacitors between stages, the
     bias network.
  5. symmetry: from each pair (a differential or cross-coupled pair on its tail, then a
     cross-coupled pair on a rail), the same-type pairs hanging off its two drains, followed
     upward; the tail on the axis.
Steps 2, 3 and the pairs-with-tails of 5 give the same stages, pairs and symmetry as the rules of
agents/rubric/structure_lite.py (checked on every circuit in tests/test_graph.py); the cross-coupled
pairs on a rail, the BJT pairs and the other block kinds are new.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import networkx as nx

from agents.ir import (Block, BlockKind, DeviceType, NetRole, Netlist, Stage, StageRole, Structure,
                       SymmetryGroup, to_dict)
from agents.rubric.checks import differential_port_pairs
from agents.rubric.structure_lite import (CHANNEL, CONTROL, _attached, channel_nets, net_role, rails,
                                          switches)

from .blocks import N_TYPES, find_blocks
from .typed_graph import typed_graph

CARRIERS = (DeviceType.RESISTOR, DeviceType.INDUCTOR, DeviceType.DIODE, DeviceType.VSOURCE, DeviceType.ISOURCE)


def write_structure(s: Structure, path) -> None:
    Path(path).write_text(json.dumps(to_dict(s), indent=1), encoding="utf-8")


def _roles(n: Netlist) -> dict[str, NetRole]:
    supply, ground = rails(n)
    roles = {m: r for m in n.nets() if (r := net_role(m))}
    for m in supply:
        roles[m] = NetRole.SUPPLY
    for m in ground:
        roles[m] = NetRole.GROUND
    return roles


def coupled_groups(n: Netlist, rail: set[str]) -> list[list[str]]:
    """Devices joined by current-carrying terminals through non-rail nets (step 2)."""
    g = nx.Graph()
    g.add_nodes_from(d.id for d in n.devices)
    by_net = defaultdict(list)
    for d in n.devices:
        if d.type is DeviceType.CAPACITOR:
            continue
        pins = CHANNEL.get(d.type, tuple(d.pins))
        for p in pins:
            if p in d.pins and d.pins[p] not in rail:
                by_net[d.pins[p]].append(d.id)
    for ids in by_net.values():
        g.add_edges_from((ids[0], i) for i in ids[1:])
    order = {d.id: k for k, d in enumerate(n.devices)}
    return sorted((sorted(c, key=order.get) for c in nx.connected_components(g)), key=lambda c: order[c[0]])


def _stages(n: Netlist, roles: dict, rail: set[str]) -> tuple[dict[str, int], dict[int, set[str]]]:
    """Step 3: stage of every device (1, 2, ...), and the nets driving each stage."""
    devs = {d.id: d for d in n.devices}
    trans = [d for d in n.devices if d.type in CHANNEL]
    # transistor groups: joined through drain/source nets
    tg = nx.Graph()
    tg.add_nodes_from(d.id for d in trans)
    by_net = defaultdict(list)
    for d in trans:
        for m in channel_nets(n, d):
            if m not in rail:
                by_net[m].append(d.id)
    for ids in by_net.values():
        tg.add_edges_from((ids[0], i) for i in ids[1:])
    comp = {i: k for k, c in enumerate(nx.connected_components(tg)) for i in c}
    members = defaultdict(set)
    for i, k in comp.items():
        members[k].add(i)
    nets_of = {k: {m for i in ids for m in channel_nets(n, devs[i])} - rail for k, ids in members.items()}
    # signal flow: group A drives group B when a net of A is a gate (base) in B
    flow = nx.DiGraph()
    flow.add_nodes_from(members)
    gate_of = defaultdict(set)
    for d in n.devices:
        if d.type in CONTROL and d.pins.get(CONTROL[d.type]) is not None:
            gate_of[d.pins[CONTROL[d.type]]].add(comp[d.id] if d.id in comp else None)
    for a, ms in nets_of.items():
        for m in ms:
            for b in gate_of.get(m, ()):
                if b is not None and b != a:
                    flow.add_edge(a, b)
    inputs = {m for m, r in roles.items() if r is NetRole.INPUT}
    first = {k for m in inputs for k in gate_of.get(m, ()) if k is not None}
    stage_of: dict[str, int] = {}
    driven: dict[int, set[str]] = {}
    if first:
        for k, layer in enumerate(nx.bfs_layers(flow, sorted(first)), start=1):
            for g in layer:
                for i in members[g]:
                    stage_of[i] = k
        for k in set(stage_of.values()):
            prev = inputs if k == 1 else {m for i, s in stage_of.items() if s == k - 1 and devs[i].type in CHANNEL
                                          for m in channel_nets(n, devs[i])} - rail
            driven[k] = {devs[i].pins[CONTROL[devs[i].type]] for i, s in stage_of.items() if s == k
                         and devs[i].type in CONTROL and devs[i].pins.get(CONTROL[devs[i].type]) in prev}
    # passives: the lowest neighbouring stage, through any pin of a stage device or a placed passive
    changed = True
    while changed:
        changed = False
        for d in n.devices:
            if d.id not in stage_of and d.type not in CHANNEL:
                near = [stage_of[o.id] for o in n.devices if o.id in stage_of
                        and (set(d.pins.values()) - rail) & set(o.pins.values())]
                if near:
                    stage_of[d.id] = min(near)
                    changed = True
    # a device on a current path to a stage (through any passive terminal) belongs to it
    cg = nx.Graph()
    cg.add_nodes_from(devs)
    conduct = {d.id: (set(channel_nets(n, d)) - rail if d.type in CHANNEL else set(d.pins.values()) - rail)
               for d in n.devices}
    by_net = defaultdict(list)
    for i, ms in conduct.items():
        for m in ms:
            by_net[m].append(i)
    for ids in by_net.values():
        cg.add_edges_from((ids[0], i) for i in ids[1:])
    for c in nx.connected_components(cg):
        peers = [stage_of[i] for i in c if i in stage_of]
        if peers:
            for i in c:
                stage_of.setdefault(i, min(peers))
    return stage_of, driven


def analyze(n: Netlist) -> Structure:
    supply, ground = rails(n)
    rail = supply | ground
    devs = {d.id: d for d in n.devices}
    roles = _roles(n)
    sw = switches(n, roles)
    G = typed_graph(n, roles)
    matches = find_blocks(G)

    blocks: list[Block] = []
    symmetry: list[SymmetryGroup] = []

    def add(kind, ids, roles_):
        blocks.append(Block(f"B{len(blocks) + 1}", kind, list(ids), dict(roles_)))

    # ---- pairs on their tails, in the order the rules used (device type, then shared source net)
    stage_of, driven = _stages(n, roles, rail)
    # pairs on a tail written as a port (diff_pair_port_tail): a differential pair unless both gates
    # sit on clock / bias / control lines (one input on a bias reference is still a differential
    # pair, ag-242). Both gates control: a symmetric current-steering pair when both drains are off
    # the rails (CML clocked pairs), kept as OTHER, so R4's outward-gate test for a differential pair
    # skips it (its group is still checked for symmetry about its axis); no pair when the current is
    # steered to a rail (a charge pump, ag-552)
    def port_tail_kind(m):
        if not all(roles.get(m[v]) in (NetRole.CLOCK, NetRole.BIAS) for v in ("ga", "gb")):
            return BlockKind.DIFF_PAIR
        return BlockKind.OTHER if m["da"] not in rail and m["db"] not in rail else None
    # a candidate with a device in a tailed pair (on the pair or as its tail) never becomes its own
    # pair (ag-554), so it is dropped before it can count for fully_diff below
    tailed_devs = {m[v] for t, X, m in matches if t.tail for v in ("A", "B", "A1", "A2", "B1", "B2", "T") if v in m}
    port_tailed = sorted(((t, X, m, k) for t, X, m in matches
                          if t.name == "diff_pair_port_tail" and (k := port_tail_kind(m))
                          and not {m["A"], m["B"]} & tailed_devs),
                         key=lambda tm: (devs[tm[2]["A"]].type.value, tm[2]["t"]))
    port_diff = [m for t, X, m, k in port_tailed if k is BlockKind.DIFF_PAIR]
    tailed_ids = {m[v] for t, X, m in matches if t.tail for v in ("A", "B", "A1", "A2", "B1", "B2") if v in m} | \
        {m[v] for m in port_diff for v in ("A", "B")}
    fully_diff = (any(t.kind is BlockKind.DIFF_PAIR and t.tail for t, X, m in matches) or bool(port_diff)) and \
        sum(1 for r in roles.values() if r is NetRole.OUTPUT) >= 2
    # each device of a port-tail candidate pairs only with its partner: no group's growth may split a
    # candidate (Codex review rounds 3-4), so every candidate counted above keeps its pair; empty
    # without such a candidate, so other circuits grow as before
    partner = {m[x]: m[y] for t, X, m, k in port_tailed for x, y in (("A", "B"), ("B", "A"))}
    seed_stage = [0]
    port_pairs = {pr for role in (NetRole.INPUT, NetRole.OUTPUT)
                  for pr in differential_port_pairs([m for m in n.nets() if roles.get(m) is role])}

    def attached(x, y, na, nb, mirrored) -> bool:
        """x on net na and y on nb are mirror images: the rules' test (a shared gate, gates crossed to
        na/nb, passives on one net), or transistors whose gates sit on two nets already known to be
        mirror images (the latch stack of ag-740 under its cross-coupled outputs), or transistors whose
        gates are na and nb themselves: in a fully differential circuit, the pair of a later stage that
        these two nodes drive, when it has no tail of its own (that one is its own group, ag-142)."""
        if _attached(n, x, y, na, nb):
            return True
        if x.type != y.type or x.type not in CONTROL:
            return False
        gx, gy = x.pins.get(CONTROL[x.type]), y.pins.get(CONTROL[y.type])
        if fully_diff and (gx, gy) == (na, nb) and na not in rail and nb not in rail and \
                x.id not in tailed_ids and y.id not in tailed_ids and \
                stage_of.get(x.id, 0) == stage_of.get(y.id, 0) > seed_stage[0] and \
                not ({na, nb} & (set(channel_nets(n, x)) | set(channel_nets(n, y)))):
            return True                  # driven by the two nodes, not tied back to them by a channel (a latch
            #                              is): the next stage's pair (Razavi's ag-364 M9/M10)
        if na not in channel_nets(n, x) or nb not in channel_nets(n, y):
            return False
        return (gx, gy) in mirrored or (gy, gx) in mirrored

    def grow(seeds, on_axis, exclude=frozenset()) -> SymmetryGroup:
        """Symmetry group: the seed pairs, then same-type pairs hanging off their drain nets, upward.
        exclude: devices that belong to another group already and may not join this one."""
        pairs = [(a.id, b.id) for a, b in seeds]
        seed_stage[0] = min(stage_of.get(a.id, 0) for a, _ in seeds)
        frontier = [(a.pins[CHANNEL[a.type][0]], b.pins[CHANNEL[b.type][0]]) for a, b in seeds]
        mirrored = set(port_pairs) | set(frontier)
        used = {x.id for ab in seeds for x in ab} | set(on_axis) | set(exclude)
        visited: list[tuple[str, str]] = []

        def scan(na, nb):
            for u, v in combinations([d for d in n.devices if d.id not in used], 2):
                if u.id in used or v.id in used:
                    continue                             # paired already in this scan: one pair per device
                if partner.get(u.id, v.id) != v.id or partner.get(v.id, u.id) != u.id:
                    continue                             # would split a port-tail candidate
                hit = next(((x, y) for x, y in ((u, v), (v, u)) if attached(x, y, na, nb, mirrored)), None)
                if hit:
                    x, y = hit
                    pairs.append((x.id, y.id))
                    used.update((x.id, y.id))
                    ox = [m for m in channel_nets(n, x) if m != na]
                    oy = [m for m in channel_nets(n, y) if m != nb]
                    if ox and oy:
                        frontier.append((ox[0], oy[0]))
        while True:
            while frontier:
                na, nb = frontier.pop()
                if na in rail or nb in rail or na == nb:
                    continue
                mirrored.add((na, nb))
                visited.append((na, nb))
                scan(na, nb)
            # again, for pairs whose gates were not yet known to mirror when their nets were scanned
            before = len(pairs)
            for na, nb in list(visited):
                scan(na, nb)
            if len(pairs) == before and not frontier:
                break
        return SymmetryGroup(f"AX{len(symmetry) + 1}", pairs, list(on_axis))

    def natural(i):                                    # M8 before M10
        return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", i)]

    tailed = sorted(((t, X, m) for t, X, m in matches if t.tail),
                    key=lambda tm: (devs[tm[2].get("A") or tm[2]["A1"]].type.value, tm[2]["t"]))
    for t, X, m in tailed:
        tail = devs[m["T"]]
        if t.name == "split_pair":
            # the side of the first input on the left; of the two ways to pair its devices with the
            # other input's, the one whose branches mirror each other further
            A, B = [m["A1"], m["A2"]], [m["B1"], m["B2"]]
            if min(map(natural, B)) < min(map(natural, A)):
                A, B = B, A
            A.sort(key=natural)
            B.sort(key=natural)                        # ties: M8 with M10, M9 with M11
            options =[grow([(devs[A[0]], devs[b1]), (devs[A[1]], devs[b2])], [tail.id]) for b1, b2 in (B, B[::-1])]
            best = max(options, key=lambda g: len(g.pairs))
            for a, b in best.pairs[:2]:
                add(BlockKind.DIFF_PAIR, [a, b], {a: "input", b: "input"})
            add(BlockKind.TAIL_SOURCE, [tail.id], {tail.id: "tail"})
            symmetry.append(best)
            continue
        a, b = sorted((devs[m["A"]], devs[m["B"]]), key=lambda d: d.id)
        cross = t.name == "cross_pair"
        add(t.kind, [a.id, b.id], {a.id: "cross-coupled" if cross else "input", b.id: "cross-coupled" if cross else "input"})
        add(BlockKind.TAIL_SOURCE, [tail.id], {tail.id: "tail"})
        symmetry.append(grow([(a, b)], [tail.id]))

    # ---- pairs on a tail written as a port (no tail device; classified above): a symmetry group
    # with nothing on the axis, exclusive of every device already in a group, on a pair or on an
    # axis (ag-554: M1 is another pair's tail; ag-785: two groups would share the loads R0/R1).
    # A cross-coupled pair cannot match this template (its gate nets are the other's drain nets),
    # so a latch on a port tail stays unpaired for now.
    # A pair already grown into an earlier group as this very pair (ag-320: the PMOS input pair
    # M10/M11 under the NMOS pair's group; an input pair under a latch on its drains) keeps its
    # block, so R4 and SYM still see a differential pair, and joins no second group.
    taken = {i for g in symmetry for p in g.pairs for i in p} | {i for g in symmetry for i in g.on_axis}
    port_groups: list[SymmetryGroup] = []
    for t, X, m, kind in port_tailed:
        a, b = sorted((devs[m["A"]], devs[m["B"]]), key=lambda d: d.id)
        role = "input" if kind is BlockKind.DIFF_PAIR else "steering"
        if any({a.id, b.id} == set(p) for g in symmetry for p in g.pairs):
            add(kind, [a.id, b.id], {a.id: role, b.id: role})        # in a group already, as this pair
            continue
        if a.id in taken or b.id in taken:
            continue
        add(kind, [a.id, b.id], {a.id: role, b.id: role})
        symmetry.append(grow([(a, b)], [], exclude=taken))
        port_groups.append(symmetry[-1])
        taken |= {i for p in symmetry[-1].pairs for i in p}
    port_owned = {i for g in port_groups for p in g.pairs for i in p}

    # ---- current mirrors: transistors sharing gate and source, one diode-connected
    by_gate = defaultdict(list)
    for d in n.devices:
        if d.type in CHANNEL and d.pins.get(CONTROL[d.type]) not in rail:
            by_gate[(d.type, d.pins[CONTROL[d.type]], d.pins[CHANNEL[d.type][1]])].append(d)
    for (_, g, _), group in sorted(by_gate.items(), key=lambda kv: (kv[0][0].value, kv[0][1], kv[0][2])):
        refs = [d for d in group if d.pins[CHANNEL[d.type][0]] == g]
        if len(group) >= 2 and refs:
            ref = sorted(refs, key=lambda d: d.id)[0]
            add(BlockKind.CURRENT_MIRROR, sorted(d.id for d in group),
                {d.id: "reference" if d is ref else "output" for d in group})

    # ---- cross-coupled pairs on a rail: their own symmetry group when not in one already
    in_groups = {i for g in symmetry for p in g.pairs for i in p} | {i for g in symmetry for i in g.on_axis}
    for t, X, m in sorted((tm for tm in matches if tm[0].name == "cross_pair_rail"),
                          key=lambda tm: (devs[tm[2]["A"]].type.value, tm[2]["r"], sorted((tm[2]["A"], tm[2]["B"])))):
        a, b = sorted((devs[m["A"]], devs[m["B"]]), key=lambda d: d.id)
        add(BlockKind.OTHER, [a.id, b.id], {a.id: "cross-coupled", b.id: "cross-coupled"})
        if a.id not in in_groups and b.id not in in_groups:
            # never into a port-tail group's devices (empty unless such a group exists, so the
            # groups of circuits without one are as before)
            symmetry.append(grow([(a, b)], [], exclude=port_owned))
            in_groups |= {i for p in symmetry[-1].pairs for i in p}

    # ---- stages and signal flow
    n_stages = max(stage_of.values(), default=0)
    signal = {m for m, r in roles.items() if r is NetRole.INPUT} | \
             {m for i, k in stage_of.items() if devs[i].type in CHANNEL for m in channel_nets(n, devs[i])} - rail

    def quiet(net):                                    # a gate line that carries no signal
        return net in rail or roles.get(net) in (NetRole.BIAS, NetRole.CLOCK) or net not in signal

    # ---- cascode chains (top -> bottom) from the cascode links whose upper gate is quiet
    links = nx.DiGraph()
    for t, X, m in matches:
        if t.name == "cascode_link" and quiet(m["gu"]) and m["U"] not in sw and m["L"] not in sw:
            links.add_edge(m["U"], m["L"])
    chains = []
    for top in sorted(i for i in links if links.in_degree(i) == 0):
        chain, i = [top], top
        while links.out_degree(i) == 1:
            i = next(iter(links.successors(i)))
            chain.append(i)
        chains.append(chain)
    for c in chains:
        add(BlockKind.CASCODE, c, {i: ("cascode" if k < len(c) - 1 else "lower") for k, i in enumerate(c)})

    # ---- single devices by their place in the signal flow
    paired = {i for b in blocks if b.kind in (BlockKind.DIFF_PAIR, BlockKind.OTHER, BlockKind.TAIL_SOURCE)
              for i in b.devices}
    mirrored = {i for b in blocks if b.kind is BlockKind.CURRENT_MIRROR for i in b.devices}
    cascoded = {i for c in chains for i in c[:-1]}
    gain = set()
    for d in n.devices:
        if d.type not in CHANNEL or d.id in sw or d.id in paired or d.id in mirrored:
            continue                                                 # mirror devices are loads or bias
        hi, lo = CHANNEL[d.type]
        g, dn, sn = d.pins[CONTROL[d.type]], d.pins[hi], d.pins[lo]
        own_rail = ground if d.type in N_TYPES else supply          # where its source sits
        other_rail = supply if d.type in N_TYPES else ground
        if g == dn:
            continue                                                 # diode-connected: a load or a reference
        if not quiet(g):
            if sn in own_rail and dn not in rail:
                add(BlockKind.COMMON_SOURCE, [d.id], {d.id: "gain"})
                gain.add(d.id)
            elif dn in other_rail and sn not in rail:
                add(BlockKind.SOURCE_FOLLOWER, [d.id], {d.id: "buffer"})
        elif sn not in rail and sn in signal and dn not in rail and d.id not in cascoded:
            add(BlockKind.COMMON_GATE, [d.id], {d.id: "gain"})
            gain.add(d.id)
    gain |= {i for b in blocks if b.kind is BlockKind.DIFF_PAIR for i in b.devices}
    gain_drains = defaultdict(set)
    for i in gain:
        gain_drains[devs[i].pins[CHANNEL[devs[i].type][0]]].add(devs[i].type in N_TYPES)
    for d in n.devices:
        if d.type not in CHANNEL or d.id in sw or d.id in gain:
            continue
        hi, lo = CHANNEL[d.type]
        own_rail = ground if d.type in N_TYPES else supply
        dn, sn, g = d.pins[hi], d.pins[lo], d.pins[CONTROL[d.type]]
        opposite = d.type not in N_TYPES            # the polarity of the gain device it loads
        if sn in own_rail and opposite in gain_drains.get(dn, set()) and (quiet(g) or g == dn or d.id in mirrored):
            role = "diode load" if g == dn else "mirror load" if d.id in mirrored else "current-source load"
            add(BlockKind.ACTIVE_LOAD, [d.id], {d.id: role})
    for d in n.devices:
        ends = list(d.pins.values())
        if d.type in (DeviceType.RESISTOR, DeviceType.INDUCTOR) and len(ends) == 2 and \
                (set(ends) & rail) and any(e in gain_drains for e in ends):
            add(BlockKind.PASSIVE_LOAD, [d.id], {d.id: "load"})
        elif d.type is DeviceType.CAPACITOR and len(ends) == 2 and not (set(ends) & rail):
            st = {stage_of[o.id] for o in n.devices if o.id != d.id and o.type in CHANNEL
                  and o.id in stage_of and set(ends) & set(channel_nets(n, o))}
            if len(st) >= 2:
                add(BlockKind.COMPENSATION, [d.id], {d.id: "between stages"})

    # ---- stages with their nets and blocks; the bias network
    stages = []
    for k in range(1, n_stages + 1):
        ids = sorted(i for i, v in stage_of.items() if v == k)
        role = StageRole.INPUT if k == 1 else StageRole.OUTPUT if k == n_stages else StageRole.GAIN
        outs = {m for i in ids if devs[i].type in CHANNEL for m in channel_nets(n, devs[i])} - rail
        later = {devs[i].pins[CONTROL[devs[i].type]] for i, v in stage_of.items() if v > k and devs[i].type in CONTROL}
        out_nets = sorted(m for m in outs if m in later or roles.get(m) is NetRole.OUTPUT)
        in_ids = set(ids)
        stages.append(Stage(f"S{k}", k - 1, role, [b.id for b in blocks if set(b.devices) <= in_ids], ids,
                            sorted(driven.get(k, ())), out_nets))
    bias = sorted(d.id for d in n.devices if d.id not in stage_of)
    if bias:
        add(BlockKind.BIAS, bias, {i: "bias" for i in bias})
    differential = any(b.kind is BlockKind.DIFF_PAIR for b in blocks) and \
        sum(1 for r in roles.values() if r is NetRole.OUTPUT) >= 2
    return Structure(n.name, blocks, stages, symmetry, chains, bias, roles, differential,
                     coupled=coupled_groups(n, rail))
