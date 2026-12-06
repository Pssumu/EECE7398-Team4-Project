"""Compare rebuilt connectivity with the netlist truth (exact pin partition).

Pins of a device type in SWAPPABLE may be drawn either way round
(R/C/L ends); every other pin is compared by name (MOS D/S are NOT swappable).
"""
from __future__ import annotations

from collections import defaultdict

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
        if home is not None:
            home["pins"].add((dev_id, "b"))
    return errors


def compare(ir: dict, groups: list[dict]) -> tuple[list[dict], dict]:
    """Return (errors, stats). groups come from geometry.rebuild()."""
    errors: list[dict] = []
    truth_net = {(dev, pin): net for net, n in ir["nets"].items() for dev, pin in n["pins"]}
    dtype = {d["id"]: d["type"] for d in ir["devices"]}
    net_names = set(ir["nets"])

    group_of: dict[tuple, int] = {}
    for gi, g in enumerate(groups):
        for pin in g["pins"]:
            group_of[pin] = gi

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

    # 1. canonicalise swappable devices; diagnose swapped pins on the others
    relabel: dict[tuple, tuple] = {}
    for dev, t in sorted(dtype.items()):
        if t in SWAPPABLE:
            a, b = SWAPPABLE[t]
            if swap_wins(dev, a, b)[0]:
                relabel[(dev, a)], relabel[(dev, b)] = (dev, b), (dev, a)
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
    drawn_labels = {t for g in rebuilt for t in g["labels"]}
    for port in ir["ports"]:
        if port not in drawn_labels:
            errors.append(_err("missing_port_label", net=port, message=f"external port {port!r} has no label"))

    # 5. per-net exact match
    pinsets = [frozenset(g["pins"]) for g in rebuilt]
    matched = sum(
        1 for net, n in ir["nets"].items() if frozenset(tuple(p) for p in n["pins"]) in pinsets
    )
    total = len(ir["nets"])
    stats = {"nets_total": total, "nets_matched": matched, "net_match_rate": matched / total if total else None}
    return errors, stats
