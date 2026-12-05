"""agents/ir.py Layout (layout.json, schema 0.1) -> the verifier's input (layout_version 0.1-draft).

The verifier rebuilds connectivity from geometry and visible text only, so the `net` of wires,
rails, ports and labels is not written (principle 3). Junction dots come from the one shared
rule (agents/junctions.py, item 2 decision 1 = B), as the router and the renderer use it.
Ids follow item 2 decision 5 ("--" separated, names %-encoded when needed); the same conversion
built members/Zhaoting-Zhou/fixtures/*/ok/geometry.json (tests/test_acceptance_fixtures.py).

    from acceptance.convert import verify_layout
    report = verify_layout(netlist_02, layout, svg=None)      # layout: agents.ir.Layout
"""
from __future__ import annotations

from agents.ir import DeviceType, Layout, Netlist, pin_position
from agents.junctions import junctions as shared_junctions

from .core import verify
from .layout import LAYOUT_VERSION

MOS_TYPES = (DeviceType.NMOS, DeviceType.PMOS)
TYPE_02 = {"nmos": "mosfet", "pmos": "mosfet", "npn": "bjt", "pnp": "bjt", "resistor": "resistor",
           "capacitor": "capacitor", "inductor": "inductor", "diode": "diode", "vsource": "vsource",
           "isource": "isource"}


def enc(name: str) -> str:
    """A device or net name inside an id (Yaohui's answer to question 4, 2026-12-03, still a proposal):
    UTF-8 bytes; A-Z a-z 0-9 . _ + - kept, every other byte (including %) written as %HH (upper case);
    if the name contains "--", its "-" are written as %2D too, so "--" only ever separates fields.
    Unique and reversible (dec)."""
    dash = "--" in name
    out = []
    for b in name.encode("utf-8"):
        c = chr(b)
        if b < 128 and (c.isalnum() or c in "._+" or (c == "-" and not dash)):
            out.append(c)
        else:
            out.append(f"%{b:02X}")
    return "".join(out)


def dec(text: str) -> str:
    """Inverse of enc."""
    from urllib.parse import unquote
    return unquote(text, encoding="utf-8", errors="strict")


def _visible(n: Netlist, layout: Layout):
    pl = {p.device: p for p in layout.placements}
    for d in n.devices:
        if d.id not in pl:
            continue
        for pin in d.pins:
            if d.type in MOS_TYPES and pin == "B" and not pl[d.id].show_body:
                continue
            yield d, pin, pin_position(pl[d.id], d.type, pin)


def to_geometry(n: Netlist, layout: Layout) -> dict:
    """ir.py Layout -> verifier input (layout_version 0.1-draft)."""
    pl = {p.device: p for p in layout.placements}
    visible = list(_visible(n, layout))
    devices = []
    for d in n.devices:
        if d.id not in pl:
            continue                                  # not drawn: reported as missing_device
        g = {"id": d.id, "type": TYPE_02[d.type.value],
             "pins": {pin.lower(): list(p) for dd, pin, p in visible if dd.id == d.id}}
        if d.type in MOS_TYPES and not pl[d.id].show_body:
            g["body"] = "implied"
        devices.append(g)
    wires, count = [], {}
    for w in layout.wires:
        for a, b in zip(w.points, w.points[1:]):
            if a != b:
                k = count.get(w.net, 0)
                count[w.net] = k + 1
                wires.append({"id": f"wire--{enc(w.net)}--{k}", "from": list(a), "to": list(b)})
    # rails: "rail--NET"; when one net has several rails, "rail--NET--k" for each, so every id in the
    # document stays unique (Codex re-review 2026-12-03, finding 13)
    per_net: dict = {}
    for r in layout.rails:
        per_net[r.net] = per_net.get(r.net, 0) + 1
    seen: dict = {}
    for r in layout.rails:
        k = seen.get(r.net, 0)
        seen[r.net] = k + 1
        rid = f"rail--{enc(r.net)}" if per_net[r.net] == 1 else f"rail--{enc(r.net)}--{k}"
        wires.append({"id": rid, "from": [r.x_min, r.y], "to": [r.x_max, r.y]})
    labels = [{"text": p.net, "at": [p.x, p.y]} for p in layout.ports]
    labels += [{"text": r.net, "at": [r.x_min, r.y]} for r in layout.rails]
    labels += [{"text": lab.net, "at": [lab.x, lab.y]} for lab in layout.labels]
    return {"layout_version": LAYOUT_VERSION, "devices": devices, "wires": wires,
            "junctions": [list(p) for p in shared_junctions(n, layout)], "labels": labels}


def verify_layout(netlist_02: dict, layout: Layout, svg: str | None = None, n: Netlist | None = None) -> dict:
    """Final acceptance of an agents/ir.py Layout against the 0.2 truth. n: the adapter's Netlist
    for the same truth (made here if not given; only used for symbol types and visible pins)."""
    if n is None:
        from netlist_ir.adapter import AdapterError, to_netlist
        from .core import _report
        try:
            n = to_netlist(netlist_02)
        except AdapterError as e:
            # an invalid truth is reported by verify() itself; a valid one v1 cannot draw is unverifiable
            rep = verify(netlist_02, {}, svg=svg)
            if rep["ir_reason"] == "invalid_netlist":
                return rep
            return _report("unverifiable", ir_reason="invalid_netlist",
                           svg_reason="not_requested" if svg is None else "invalid_netlist",
                           detail=f"the circuit is outside v1: {e}")
    # the Layout's grid goes along, so the SVG layer checks data-grid against it (Codex re-review, finding 9)
    return verify(netlist_02, {**to_geometry(n, layout), "grid": layout.grid}, svg=svg)
