"""
Analog Canvas gallery project -> agents.ir Netlist + Layout.

    from agents.eval.gallery_adapter import load_gallery
    netlist, layout, report = load_gallery("datasets/gallery-download/entries/ag-9.json")

Connectivity follows the site's own rules (cascode-ai/analog-canvas @ 5ac8f45):
  - project-protocol/src/source-connectivity.ts (materializeSourceConnectivity): the saved file keeps
    each Net as one anchor ("nets": [{id, at}]); membership is derived by joining endpoints along
    every Route (start <-> its final endpoint; bends are geometry only), every "unrouted" link
    (drawn nowhere, e.g. a 3-terminal MOS's hidden bulk) and every "contacts" group (pins touching);
  - derived/src/logical-net.ts: separate pieces are one net when they carry the same name claim
    (net label / power marker, same scope) or the same Cell-pin name; names fold to trim+lower case;
  - project-protocol/src/compact-project-file.ts: defaults.instancesByType fills shared fields.
Pin names follow the device definitions' pinOrder: R/C/L "1","2" -> P,N; current source "+","-"
-> P,N (printed "I + -", i.e. SPICE n+ n-).

Geometry: coordinates are pixels on a 10 px grid -> grid units. The gallery orients an instance as
mirror(rotate(local)) with clockwise rotation; ours is rotate(mirror(local)). So gallery (r, H) is
ours (-r, H), (r, V) is ours (-r, V), and "both" is a 180 degree turn. agents/ir.py SYMBOLS use the
gallery's own pin positions, so pins land where the gallery draws them; `report` counts the
geometry checks (touching pins must coincide, wires must be horizontal/vertical).
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from agents.ir import (Device, DeviceType, Layout, Mirror, NetLabel, Netlist, Placement,
                       PortPlacement, PortStyle, Rail, Side, Wire, pin_position)

DEVICE_TYPES = {
    "nmos": DeviceType.NMOS, "pmos": DeviceType.PMOS, "npn": DeviceType.NPN, "pnp": DeviceType.PNP,
    "resistor": DeviceType.RESISTOR, "capacitor": DeviceType.CAPACITOR, "inductor": DeviceType.INDUCTOR,
    "diode": DeviceType.DIODE, "current-source": DeviceType.ISOURCE, "voltage-source": DeviceType.VSOURCE,
    "battery": DeviceType.VSOURCE,
}
PIN_ALIASES = {"1": "P", "2": "N", "+": "P", "-": "N"}
DEVICE_PINS = {   # gallery pin names per device type (definition pinOrder)
    DeviceType.NMOS: ("D", "G", "S", "B"), DeviceType.PMOS: ("D", "G", "S", "B"),
    DeviceType.NPN: ("C", "B", "E"), DeviceType.PNP: ("C", "B", "E"),
    DeviceType.RESISTOR: ("1", "2"), DeviceType.CAPACITOR: ("1", "2"), DeviceType.INDUCTOR: ("1", "2"),
    DeviceType.DIODE: ("A", "K"), DeviceType.ISOURCE: ("+", "-"), DeviceType.VSOURCE: ("+", "-"),
}
# Net markers: pin offsets in grid units (razavi-catalog.generated.ts)
MARKER_PINS = {"ground": {"0": (0, -1)}, "vdd-port": {"P": (0, 2)}, "port": {"P": (0, 0)},
               "port-filled": {"P": (0, 0)}}
GRID_PX = 10


class _Union:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def add(self, k: str) -> str:
        self.parent.setdefault(k, k)
        return k

    def find(self, k: str) -> str:
        self.add(k)
        while self.parent[k] != k:
            self.parent[k] = self.parent[self.parent[k]]
            k = self.parent[k]
        return k

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _key(endpoint: dict) -> str:
    if "terminal" in endpoint:
        inst, pin = endpoint["terminal"]
        return f"t:{inst}:{pin}"
    return f"j:{endpoint['junction']}"


def _final_endpoint(route: dict) -> dict:
    if "end" in route:
        return route["end"]
    last = route["legs"][-1]
    if "terminal" not in last and "junction" not in last:
        raise ValueError(f"route {route['id']}: final leg does not end at a terminal or junction")
    return last


def load_project(path: str | Path) -> tuple[str, dict]:
    """(gallery id, expanded project) from a gallery-download entry file."""
    entry = json.loads(Path(path).read_text(encoding="utf-8"))
    project = json.loads(entry["projectText"])
    shared = project.get("defaults", {}).get("instancesByType", {})
    for doc in project["documents"]:
        doc["instances"] = [{**shared.get(i["type"], {}), **i} for i in doc["instances"]]
    return entry["entry"]["id"], project


def _orientation(inst: dict) -> tuple[int, Mirror]:
    """Gallery mirror(rotate(p)) -> ours rotate(mirror(p))."""
    rot, mirror = int(inst.get("rotation") or 0) % 360, inst.get("mirror") or "none"
    if mirror == "both":
        return (rot + 180) % 360, Mirror.NONE
    if mirror == "none":
        return rot, Mirror.NONE
    return (-rot) % 360, Mirror.HORIZONTAL if mirror == "horizontal" else Mirror.VERTICAL


def _marker_pin(inst: dict, pin: str) -> tuple[int, int]:
    rot, mirror = _orientation(inst)
    dx, dy = MARKER_PINS[inst["type"]][pin]
    if mirror is Mirror.HORIZONTAL:
        dx = -dx
    elif mirror is Mirror.VERTICAL:
        dy = -dy
    for _ in range(rot // 90):
        dx, dy = -dy, dx
    x, y = inst["coordinate"]
    return x // GRID_PX + dx, y // GRID_PX + dy


def load_gallery(path: str | Path) -> tuple[Netlist, Layout, dict]:
    cid, project = load_project(path)
    if len(project["documents"]) != 1:
        raise ValueError(f"{cid}: {len(project['documents'])} sheets; only single-sheet projects are supported")
    doc = project["documents"][0]
    if doc["presentation"].get("grid", GRID_PX) != GRID_PX:
        raise ValueError(f"{cid}: grid {doc['presentation']['grid']} px, expected {GRID_PX}")
    instances = {i["id"]: i for i in doc["instances"]}

    # ---- base nets: endpoints joined along routes, unrouted links and contacts
    uf = _Union()
    for route in doc["routes"]:
        uf.union(_key(route["start"]), _key(_final_endpoint(route)))
    for link in doc["connections"].get("unrouted", []) + doc["connections"].get("contacts", []):
        for e in link[1:]:
            uf.union(_key(link[0]), _key(e))
    anchor = {n["id"]: uf.find(_key(n["at"])) for n in doc["nets"] if n.get("at")}

    # ---- logical nets: same name claim (scope) or same Cell-pin name joins pieces
    names_of: dict[str, list[tuple[str, str]]] = defaultdict(list)   # piece -> [(evidence id, name)]
    power: dict[str, set[str]] = defaultdict(set)
    by_name: dict[str, list[str]] = defaultdict(list)
    for ev in doc.get("connectivityEvidence", []):
        if ev["kind"] != "name-claim" or ev["netId"] not in anchor:
            continue
        piece = anchor[ev["netId"]]
        names_of[piece].append((ev["id"], ev["name"].strip()))
        by_name[f"{ev['scope']}\0{ev['name'].strip().lower()}"].append(piece)
        if ev.get("powerDomain"):
            power[piece].add(ev["powerDomain"])
    # A Cell pin shares the name space of the claims: scope "global" when it stands on a supply
    # marker or a global claim of its name is on its net, else "local"; pins of one name are one
    # net whatever their scope (logical-net.ts, byScopedName / byFormalName).
    global_names = defaultdict(set)
    for ev in doc.get("connectivityEvidence", []):
        if ev["kind"] == "name-claim" and ev["scope"] == "global" and ev["netId"] in anchor:
            global_names[ev["netId"]].add(ev["name"].strip().lower())
    formal = [t for t in doc["netlist"]["terminals"] if t["netId"] in anchor]
    by_formal: dict[str, list[str]] = defaultdict(list)
    for t in formal:
        name = t["name"].strip().lower()
        on_supply = any(instances.get(i, {}).get("type") == "vdd-port" for i in t["interfaceInstanceIds"])
        scope = "global" if on_supply or name in global_names[t["netId"]] else "local"
        by_name[f"{scope}\0{name}"].append(anchor[t["netId"]])
        by_formal[name].append(anchor[t["netId"]])
        if on_supply:
            power[anchor[t["netId"]]].add("vdd")
    for pieces in [*by_name.values(), *by_formal.values()]:
        for p in pieces[1:]:
            uf.union(pieces[0], p)

    # A MOS body with no binding takes the Cell default (mosBulkDefaults), else the conventional
    # supply: VDD for PMOS, ground for NMOS (netlist/src/implicit-mos-supplies.ts).
    defaults = doc.get("mosBulkDefaults", {})
    for inst in doc["instances"]:
        if inst["type"] in ("nmos", "pmos") and f"t:{inst['id']}:B" not in uf.parent:
            net_id = defaults.get("nmosNetId" if inst["type"] == "nmos" else "pmosNetId")
            domain = "ground" if inst["type"] == "nmos" else "vdd"
            target = anchor.get(net_id) or next(
                (p for p, d in power.items() if domain in d), None) or f"default-supply:{domain}"
            if target.startswith("default-supply:"):
                power[uf.add(target)].add(domain)
                names_of[target].append(("~default", "0" if domain == "ground" else "VDD"))
            uf.union(f"t:{inst['id']}:B", target)

    # ---- one name per logical net
    groups: dict[str, dict] = {}
    def group(piece: str) -> dict:
        return groups.setdefault(uf.find(piece), {"claims": [], "formal": [], "power": set()})
    for piece, claims in names_of.items():
        group(piece)["claims"] += claims
    for t in formal:
        group(anchor[t["netId"]])["formal"].append(t["name"].strip())
    for piece, domains in power.items():
        group(piece)["power"] |= domains
    used: set[str] = set()
    net_name: dict[str, str] = {}
    for root, g in sorted(groups.items()):
        name = sorted(g["claims"])[0][1] if g["claims"] else (
            g["formal"][0] if len({f.lower() for f in g["formal"]}) == 1 else None)
        if name and name.lower() not in used:
            net_name[root] = name
            used.add(name.lower())
    counter = 0
    def name_of(key: str) -> str:
        nonlocal counter
        root = uf.find(key)
        if root not in net_name:
            counter += 1
            while f"N{counter}".lower() in used:
                counter += 1
            net_name[root] = f"N{counter}"
            used.add(net_name[root].lower())
        return net_name[root]

    # ---- devices
    # A body pin is drawn when a wire or a touching pin reaches it; an "unrouted" link is not drawn.
    drawn = {_key(e) for r in doc["routes"] for e in (r["start"], _final_endpoint(r))} | \
            {_key(e) for c in doc["connections"].get("contacts", []) for e in c}
    devices, placements, report = [], [], Counter()
    ids = Counter(i.get("name") for i in doc["instances"] if i["type"] in DEVICE_TYPES)
    for inst in doc["instances"]:
        dtype = DEVICE_TYPES.get(inst["type"])
        if dtype is None:
            if inst["type"] not in MARKER_PINS:
                raise ValueError(f"{cid}: unsupported instance type {inst['type']!r}")
            continue
        dev_id = inst.get("name") if inst.get("name") and ids[inst.get("name")] == 1 else inst["id"]
        pins = {}
        for pin in DEVICE_PINS[dtype]:
            key = f"t:{inst['id']}:{pin}"
            if key not in uf.parent:
                report["unconnected pins"] += 1
            pins[PIN_ALIASES.get(pin, pin)] = name_of(key)
        devices.append(Device(dev_id, dtype, pins, dict(inst.get("parameters", {}))))
        rot, mirror = _orientation(inst)
        x, y = inst["coordinate"]
        body = None
        if dtype in (DeviceType.NMOS, DeviceType.PMOS):
            body = inst.get("variant") != "textbook-3terminal" or f"t:{inst['id']}:B" in drawn
        placements.append(Placement(dev_id, x // GRID_PX, y // GRID_PX, rot, mirror, show_body=body))

    # The gallery tags every rail label "vdd", VSS rails included: a ground name decides.
    ground_names = {"0", "gnd", "gnd!", "vss", "vss!", "agnd", "dgnd", "avss"}
    ground = sorted({net_name[r] for r, g in groups.items() if r in net_name and
                     ("ground" in g["power"] or net_name[r].lower() in ground_names)})
    supply = sorted({net_name[r] for r, g in groups.items() if "vdd" in g["power"] and r in net_name} - set(ground))
    ports = list(dict.fromkeys(name_of(anchor[t["netId"]]) for t in formal))
    netlist = Netlist(cid, devices, ports, supply, ground, source_file=f"gallery:{cid}")

    # ---- layout: pin points, markers, wires
    dev_by_inst = {inst["id"]: (d, p) for inst, d, p in zip(
        [i for i in doc["instances"] if i["type"] in DEVICE_TYPES], devices, placements)}
    def point(endpoint: dict) -> tuple[int, int] | None:
        if "junction" in endpoint:
            j = next((j for j in doc["junctions"] if j["id"] == endpoint["junction"]), None)
            return (j["coordinate"][0] // GRID_PX, j["coordinate"][1] // GRID_PX) if j else None
        inst_id, pin = endpoint["terminal"]
        if inst_id in dev_by_inst:
            d, p = dev_by_inst[inst_id]
            return pin_position(p, d.type, PIN_ALIASES.get(pin, pin))
        inst = instances.get(inst_id)
        return _marker_pin(inst, pin) if inst and inst["type"] in MARKER_PINS else None

    for group_ in doc["connections"].get("contacts", []):
        pts = {point(e) for e in group_}
        report["contacts"] += 1
        if len(pts) != 1:
            report["contacts not coinciding"] += 1
    wires = []
    for route in doc["routes"]:
        pts = [point(route["start"])] + [
            (l["coordinate"][0] // GRID_PX, l["coordinate"][1] // GRID_PX) for l in route.get("legs", [])
            if "coordinate" in l] + [point(_final_endpoint(route))]
        if None in pts:
            report["wire endpoints not found"] += 1
            continue
        pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
        report["wire segments"] += len(pts) - 1
        report["diagonal wire segments"] += sum(1 for a, b in zip(pts, pts[1:]) if a[0] != b[0] and a[1] != b[1])
        wires.append(Wire(name_of(_key(route["start"])), pts))

    port_places, labels = [], []
    xs = [p.x for p in placements] or [0]
    cx = (min(xs) + max(xs)) / 2
    for inst in doc["instances"]:
        t = inst["type"]
        if t in ("port", "port-filled"):
            x, y = _marker_pin(inst, "P")
            port_places.append(PortPlacement(name_of(f"t:{inst['id']}:P"), x, y,
                                             Side.LEFT if x < cx else Side.RIGHT,
                                             PortStyle.FILLED if t == "port-filled" else PortStyle.OPEN))
        elif t in ("ground", "vdd-port"):
            pin = "0" if t == "ground" else "P"
            x, y = _marker_pin(inst, pin)
            labels.append(NetLabel(name_of(f"t:{inst['id']}:{pin}"), x, y))
    # A supply drawn as a rail (Razavi's VDD bar) is a horizontal wire whose end junction carries a
    # power label; it becomes a Rail spanning that net's horizontal wires at the junction's height.
    junction_at = {j["id"]: (j["coordinate"][0] // GRID_PX, j["coordinate"][1] // GRID_PX) for j in doc["junctions"]}
    rails = []
    for ann in doc.get("annotations", []):
        pos = ann.get("anchor", {}).get("fallbackPosition")
        if ann.get("kind") == "net-label" and pos and ann.get("netId") in anchor:
            labels.append(NetLabel(name_of(anchor[ann["netId"]]), round(pos["x"] / GRID_PX), round(pos["y"] / GRID_PX)))
        elif ann.get("kind") == "power-label" and ann.get("netId") in anchor:
            net = name_of(anchor[ann["netId"]])
            jx, jy = junction_at.get(ann.get("anchor", {}).get("objectId"), (None, None))
            if jy is None:
                continue
            xs = [x for w in wires if w.net == net for a, b in zip(w.points, w.points[1:])
                  if a[1] == b[1] == jy for x in (a[0], b[0])] + [jx]
            rails.append(Rail(net, jy, min(xs), max(xs)))
    layout = Layout(cid, placements, port_places, rails, labels, wires, GRID_PX, f"gallery:{cid}")
    return netlist, layout, dict(report)
