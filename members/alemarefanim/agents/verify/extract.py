"""
Strict verification (proposal stage 6): the netlist read back from the drawing, matched pin by pin
against the original, with a hint for every difference on what to change and in which stage.

    rep = verify_drawing(netlist, layout)
    rep.ok                  # the drawing's netlist is the original's
    rep.mismatches          # [Mismatch(kind, nets, pins, where, stage, hint)]
    rep.drawn               # the netlist as drawn (a Netlist; nets named after the original where unambiguous)
    to_spice(rep.drawn)     # ... as SPICE text

What the drawing says, read the way a person reads a schematic (the wires' own net names are not
used, only geometry and the names written on the drawing):
  - a wire joins everything on it: its ends, any pin, port, name tag or other wire end lying on it,
    and any wire it runs along (a shared stretch);
  - two wires crossing at a point that is an end of neither are not joined (no junction dot);
  - a rail joins everything touching it, and things on one point touch (a name tag on a pin);
  - things with the same written name (port, name tag, rail) are one net, wherever they are;
  - a MOS body not drawn is implied (left out of the comparison).
Then every drawn net is matched to the original nets of its pins:
  short     one drawn net holds pins (or names) of two or more original nets
  open      one original net is drawn as two or more pieces (or a pin is joined to nothing)
  missing   a device is not drawn
Each mismatch names where it is and which stage should change: "placement" (stage 3 / L1:
parts or ports put on each other or on a wire), "routing" (stage 4: a wire run onto another net,
or no wire found) or "names" (L2: a name written on the wrong net).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

from agents.ir import SYMBOLS, Device, DeviceType, Layout, Netlist, pin_position

MOS = (DeviceType.NMOS, DeviceType.PMOS)


@dataclass
class Mismatch:
    kind: str                       # short | open | missing
    nets: list[str]                 # original nets involved
    pins: list[str]                 # device.pin involved
    where: tuple | None             # a grid point
    stage: str                      # placement | routing | names
    hint: str

    def text(self) -> str:
        at = f" at {self.where}" if self.where else ""
        return f"{self.kind} ({', '.join(self.nets)}){at}: {self.hint} [{self.stage}]"


@dataclass
class DrawingReport:
    ok: bool
    mismatches: list[Mismatch] = field(default_factory=list)
    drawn: Netlist | None = None
    nets_drawn: int = 0
    nets_original: int = 0

    def counts(self) -> dict:
        out = {"short": 0, "open": 0, "missing": 0}
        for m in self.mismatches:
            out[m.kind] += 1
        return out


def _on(p, a, b) -> bool:
    (x, y), (x0, y0), (x1, y1) = p, a, b
    if x0 == x1:
        return x == x0 and min(y0, y1) <= y <= max(y0, y1)
    if y0 == y1:
        return y == y0 and min(x0, x1) <= x <= max(x0, x1)
    return False


class _UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[ra] = rb


def _shown_pins(n: Netlist, layout: Layout):
    pl = {q.device: q for q in layout.placements}
    for d in n.devices:
        if d.id not in pl or d.type not in SYMBOLS:
            continue
        for pin, net in d.pins.items():
            if pin not in SYMBOLS[d.type].pins:
                continue
            if d.type in MOS and pin == "B" and not pl[d.id].show_body:
                continue
            yield d, pin, net, pin_position(pl[d.id], d.type, pin)


def verify_drawing(n: Netlist, layout: Layout) -> DrawingReport:
    segs = []                                           # (id, declared net, a, b)
    for k, w in enumerate(layout.wires):
        for j, (a, b) in enumerate(zip(w.points, w.points[1:])):
            if a != b:
                segs.append((("w", k, j), w.net, a, b))
    for k, r in enumerate(layout.rails):
        segs.append((("r", k), r.net, (r.x_min, r.y), (r.x_max, r.y)))
    pins = list(_shown_pins(n, layout))
    names = [(("port", k), q.net, (q.x, q.y)) for k, q in enumerate(layout.ports)] + \
            [(("label", k), q.net, (q.x, q.y)) for k, q in enumerate(layout.labels)]
    uf = _UF()
    # buckets by row and column, so each segment only meets the points on its line
    by_x, by_y = {}, {}

    def add_point(key, p):
        by_x.setdefault(p[0], []).append((key, p))
        by_y.setdefault(p[1], []).append((key, p))
    for d, pin, net, p in pins:
        add_point(("pin", d.id, pin), p)
    for key, net, p in names:
        add_point(key, p)
    for sid, net, a, b in segs:
        add_point(sid, a)
        add_point(sid, b)
    at_point: dict = {}                                 # things on one point touch: a tag on a pin, two pins
    for d, pin, net, p in pins:
        at_point.setdefault(p, []).append(("pin", d.id, pin))
    for key, net, p in names:
        at_point.setdefault(p, []).append(key)
    for keys in at_point.values():
        for key in keys[1:]:
            uf.join(key, keys[0])
    for sid, net, a, b in segs:
        line = by_x.get(a[0], []) if a[0] == b[0] else by_y.get(a[1], [])
        for key, p in line:
            if _on(p, a, b):
                uf.join(sid, key)
    # written names: the same name is one net
    named = {}
    for key, net, p in names:
        named.setdefault(net, []).append(key)
    for sid, net, a, b in segs:
        if sid[0] == "r":
            named.setdefault(net, []).append(sid)
    for keys in named.values():
        for key in keys[1:]:
            uf.join(key, keys[0])
    for d, pin, net, p in pins:
        uf.find(("pin", d.id, pin))
    # drawn nets
    groups: dict = {}
    for d, pin, net, p in pins:
        groups.setdefault(uf.find(("pin", d.id, pin)), {"pins": [], "names": set()})["pins"].append((d, pin, net, p))
    for net, keys in named.items():
        for key in keys:
            groups.setdefault(uf.find(key), {"pins": [], "names": set()})["names"].add(net)
    seg_net = {sid: (net, a, b) for sid, net, a, b in segs}
    seg_of_group: dict = {}
    for sid in seg_net:
        seg_of_group.setdefault(uf.find(sid), []).append(sid)
    mismatches: list[Mismatch] = []
    # missing devices
    drawn_ids = {q.device for q in layout.placements}
    for d in n.devices:
        if d.id not in drawn_ids and d.type in SYMBOLS:
            mismatches.append(Mismatch("missing", sorted(set(d.pins.values())), [d.id], None, "placement",
                                       f"{d.id} is not drawn"))
    # shorts
    pin_at: dict = {}
    for d, pin, net, p in pins:
        pin_at.setdefault(p, []).append((d.id, pin, net))
    for root, g in groups.items():
        orig = {net for _, _, net, _ in g["pins"]} | g["names"]
        if len(orig) < 2:
            continue
        mismatches.append(_explain_short(sorted(orig), g, seg_of_group.get(root, []), seg_net, pin_at, layout))
    # opens
    pieces: dict[str, set] = {}
    for root, g in groups.items():
        for _, _, net, _ in g["pins"]:
            pieces.setdefault(net, set()).add(root)
    for net, roots in pieces.items():
        if len(roots) < 2:
            continue
        parts = [[(d, pin, p) for d, pin, m, p in groups[r]["pins"] if m == net] for r in roots]
        parts = [x for x in parts if x]
        if len(parts) < 2:
            continue
        mismatches.append(_explain_open(net, parts, layout, seg_of_group, seg_net, uf))
    # the drawn netlist
    name_of = {}
    for k, (root, g) in enumerate(sorted(groups.items(), key=lambda kv: str(kv[0]))):
        orig = {net for _, _, net, _ in g["pins"]} | g["names"]
        own = sorted(orig)
        if len(own) == 1 and sum(own[0] in ({m for _, _, m, _ in h["pins"]} | h["names"]) for h in groups.values()) == 1:
            name_of[root] = own[0]
        else:
            name_of[root] = "drawn_" + "_".join(own) if own else f"drawn_{k}"
    devices = []
    for d in n.devices:
        if d.id not in drawn_ids:
            continue
        new = {}
        for pin, net in d.pins.items():
            key = ("pin", d.id, pin)
            new[pin] = name_of[uf.find(key)] if key in uf.p and uf.find(key) in name_of else net
        devices.append(Device(d.id, d.type, new))
    drawn = Netlist(n.name + "_drawn", devices, list(n.ports), list(n.supply_nets), list(n.ground_nets))
    return DrawingReport(not mismatches, mismatches, drawn, len(groups), len({net for d in n.devices for net in d.pins.values()}))


def _explain_short(nets, g, sids, seg_net, pin_at, layout) -> Mismatch:
    pins = sorted(f"{d.id}.{pin}" for d, pin, _, _ in g["pins"])
    # 1. two pins of different nets on one point: the parts were put on each other
    for p, here in pin_at.items():
        if len({m for _, _, m in here}) > 1 and set(m for _, _, m in here) <= set(nets):
            who = ", ".join(f"{d}.{pin} ({m})" for d, pin, m in here)
            return Mismatch("short", nets, pins, p, "placement",
                            f"pins of different nets on one point: {who}; move one of the parts")
    # 2. a port or name tag on another net's pin or wire
    for k, q in enumerate([*layout.ports, *layout.labels]):
        for sid in sids:
            m, a, b = seg_net[sid]
            if m != q.net and m in nets and q.net in nets and _on((q.x, q.y), a, b):
                kind = "port" if k < len(layout.ports) else "name tag"
                return Mismatch("short", nets, pins, (q.x, q.y), "placement",
                                f"the {kind} {q.net} sits on a wire of {m}; move the {kind}")
        for p, here in pin_at.items():
            if p == (q.x, q.y) and any(m != q.net for _, _, m in here):
                return Mismatch("short", nets, pins, p, "placement",
                                f"the {q.net} {'port' if k < len(layout.ports) else 'name tag'} sits on the pin "
                                f"{here[0][0]}.{here[0][1]} of {here[0][2]}; move it")
    # 3. a wire run onto another net's pin, or along / onto another net's wire
    for sid in sids:
        m, a, b = seg_net[sid]
        for p, here in pin_at.items():
            if _on(p, a, b) and any(o != m for _, _, o in here) and m in nets:
                d, pin, o = next(x for x in here if x[2] != m)
                return Mismatch("short", nets, pins, p, "routing",
                                f"a wire of {m} runs over the pin {d}.{pin} of {o}; re-route it, or move {d} "
                                f"so the path is free")
    for s, t in combinations(sids, 2):
        (m1, a, b), (m2, c, d) = seg_net[s], seg_net[t]
        if m1 != m2:
            for p in (a, b, c, d):
                if (_on(p, c, d) if p in (a, b) else _on(p, a, b)):
                    return Mismatch("short", nets, pins, p, "routing",
                                    f"wires of {m1} and {m2} touch here; re-route one, or move the parts or ports "
                                    f"so their paths separate")
    return Mismatch("short", nets, pins, None, "names", f"nets {', '.join(nets)} carry one written name")


def _explain_open(net, parts, layout, seg_of_group, seg_net, uf) -> Mismatch:
    pins = sorted(f"{d.id}.{pin}" for part in parts for d, pin, _ in part)
    small = min(parts, key=len)
    rest = [x for part in parts if part is not small for x in part]
    a, b = min(((p, q) for _, _, p in small for _, _, q in rest), key=lambda pq: abs(pq[0][0] - pq[1][0]) + abs(pq[0][1] - pq[1][1]))
    cut = ", ".join(f"{d.id}.{pin}" for d, pin, _ in small)
    alone = all(uf.find(("pin", d.id, pin)) not in seg_of_group for d, pin, _ in small)
    if alone:
        return Mismatch("open", [net], pins, a, "routing",
                        f"{cut} is joined to nothing; the router found no path to {net} near {b} "
                        f"(boxed in: move the part or what is in the way)")
    return Mismatch("open", [net], pins, a, "routing",
                    f"{net} is drawn in {len(parts)} pieces: {cut} is cut off from the rest (nearest at {b}); "
                    f"join them (a wire, or one name on both pieces)")


def to_spice(n: Netlist) -> str:
    """The drawn netlist as SPICE text (pin order as agents/spice.py reads it)."""
    order = {"nmos": ("D", "G", "S", "B"), "pmos": ("D", "G", "S", "B"), "npn": ("C", "B", "E"),
             "pnp": ("C", "B", "E"), "diode": ("A", "K")}
    lines = [f"* {n.name}: netlist read back from the drawing (agents/verify/extract.py)"]
    for d in n.devices:
        pins = order.get(d.type.value) or tuple(d.pins)
        nets = [d.pins.get(p, "?") for p in pins if p in d.pins]
        model = {"nmos": " nmos4", "pmos": " pmos4"}.get(d.type.value, "")
        lines.append(f"{d.id} {' '.join(nets)}{model}")
    return "\n".join(lines + [".end"]) + "\n"
