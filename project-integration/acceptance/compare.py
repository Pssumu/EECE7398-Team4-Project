"""Compare rebuilt connectivity with the netlist truth (exact pin partition).

Pins of a device type in SWAPPABLE may be drawn either way round
(R/C/L ends); every other pin is compared by name (MOS D/S are NOT swappable).
"""
from __future__ import annotations

from collections import Counter, defaultdict

import networkx as nx

SWAPPABLE = {"resistor": ("p", "n"), "capacitor": ("p", "n"), "inductor": ("p", "n")}


def _err(kind, **kw):
    return {"type": kind, **kw}


def check_devices(ir: dict, layout_devices: dict) -> list[dict]:
    errors = []
    truth = {d["id"]: d for d in ir["devices"]}
    for dev_id in sorted(set(truth) - set(layout_devices)):
        errors.append(_err("missing_device", instance=dev_id, message=f"{dev_id} is not drawn"))
    for dev_id in sorted(set(layout_devices) - set(truth)):
        errors.append(_err("extra_device", instance=dev_id, message=f"{dev_id} is drawn but not in the netlist"))
    for dev_id in sorted(set(truth) & set(layout_devices)):
        t, l = truth[dev_id], layout_devices[dev_id]
        if l["type"] is not None and l["type"] != t["type"]:
            errors.append(_err("type_mismatch", instance=dev_id, expected=t["type"], actual=l["type"],
                               message=f"{dev_id} drawn as {l['type']}, netlist says {t['type']}"))
        elif l.get("polarity") and t.get("polarity") not in (None, "unknown") and l["polarity"] != t["polarity"]:
            # an SVG states nmos / pmos / npn / pnp: the drawn polarity must be the netlist's
            # (Codex re-review round 4, finding 2)
            errors.append(_err("type_mismatch", instance=dev_id, expected=t["polarity"], actual=l["polarity"],
                               message=f"{dev_id} drawn as {l['polarity']}, netlist says {t['polarity']}"))
        for pin in sorted(set(t["pins"]) - set(l["pins"])):
            if pin == "b" and t["type"] == "mosfet" and l.get("body") == "implied":
                continue                    # left out on purpose: implied_bodies() checks it
            errors.append(_err("missing_pin", instance=dev_id, pin=pin, message=f"{dev_id}.{pin} has no anchor"))
        for pin in sorted(set(l["pins"]) - set(t["pins"])):
            errors.append(_err("extra_pin", instance=dev_id, pin=pin, message=f"{dev_id}.{pin} is not a pin of a {t['type']}"))
    return errors


DEFAULT_RAIL = {"n": "ground", "p": "supply"}


def implied_bodies(ir: dict, layout_devices: dict, groups: list[dict]) -> list[dict]:
    """Rule B + M1 (notes/SHARED_WORK_CN.md item 1, decision 2).

    A MOS body may be left undrawn only if it is on the default rail: NMOS -> the ground
    net, PMOS -> the supply net, taken from the parser's role hints. If the circuit has
    more than one ground (supply) net, every NMOS (PMOS) body must be drawn (M1).
    An implied body is put back on the drawn piece that carries the rail's name, so it is
    compared like any drawn pin; if it may not be implied, it is left out (-> also `open`).
    """
    errors = []
    rails = {kind: sorted(n for n, v in ir["nets"].items() if (v.get("role") or {}).get("kind") == kind)
             for kind in ("ground", "supply")}
    truth = {d["id"]: d for d in ir["devices"]}
    for dev_id, l in sorted(layout_devices.items()):
        t = truth.get(dev_id)
        if l.get("body") != "implied" or t is None or t["type"] != "mosfet":
            continue
        kind = DEFAULT_RAIL.get(t.get("polarity"))
        nets = rails.get(kind, [])
        if len(nets) != 1:
            errors.append(_err("body_must_be_drawn", instance=dev_id, nets=nets,
                               message=f"{dev_id}: body left out, but the circuit has {len(nets)} {kind} nets "
                                       f"{nets}; draw every body (rule M1)"))
            continue
        if t["pins"]["b"] != nets[0]:
            errors.append(_err("body_not_on_rail", instance=dev_id, expected=nets[0], actual=t["pins"]["b"],
                               message=f"{dev_id}: body is on {t['pins']['b']!r}, not the default rail "
                                       f"{nets[0]!r}; it must be drawn"))
            continue
        home = next((g for g in groups if nets[0] in g["labels"]), None)
        if home is None:
            # no drawn piece carries the rail's name: the implied bodies form their own piece, so the
            # net is still compared (a rail reached only by implied bodies matches; one that also has
            # drawn pins elsewhere comes out as an `open`) (Codex review 2026-12-03, finding 8)
            home = next((g for g in groups if g.get("implied") == nets[0]), None)
            if home is None:
                home = {"pins": set(), "labels": set(), "wires": set(), "implied": nets[0]}
                groups.append(home)
        home["pins"].add((dev_id, "b"))
    return errors


def _swapper(ir: dict, groups: list[dict]):
    """swap_wins(dev, a, b) -> (does reading a and b the other way round fit the drawing better?, score)."""
    truth_net = {(dev, pin): net for net, n in ir["nets"].items() for dev, pin in n["pins"]}
    net_names = set(ir["nets"])
    group_of = {pin: gi for gi, g in enumerate(groups) for pin in g["pins"]}

    def evidence(gi, exclude_dev):
        """Truth nets a group points to, ignoring one device's own pins."""
        g = groups[gi]
        nets = {truth_net[p] for p in g["pins"] if p[0] != exclude_dev and p in truth_net}
        nets |= {t for t in g["labels"] if t in net_names}
        return nets

    def swap_wins(dev, a, b):
        ga, gb = group_of.get((dev, a)), group_of.get((dev, b))
        ta, tb = truth_net.get((dev, a)), truth_net.get((dev, b))
        if ga is None or gb is None or ta is None or tb is None or ta == tb or ga == gb:
            return False, 0
        ea, eb = evidence(ga, dev), evidence(gb, dev)
        same = (ta in ea) + (tb in eb)
        swapped = (tb in ea) + (ta in eb)
        return swapped > same, swapped
    return swap_wins


def swappable_relabel(ir: dict, groups: list[dict]) -> dict:
    """R/C/L ends drawn the other way round: pin -> the pin it stands for."""
    swap_wins = _swapper(ir, groups)
    relabel: dict[tuple, tuple] = {}
    for d in sorted(ir["devices"], key=lambda d: d["id"]):
        if d["type"] in SWAPPABLE:
            a, b = SWAPPABLE[d["type"]]
            if swap_wins(d["id"], a, b)[0]:
                relabel[(d["id"], a)], relabel[(d["id"], b)] = (d["id"], b), (d["id"], a)
    # A local vote can fail when a whole chain is reversed. When it does not
    # already explain the complete pin partition, search for an exact global
    # match with fixed device identities and only R/C/L ends interchangeable.
    # The bounded fallback keeps the previous conservative diagnostics when
    # the graph is too large, is genuinely different, or is too ambiguous.
    expected = Counter(frozenset(map(tuple, n['pins'])) for n in ir['nets'].values() if n['pins'])
    actual = Counter(frozenset(relabel.get(p, p) for p in g['pins']) for g in groups if g['pins'])
    if actual == expected:
        return relabel
    exact = _global_swappable_relabel(ir, groups)
    return exact if exact is not None else relabel


def _global_swappable_relabel(ir: dict, groups: list[dict]) -> dict | None:
    """Find an exact pin-partition match without swapping polarized pins.

    A drawn net may map to a truth net only if all of its known net-name
    labels agree. Search is bounded; lack of a proof never grants a pass.
    """
    types = {d['id']: d['type'] for d in ir['devices']}
    if sum(t in SWAPPABLE for t in types.values()) < 2:
        return None
    truth = nx.Graph()
    drawn = nx.Graph()

    def add_pin(graph, dev, pin, net_node):
        dn, pn = ('device', dev), ('pin', dev, pin)
        role = 'swappable-end' if pin in SWAPPABLE.get(types.get(dev), ()) else pin
        graph.add_node(dn, kind='device', device=dev)
        graph.add_node(pn, kind='pin', device=dev, role=role, pin=pin)
        graph.add_edge(dn, pn)
        graph.add_edge(pn, net_node)

    for name, net in ir['nets'].items():
        if not net['pins']:
            continue
        node = ('net', name)
        truth.add_node(node, kind='net', name=name)
        for dev, pin in net['pins']:
            add_pin(truth, dev, pin, node)
    for i, group in enumerate(groups):
        if not group['pins']:
            continue
        node = ('group', i)
        drawn.add_node(node, kind='net', labels=group['labels'] & set(ir['nets']))
        for dev, pin in group['pins']:
            add_pin(drawn, dev, pin, node)
    if len(truth) != len(drawn) or len(truth) > 300:
        return None

    def same(a, b):
        if a['kind'] != b['kind']:
            return False
        if a['kind'] == 'device':
            return a['device'] == b['device']
        if a['kind'] == 'pin':
            return a['device'] == b['device'] and a['role'] == b['role']
        return not a['labels'] or a['labels'] == {b['name']}

    class LimitReached(Exception):
        pass

    class BoundedMatcher(nx.algorithms.isomorphism.GraphMatcher):
        def syntactic_feasibility(self, node1, node2):
            self.steps += 1
            if self.steps > 10000:
                raise LimitReached
            return super().syntactic_feasibility(node1, node2)

    matcher = BoundedMatcher(drawn, truth, node_match=same)
    matcher.steps = 0
    try:
        if not matcher.is_isomorphic():
            return None
    except LimitReached:
        return None
    return {(dev, pin): (mapped[1], mapped[2])
            for node, mapped in matcher.mapping.items() if node[0] == 'pin'
            for _, dev, pin in [node] if (dev, pin) != (mapped[1], mapped[2])}


def missing_crossing_dots(ir: dict, crossings: dict, groups: list[dict]) -> list[dict]:
    """Two lines of one net crossing need a dot (item 2 decision 1; Yaohui question 5), even when the
    net is already joined elsewhere. crossings: geometry.plain_crossings(); the net of each line is
    read from the pins (and net-name labels) of its rebuilt piece (Codex re-review, finding 6)."""
    truth_net = {(dev, pin): net for net, n in ir["nets"].items() for dev, pin in n["pins"]}
    names = set(ir["nets"])

    relabel = swappable_relabel(ir, groups)        # the same pin reading as compare() uses

    def nets(wids):
        out = set()
        for g in groups:
            if g["wires"] & wids:
                pins = {relabel.get(p, p) for p in g["pins"]}
                out |= {truth_net[p] for p in pins if p in truth_net} | (g["labels"] & names)
        return out
    errors = []
    for p, (h, v) in sorted(crossings.items()):
        both = nets(h)
        # one net on both lines; lines of a shorted piece are already reported as a short
        if len(both) == 1 and both == nets(v):
            errors.append(_err("missing_junction", at=list(p), nets=sorted(both),
                               message=f"two lines of {sorted(both)} cross here without a junction dot"))
    return errors


def compare(ir: dict, groups: list[dict]) -> tuple[list[dict], dict]:
    """Return (errors, stats). groups come from geometry.rebuild()."""
    errors: list[dict] = []
    truth_net = {(dev, pin): net for net, n in ir["nets"].items() for dev, pin in n["pins"]}
    dtype = {d["id"]: d["type"] for d in ir["devices"]}
    net_names = set(ir["nets"])

    swap_wins = _swapper(ir, groups)
    # 1. canonicalise swappable devices; diagnose swapped pins on the others
    relabel = swappable_relabel(ir, groups)
    pins_by_dev = defaultdict(list)
    for dev, pin in truth_net:
        pins_by_dev[dev].append(pin)
    for dev in sorted(pins_by_dev):
        if dtype.get(dev) in SWAPPABLE:
            continue
        pins = sorted(pins_by_dev[dev])
        for i, a in enumerate(pins):
            for b in pins[i + 1:]:
                wins, score = swap_wins(dev, a, b)
                if wins and score == 2:
                    errors.append(_err("wrong_pin", instance=dev, pins=[a, b],
                                       expected={a: truth_net[(dev, a)], b: truth_net[(dev, b)]},
                                       actual={a: truth_net[(dev, b)], b: truth_net[(dev, a)]},
                                       message=f"{dev}: pins {a} and {b} look swapped"))

    rebuilt = []
    for g in groups:
        if not g["pins"] and not g["labels"]:
            continue
        rebuilt.append({"pins": {relabel.get(p, p) for p in g["pins"]}, "labels": set(g["labels"])})
    group_of = {p: gi for gi, g in enumerate(rebuilt) for p in g["pins"]}

    # 2. open: one truth net drawn as several pieces (or a pin not drawn at all)
    for net in sorted(ir["nets"]):
        members = {tuple(p) for p in ir["nets"][net]["pins"]}
        pieces = defaultdict(list)
        for p in sorted(members):
            pieces[group_of.get(p)].append(list(p))
        if len(pieces) > 1:
            errors.append(_err("open", net=net, actual=[v for _, v in sorted(pieces.items(), key=lambda kv: kv[1])],
                               message=f"net {net!r} is drawn as {len(pieces)} separate pieces"))

    # 3. short: one drawn piece joins several truth nets
    for g in rebuilt:
        nets = sorted({truth_net[p] for p in g["pins"] if p in truth_net})
        if len(nets) > 1:
            errors.append(_err("short", nets=nets, message=f"nets {nets} are connected in the drawing"))

    # 4. labels: a label naming a net must sit on that net; ports must be labelled
    for g in rebuilt:
        nets = {truth_net[p] for p in g["pins"] if p in truth_net}
        for text in sorted(g["labels"]):
            if text not in net_names:
                errors.append(_err("unknown_label", label=text, message=f"label {text!r} is not a net in the netlist"))
            elif nets and text not in nets:
                errors.append(_err("label_mismatch", label=text, actual=sorted(nets),
                                   message=f"label {text!r} is on net {sorted(nets)}"))
        named = sorted(t for t in g["labels"] if t in net_names)
        if len(named) > 1 and not nets:                 # with pins, `short`/`label_mismatch` say it
            errors.append(_err("label_conflict", labels=named,
                               message=f"labels {named} are on one drawn piece"))
    drawn_labels = {t for g in rebuilt for t in g["labels"]}
    # an external port whose every pin is a legal implied body needs no label: the body rule (B + M1)
    # already puts it on its rail, and placement draws nothing there. Same rule as the Layout gate
    # (agents/verify/extract.py); decision A, Zhaoting 2026-12-03 (Codex re-review round 4, finding 4)
    implied_only = {g["implied"] for g in groups if g.get("implied")
                    and {tuple(p) for p in ir["nets"].get(g["implied"], {}).get("pins", [])} <= g["pins"]}
    for port in ir["ports"]:
        if port not in drawn_labels and port in implied_only:
            continue
        if port not in drawn_labels:
            errors.append(_err("missing_port_label", net=port, message=f"external port {port!r} has no label"))
        elif not any(port in g["labels"] and any(truth_net.get(p) == port for p in g["pins"]) for g in rebuilt):
            # a port label on wiring that reaches no pin of its net connects nothing
            # (Codex review 2026-12-03, finding 6)
            errors.append(_err("port_not_connected", net=port,
                               message=f"external port {port!r} is on wiring that reaches no pin of {port!r}"))

    # 5. per-net exact match
    pinsets = [frozenset(g["pins"]) for g in rebuilt]
    matched = sum(
        1 for net, n in ir["nets"].items() if frozenset(tuple(p) for p in n["pins"]) in pinsets
    )
    total = len(ir["nets"])
    stats = {"nets_total": total, "nets_matched": matched, "net_match_rate": matched / total if total else None}
    return errors, stats
