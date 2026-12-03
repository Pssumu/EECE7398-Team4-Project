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
  - a MOS body not drawn is implied on its default rail (rule B + M1, below).

2026-12-03, members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md (item 2 decisions 1-2, item 1 update
points 6 and 8); the drawing rules now match the shared geometry convention:
  - T junction: a pin or a wire end on the MIDDLE of another wire or rail joins it only where a
    junction dot is drawn. The dots come from the one shared function (agents/junctions.py), as
    for the router and the renderer. Without a dot nothing is joined there; if the two sides are
    different nets it is still reported, as a short at that point ("T without a dot"), so the
    gates stay as strict as before. A port or name tag may sit on the middle of a wire (no dot
    needed), and collinear wires that run along each other stay joined (overlap is reported by
    the final acceptance check, not here);
  - ports and name tags must touch a wire, a rail or a visible pin: a name floating in empty
    space is an "open" (a name alone no longer connects), and every external port of the
    netlist must be written somewhere (port, name tag or rail) unless all its pins are hidden
    bodies ("missing");
  - MOS body (B + M1): a body not drawn is put back on its default rail, NMOS -> the one ground
    net, PMOS -> the one supply net, taken from Netlist.ground_nets / supply_nets (the parser's
    role hints through the adapter, not names). If the netlist's B is on another net, or there
    is more than one ground (supply) net, the body had to be drawn: an "open" for that pin.
    Bodies are compared like every other pin (agents/verify/match.py now uses bulk=True).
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
            out[m.kind] = out.get(m.kind, 0) + 1
        return out


def _on(p, a, b) -> bool:
    (x, y), (x0, y0), (x1, y1) = p, a, b
    if x0 == x1:
        return x == x0 and min(y0, y1) <= y <= max(y0, y1)
    if y0 == y1:
        return y == y0 and min(x0, x1) <= x <= max(x0, x1)
    return False


def _collinear(s, t) -> bool:
    """Two axis-parallel segments on one line (a shared stretch is one wire)."""
    (a, b), (c, d) = s, t
    if a[0] == b[0] == c[0] == d[0]:
        return True
    return a[1] == b[1] == c[1] == d[1]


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


def _default_rails(n: Netlist) -> dict[DeviceType, list[str]]:
    ground = sorted(set(n.ground_nets))
    supply = sorted(set(n.supply_nets) - set(ground))
    return {DeviceType.NMOS: ground, DeviceType.PMOS: supply}


def hidden_bodies(n: Netlist, layout: Layout) -> dict[str, tuple[str | None, str]]:
    """Rule B + M1 for every MOS whose body is not drawn: device -> (implied net or None, why not).
    The implied net is the default rail; None means the body had to be drawn."""
    pl = {q.device: q for q in layout.placements}
    rails = _default_rails(n)
    out = {}
    for d in n.devices:
        if d.type not in MOS or "B" not in d.pins or d.id not in pl or pl[d.id].show_body:
            continue
        nets, kind = rails[d.type], ("ground" if d.type is DeviceType.NMOS else "supply")
        if len(nets) != 1:
            out[d.id] = (None, f"{d.id}: body not drawn, but the circuit has {len(nets)} {kind} nets "
                               f"{nets}; draw every {d.type.value.upper()} body (rule M1)")
        elif d.pins["B"] != nets[0]:
            out[d.id] = (None, f"{d.id}: body not drawn, but it is on {d.pins['B']}, not the default "
                               f"{kind} rail {nets[0]}; draw it (rule B)")
        else:
            out[d.id] = (nets[0], "")
    return out


def verify_drawing(n: Netlist, layout: Layout, dots=None) -> DrawingReport:
    """dots: the junction dots of the drawing; None = the shared rule (agents/junctions.py)."""
    if dots is None:
        from agents.junctions import junctions
        dots = junctions(n, layout)
    dots = {tuple(p) for p in dots}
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
    for keys in at_point.values():
        for key in keys[1:]:
            uf.join(key, keys[0])
    pin_net = {("pin", d.id, pin): net for d, pin, net, _ in pins}
    # Arms at each point (as in agents/junctions.py): a segment passing through gives 2, a segment
    # ending there 1, a pin 1. With a dot or at most 2 arms everything there joins. Otherwise only
    # opposite arms join (a straight wire stays one wire, split there or not), so the result does not
    # depend on how wires are cut (item 2; Codex review 2026-12-03, finding 7).
    arms_at: dict = {}
    for sid, net, a, b in segs:
        line = by_x.get(a[0], []) if a[0] == b[0] else by_y.get(a[1], [])
        pts = {p for _, p in line if _on(p, a, b)} | {p for p in dots if _on(p, a, b)}
        d = ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
        for p in pts:
            if p != a:
                arms_at.setdefault(p, []).append(((-d[0], -d[1]), sid))
            if p != b:
                arms_at.setdefault(p, []).append((d, sid))
    for dv, pin, net, p in pins:
        arms_at.setdefault(p, []).append((None, ("pin", dv.id, pin)))
    names_at: dict = {}
    for key, net, p in names:
        names_at.setdefault(p, []).append(key)
    # one Wire is one stroke: its own consecutive segments (a corner, a bend) are joined
    for k, w in enumerate(layout.wires):
        own = [sid for sid, *_ in segs if sid[0] == "w" and sid[1] == k]
        for sid in own[1:]:
            uf.join(sid, own[0])
    undotted = []                                       # (point, thing, thing): touching without a dot
    bad_names = []                                      # (point, name key): a port or tag on an undotted crossing
    for p, arms in arms_at.items():
        dirs = {dv for dv, _ in arms if dv is not None}
        n_pins = sum(dv is None for dv, _ in arms)
        if p in dots or len(dirs) + n_pins <= 2:
            for _, key in arms[1:]:
                uf.join(key, arms[0][1])
            for key in names_at.get(p, []):
                uf.join(key, arms[0][1])
            continue
        by_dir: dict = {}
        for dv, key in arms:
            if dv is not None:
                by_dir.setdefault(dv, []).append(key)
        for dv, keys in by_dir.items():
            for key in keys[1:]:
                uf.join(key, keys[0])               # collinear pieces going the same way
            if (-dv[0], -dv[1]) in by_dir:
                uf.join(keys[0], by_dir[(-dv[0], -dv[1])][0])
        # the rest (the branch of a T, a pin, a wire end) is one branch: joined together, but not to
        # the straight line, and reported below as a T without a dot
        branch = [key for dv, key in arms if dv is None or (-dv[0], -dv[1]) not in by_dir]
        for key in branch[1:]:
            uf.join(key, branch[0])
        # a pin on the middle of one straight line touches it (a short if the nets differ, as before);
        # this does not depend on how the wires are cut
        lines = {frozenset((dv, (-dv[0], -dv[1]))) for dv in by_dir if (-dv[0], -dv[1]) in by_dir}
        if n_pins and len(lines) == 1:
            dv = next(iter(next(iter(lines))))
            uf.join(branch[0], by_dir[dv][0])
            # ... but a pin of another net there is still reported (as a T without a dot), even when
            # that wire reaches no pin of its own net yet (Codex re-review 2026-12-03, finding 5)
            # every segment of the line on both sides is checked, so the side chosen or a split or an
            # overlap there cannot hide another net (Codex re-review round 3, finding 4)
            for dvp, key in arms:
                if dvp is None:
                    for side in next(iter(lines)):
                        undotted += [(p, key, seg) for seg in by_dir[side]]
        bad_names += [(p, key) for key in names_at.get(p, [])]
        crossing = n_pins == 0 and len(dirs) == 4
        if crossing:
            continue                                # a plain crossing: two wires, not joined
        reps = {}
        for _, key in arms:
            reps.setdefault(uf.find(key), key)
        reps = list(reps.values())
        for i, k1 in enumerate(reps):
            for k2 in reps[i + 1:]:
                undotted.append((p, k1, k2))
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
    # names must touch the drawing: a port or name tag in empty space connects nothing
    for kind, items in (("port", layout.ports), ("label", layout.labels)):
        for k, q in enumerate(items):
            p = (q.x, q.y)
            touches = any(pp == p for _, _, _, pp in pins) or any(_on(p, a, b) for _, _, a, b in segs)
            if not touches:
                word = "port" if kind == "port" else "name tag"
                mismatches.append(Mismatch("open", [q.net], [], p, "placement",
                                           f"the {word} {q.net} touches no wire, rail or pin; move it onto its net"))
    hidden = hidden_bodies(n, layout)
    written = {q.net for q in [*layout.ports, *layout.labels]} | {r.net for r in layout.rails}
    shown_nets = {net for _, _, net, _ in pins}
    for net in n.ports:
        if net not in written and net in shown_nets:
            mismatches.append(Mismatch("missing", [net], [], None, "placement",
                                       f"the external port {net} is not written anywhere (no port, name tag or rail)"))
    # MOS bodies not drawn: implied on the default rail, or an error (rule B + M1)
    for dev, (implied, why) in sorted(hidden.items()):
        if implied is None:
            mismatches.append(Mismatch("open", [n.device(dev).pins["B"]], [f"{dev}.B"], None, "placement", why))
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
    # a T without a dot between different nets: not joined, but the drawing reads as touching.
    # One report per pair of nets, and none when the pair is already a short above (the gates
    # compare short counts, so one defect must not count several times)
    shorted = [set(m.nets) for m in mismatches if m.kind == "short"]
    seen_t = set()
    net_of = {**pin_net, **{sid: v[0] for sid, v in seg_net.items()}}
    for p, k1, k2 in undotted:
        if k2[0] == "pin" and k1[0] != "pin":
            k1, k2 = k2, k1
        own, other = net_of.get(k2), net_of.get(k1)
        pair = frozenset((own, other))
        if other is None or own is None or other == own or pair in seen_t or any(pair <= x for x in shorted):
            continue
        seen_t.add(pair)
        what = f"the pin {k1[1]}.{k1[2]}" if k1[0] == "pin" else "a wire"
        mismatches.append(Mismatch("short", sorted(pair), [f"{k1[1]}.{k1[2]}"] if k1[0] == "pin" else [],
                                   p, "routing",
                                   f"{what} of {other} meets a wire of {own} without a junction dot "
                                   f"(a T without a dot is ambiguous); re-route so they do not touch"))
    for p, key in bad_names:
        if any(m.where == p for m in mismatches):
            continue                                    # already reported there (a short, say)
        q = (layout.ports if key[0] == "port" else layout.labels)[key[1]]
        word = "port" if key[0] == "port" else "name tag"
        mismatches.append(Mismatch("open", [q.net], [], p, "placement",
                                   f"the {word} {q.net} sits where wires meet without a junction dot; "
                                   f"move it onto one wire"))
    # ... and reach a pin of their net: a port on a wire that touches no device connects nothing
    # (Codex review 2026-12-03, finding 6). A rail net reached only by hidden bodies is fine.
    # exempt only a net whose every pin is a legal implied body: with any shown pin, the name must
    # reach one (Codex re-review round 3, finding 3)
    implied_nets = set()
    for net in {v[0] for v in hidden.values() if v[0]}:
        on = [(d, pin) for d in n.devices if d.id in drawn_ids for pin, m in d.pins.items() if m == net]
        if all(pin == "B" and hidden.get(d.id, (None,))[0] == net for d, pin in on):
            implied_nets.add(net)
    for kind, items in (("port", layout.ports), ("label", layout.labels)):
        for k, q in enumerate(items):
            p = (q.x, q.y)
            g = groups.get(uf.find((kind, k)))
            reached = g is not None and any(m == q.net for _, _, m, _ in g["pins"])
            touches = any(pp == p for _, _, _, pp in pins) or any(_on(p, a, b) for _, _, a, b in segs)
            if touches and not reached and q.net not in implied_nets and \
                    not any(m.where == p for m in mismatches):
                word = "port" if kind == "port" else "name tag"
                mismatches.append(Mismatch("open", [q.net], [], p, "routing",
                                           f"the {word} {q.net} is on wiring that reaches no pin of {q.net}"))
    # ... and so must every named rail: a rail is a written name too, so a rail that reaches no pin of
    # its net writes the external port on nothing (Codex re-review 2026-12-03, finding 4)
    for k, r in enumerate(layout.rails):
        p = (r.x_min, r.y)
        g = groups.get(uf.find(("r", k)))
        reached = g is not None and any(m == r.net for _, _, m, _ in g["pins"])
        if not reached and r.net not in implied_nets and \
                not any(m.where == p or (m.kind == "open" and r.net in m.nets and not m.pins) for m in mismatches):
            mismatches.append(Mismatch("open", [r.net], [], p, "routing",
                                       f"the rail {r.net} reaches no pin of {r.net}; connect it or remove it"))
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
    by_name = {}
    for root, g in groups.items():
        for nm in g["names"]:
            by_name.setdefault(nm, root)
    for d in n.devices:
        if d.id not in drawn_ids:
            continue
        new = {}
        for pin, net in d.pins.items():
            key = ("pin", d.id, pin)
            if d.id in hidden and pin == "B":
                implied = hidden[d.id][0]
                if implied is None:
                    new[pin] = f"drawn_hidden_body_{d.id}"          # had to be drawn: matches nothing
                else:
                    root = by_name.get(implied)
                    new[pin] = name_of[root] if root in name_of else implied
                continue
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
