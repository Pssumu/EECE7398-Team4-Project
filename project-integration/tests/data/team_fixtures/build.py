"""Build the shared fixtures (notes/SHARED_WORK_CN.md item 3).

    python build.py                  rebuild derived files from the frozen inputs
    python build.py --route          also re-route five_t_ota with Yaohui's router (then review!)
    python build.py --draft-tables   also redraft coords.json (then review!)

Uses this project's local `agents`, `circuitviz`, and `netlist_ir.roles` modules
(plus the third-party schemdraw dependency; see README.md).

Frozen inputs (reviewed by hand, change only with both owners, see MANIFEST.json):
  <circuit>/ok/netlist.sp, netlist.json (0.2 truth), netlist.ir.json (ir.py 0.1),
  layout.json (routed), coords.json (SVG coordinate table)
Derived here, never edited by hand:
  <circuit>/ok/geometry.json   layout.json -> verifier input 0.1-draft; junctions from the
                               one shared function (decision B; today Yaohui's _junctions)
  <circuit>/ok/expected.svg    coords.json -> SVG (write_svg.py, no inference)
  bad_*/                       one input changed per case + expected_verify.json
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from agents.ir import (Device, DeviceType, Layout, Mirror, Netlist, Placement, PortPlacement, Rail, Side, Wire,
                       bbox, check_layout, load_json, pin_position, save_json)
from circuitviz.alessio import _junctions as shared_junctions   # the one shared junction rule (item 2, B)
from netlist_ir.roles import net_roles

from write_svg import to_svg

ALESSIO_FIXTURE = PROJECT / "tests" / "fixtures" / "five_t_ota"

TYPE_02 = {DeviceType.NMOS: "mosfet", DeviceType.PMOS: "mosfet", DeviceType.RESISTOR: "resistor",
           DeviceType.ISOURCE: "isource"}


# ----------------------------------------------------------------------------- helpers

def dump(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def enc(name: str) -> str:
    """Net/device name inside an id: verbatim if [A-Za-z0-9._+-] and no '--', else %-encoded."""
    ok = all(c.isalnum() or c in "._+-" for c in name) and "--" not in name and name.isascii()
    return name if ok else "".join(c if c.isalnum() else f"%{ord(c):02X}" for c in name)


def truth_02(sp_name: str, sp_text: str, top: str, ports: list[str], devices: list[dict]) -> dict:
    """Hand-written 0.2 truth: nets and roles are derived from the device list the same way
    the parser does (parser.roles), so only the device lines are typed by hand."""
    nets: dict[str, list] = {}
    for d in devices:
        for pin, net in d["pins"].items():
            nets.setdefault(net, []).append([d["id"], pin])
    roles = net_roles(nets, ports)
    return {
        "ir_version": "0.2",
        "source": {"file": sp_name, "sha256": hashlib.sha256(sp_text.encode()).hexdigest()},
        "title": sp_text.splitlines()[0],
        "dialect": {"name": "spice", "gnd_is_0": False},
        "top": top, "ports": ports, "globals": [],
        "devices": devices,
        "nets": {n: {"pins": sorted(p), **({"role": roles[n]} if n in roles else {})} for n, p in sorted(nets.items())},
        "warnings": [],
    }


def mos(id_, pol, d, g, s, b, line, cell, w, l):
    return {"id": id_, "type": "mosfet", "polarity": pol, "model": f"sky130_fd_pr__{pol}fet_01v8",
            "pins": {"d": d, "g": g, "s": s, "b": b}, "params": {"l": l, "w": w}, "line": line, "subckt": cell}


def ir01(truth: dict) -> Netlist:
    """0.2 truth -> ir.py 0.1 Netlist (what the adapter will do; by hand until it exists)."""
    kind = {("mosfet", "n"): DeviceType.NMOS, ("mosfet", "p"): DeviceType.PMOS,
            ("resistor", None): DeviceType.RESISTOR, ("isource", None): DeviceType.ISOURCE}
    devs = []
    for d in truth["devices"]:
        t = kind[(d["type"], d.get("polarity"))]
        params = dict(d.get("params", {}))
        if "value" in d:
            params["value"] = d["value"]["raw"]
        devs.append(Device(d["id"], t, {p.upper(): n for p, n in d["pins"].items()}, params=params,
                           model=d.get("model")))
    role = lambda k: sorted(n for n, v in truth["nets"].items() if v.get("role", {}).get("kind") == k)
    return Netlist(truth["top"], devs, list(truth["ports"]), role("supply"), role("ground"),
                   source_file=truth["source"]["file"])


def visible_pins(n: Netlist, layout: Layout):
    pl = {p.device: p for p in layout.placements}
    for d in n.devices:
        for pin in d.pins:
            if d.type in (DeviceType.NMOS, DeviceType.PMOS) and pin == "B" and not pl[d.id].show_body:
                continue
            yield d, pin, pin_position(pl[d.id], d.type, pin)


def segments(layout: Layout):
    """Wire segments in layout order, with a per-net index (the id's last part)."""
    count: dict[str, int] = {}
    for w in layout.wires:
        for a, b in zip(w.points, w.points[1:]):
            if a != b:
                k = count.get(w.net, 0)
                count[w.net] = k + 1
                yield w.net, k, a, b


def geometry(n: Netlist, layout: Layout) -> dict:
    """ir.py Layout -> the verifier's provisional input (layout_version 0.1-draft).
    `net` fields are not written: the verifier must not need them (principle 3)."""
    pl = {p.device: p for p in layout.placements}
    devices = []
    for d in n.devices:
        pins = {pin.lower(): list(p) for dd, pin, p in visible_pins(n, layout) if dd.id == d.id}
        g = {"id": d.id, "type": TYPE_02[d.type], "pins": pins}
        if d.type in (DeviceType.NMOS, DeviceType.PMOS) and not pl[d.id].show_body:
            g["body"] = "implied"
        devices.append(g)
    wires = [{"id": f"wire--{enc(net)}--{k}", "from": list(a), "to": list(b)} for net, k, a, b in segments(layout)]
    wires += [{"id": f"rail--{enc(r.net)}", "from": [r.x_min, r.y], "to": [r.x_max, r.y]} for r in layout.rails]
    labels = [{"text": p.net, "at": [p.x, p.y]} for p in layout.ports]
    labels += [{"text": r.net, "at": [r.x_min, r.y]} for r in layout.rails]
    labels += [{"text": lab.net, "at": [lab.x, lab.y]} for lab in layout.labels]
    return {"layout_version": "0.1-draft", "devices": devices, "wires": wires,
            "junctions": [list(p) for p in shared_junctions(n, layout)], "labels": labels}


# ----------------------------------------------------------------------------- coordinate table

CHAR_W, TEXT_H = 0.48, 0.8      # grid units for FONT_SIZE 8: rough sans-serif box (font still to agree)


def _text(text, at, anchor):
    return {"text": text, "at": [round(at[0], 3), round(at[1], 3)], "anchor": anchor}


def _text_box(t):
    w = CHAR_W * len(t["text"])
    x = t["at"][0] - {"start": 0, "middle": w / 2, "end": w}[t["anchor"]]
    return x, t["at"][1] - TEXT_H, x + w, t["at"][1] + 0.2


def _lead_from(at, box):
    x, y = at
    x0, y0, x1, y1 = box
    if y == y0:
        return [x, y + 1]
    if y == y1:
        return [x, y - 1]
    if x == x0:
        return [x + 1, y]
    if x == x1:
        return [x - 1, y]
    raise ValueError(f"pin {at} is not on the box edge {box}")


def draft_table(n: Netlist, layout: Layout) -> dict:
    """First draft of coords.json from the layout. A person reviews it; after that the
    table, not this function, is the reference."""
    pl = {p.device: p for p in layout.placements}
    devices = []
    for d in n.devices:
        box = list(bbox(pl[d.id], d.type))
        pins = [{"id": f"pin--{enc(d.id)}--{pin}", "pin": pin, "at": list(p), "lead_from": _lead_from(p, box)}
                for dd, pin, p in visible_pins(n, layout) if dd.id == d.id]
        devices.append({"id": f"dev--{enc(d.id)}", "device": d.id, "type": d.type.value, "box": box,
                        "text": _text(d.id, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 0.3), "middle"),
                        "pins": pins})
    wires = [{"id": f"wire--{enc(net)}--{k}", "net": net, "from": list(a), "to": list(b)}
             for net, k, a, b in segments(layout)]
    rails = [{"id": f"rail--{enc(r.net)}", "net": r.net, "from": [r.x_min, r.y], "to": [r.x_max, r.y],
              "text": _text(r.net, (r.x_min, r.y - 0.4), "start")} for r in layout.rails]
    junctions = [{"id": f"junction--{x}--{y}", "at": [x, y]} for x, y in shared_junctions(n, layout)]
    ports = []
    for p in layout.ports:
        dx, anchor = {Side.LEFT: (-0.5, "end"), Side.RIGHT: (0.5, "start")}.get(p.side, (0, "middle"))
        dy = {Side.TOP: -0.5, Side.BOTTOM: 1.0}.get(p.side, 0.3)
        ports.append({"id": f"port--{enc(p.net)}", "net": p.net, "at": [p.x, p.y],
                      "text": _text(p.net, (p.x + dx, p.y + dy), anchor)})
    labels = [{"id": f"label--{enc(lab.net)}--{k}", "net": lab.net, "at": [lab.x, lab.y],
               "text": _text(lab.net, (lab.x + 0.3, lab.y - 0.3), "start")} for k, lab in enumerate(layout.labels)]
    table = {"circuit": layout.circuit, "grid": layout.grid, "devices": devices, "wires": wires, "rails": rails,
             "junctions": junctions, "ports": ports, "labels": labels}
    x0, y0, x1, y1 = extent(table)
    table["viewbox"] = [x0 - 1, y0 - 1, x1 + 1, y1 + 1]       # 1 grid margin on every side (item 2)
    return table


def element_boxes(table: dict) -> dict[str, tuple]:
    """Painted extent of every element, grid units (strokes, port circles, text boxes)."""
    s, rs, jr, pr = 0.05, 0.1, 0.15, 0.22
    out = {}
    pad = lambda a, b, e: (min(a[0], b[0]) - e, min(a[1], b[1]) - e, max(a[0], b[0]) + e, max(a[1], b[1]) + e)
    union = lambda *bs: (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
    for r in table["rails"]:
        out[r["id"]] = union(pad(r["from"], r["to"], rs), _text_box(r["text"]))
    for w in table["wires"]:
        out[w["id"]] = pad(w["from"], w["to"], s)
    for d in table["devices"]:
        b = d["box"]
        out[d["id"]] = union((b[0] - s, b[1] - s, b[2] + s, b[3] + s), _text_box(d["text"]))
        for p in d["pins"]:
            out[p["id"]] = pad(p["lead_from"], p["at"], s)
    for j in table["junctions"]:
        out[j["id"]] = pad(j["at"], j["at"], jr)
    for p in table["ports"]:
        out[p["id"]] = union(pad(p["at"], p["at"], pr + s), _text_box(p["text"]))
    for lab in table["labels"]:
        out[lab["id"]] = _text_box(lab["text"])
    return out


def extent(table: dict) -> tuple:
    bs = element_boxes(table).values()
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def clipped(table: dict) -> list[str]:
    x0, y0, x1, y1 = table["viewbox"]
    return sorted(i for i, b in element_boxes(table).items() if b[0] < x0 or b[1] < y0 or b[2] > x1 or b[3] > y1)


# ----------------------------------------------------------------------------- circuits

FIVE_T_SP = """5-transistor OTA (shared fixture; hand-written truth, parser support for .subckt/XM pending)
.subckt five_t_ota INP INN VOUT BIAS VDD VSS
XM1 N1 INP TAIL VSS sky130_fd_pr__nfet_01v8 l=1 w=10
XM2 VOUT INN TAIL VSS sky130_fd_pr__nfet_01v8 l=1 w=10
XM3 N1 N1 VDD VDD sky130_fd_pr__pfet_01v8 l=1 w=10
XM4 VOUT N1 VDD VDD sky130_fd_pr__pfet_01v8 l=1 w=10
XM5 TAIL BIAS VSS VSS sky130_fd_pr__nfet_01v8 l=1 w=10
.ends
.end
"""

OK_BODY_SP = """NMOS source follower, body tied to source (shared fixture; hand-written truth)
.subckt ok_body IN OUT VDD VSS
XM1 VDD IN OUT OUT sky130_fd_pr__nfet_01v8 l=0.15 w=1
I1 OUT VSS 100u
.ends
.end
"""


def five_t_ota_truth() -> dict:
    c = "five_t_ota"
    devs = [mos("XM1", "n", "N1", "INP", "TAIL", "VSS", 3, c, "10", "1"),
            mos("XM2", "n", "VOUT", "INN", "TAIL", "VSS", 4, c, "10", "1"),
            mos("XM3", "p", "N1", "N1", "VDD", "VDD", 5, c, "10", "1"),
            mos("XM4", "p", "VOUT", "N1", "VDD", "VDD", 6, c, "10", "1"),
            mos("XM5", "n", "TAIL", "BIAS", "VSS", "VSS", 7, c, "10", "1")]
    return truth_02("netlist.sp", FIVE_T_SP, c, ["INP", "INN", "VOUT", "BIAS", "VDD", "VSS"], devs)


def ok_body_truth() -> dict:
    c = "ok_body"
    devs = [mos("XM1", "n", "VDD", "IN", "OUT", "OUT", 3, c, "1", "0.15"),
            {"id": "I1", "type": "isource", "pins": {"p": "OUT", "n": "VSS"},
             "value": {"raw": "100u", "number": 1e-4}, "params": {}, "line": 4, "subckt": c}]
    return truth_02("netlist.sp", OK_BODY_SP, c, ["IN", "OUT", "VDD", "VSS"], devs)


def five_t_ota_placed(n: Netlist) -> Layout:
    """Alessio's hand placement (fixtures/five_t_ota/layout.json), ids XM*, bodies per B + M1."""
    base = load_json(Layout, ALESSIO_FIXTURE / "layout.json")
    for p in base.placements:
        p.device = "X" + p.device
        p.show_body = False            # every body is on its default rail (VSS / VDD)
    base.produced_by = "alessio:hand placement"
    return base


def ok_body_layout() -> Layout:
    """Hand-placed and hand-routed: XM1 is mirrored AND rotated 90 deg (locks mirror-then-rotate);
    its body goes to the source (OUT), so it is drawn; IN crosses OUT once without a dot."""
    return Layout("ok_body",
                  [Placement("XM1", 10, 10, rotation=90, mirror=Mirror.HORIZONTAL, show_body=True),
                   Placement("I1", 6, 17)],
                  ports=[PortPlacement("IN", 0, 14, Side.LEFT), PortPlacement("OUT", 20, 6, Side.RIGHT)],
                  rails=[Rail("VDD", 0, 0, 20), Rail("VSS", 20, 0, 20)],
                  wires=[Wire("VDD", [(12, 9), (14, 9), (14, 0)]),
                         Wire("OUT", [(10, 8), (10, 6)]),
                         Wire("OUT", [(8, 9), (6, 9)]),
                         Wire("OUT", [(6, 9), (6, 6), (10, 6)]),
                         Wire("OUT", [(10, 6), (20, 6)]),
                         Wire("OUT", [(6, 9), (6, 15)]),
                         Wire("IN", [(0, 14), (10, 14), (10, 12)]),
                         Wire("VSS", [(6, 19), (6, 20)])],
                  produced_by="hand (shared fixture)")


# ----------------------------------------------------------------------------- expectations
# Target results (item 3 decision 5): statuses exact, diffs compared as an unordered set of
# kind + location. "svg" entries are what the SVG layer must report once it exists.

def expect(ir_status, svg_status, ir=(), svg=(), note=None) -> dict:
    e = {"ir_status": ir_status, "svg_status": svg_status,
         "diffs": [{"layer": "ir", **d} for d in ir] + [{"layer": "svg", **d} for d in svg]}
    if note:
        e["note"] = note
    return e


def write_case(path: Path, files: dict, expected: dict, changes: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        if isinstance(content, str):
            (path / name).write_text(content, encoding="utf-8")
        else:
            dump(content, path / name)
    dump({**expected, "changes": changes}, path / "expected_verify.json")


def build(route: bool, draft: bool) -> None:
    # ---------------- five_t_ota
    ok = HERE / "five_t_ota" / "ok"
    truth = five_t_ota_truth()
    (ok).mkdir(parents=True, exist_ok=True)
    (ok / "netlist.sp").write_text(FIVE_T_SP, encoding="utf-8")
    dump(truth, ok / "netlist.json")
    n = ir01(truth)
    save_json(n, ok / "netlist.ir.json")
    if route or not (ok / "layout.json").exists():
        from circuitviz.alessio import SchemdrawEnv
        env = SchemdrawEnv()
        routed = env.route(n, five_t_ota_placed(n))
        routed.produced_by = "yaohui:SchemdrawEnv.route (maze), frozen for the shared fixture"
        check = env.verify(n, routed)
        if not check.ok:
            raise SystemExit(f"router output does not verify: {check}")
        save_json(routed, ok / "layout.json")
    layout = load_json(Layout, ok / "layout.json")
    finish(ok, n, layout, draft)
    table = json.loads((ok / "coords.json").read_text())

    def svg_case(name, edit, expected, changes):
        t = copy.deepcopy(table)
        edit(t)
        write_case(HERE / "five_t_ota" / name, {"expected.svg": to_svg(t)}, expected, changes)
        return t

    svg_case("bad_missing_junction",
             lambda t: t["junctions"].remove(next(j for j in t["junctions"] if j["at"] == [10, 14])),
             expect("pass", "fail",
                    svg=[{"kind": "missing_junction", "at": [10, 14]}, {"kind": "open", "net": "TAIL"}]),
             "expected.svg: junction--10--14 (TAIL, T of XM5.d and two wires) removed")

    def shift_pin(t):
        p = next(p for d in t["devices"] for p in d["pins"] if p["id"] == "pin--XM2--D")
        p["at"], p["lead_from"] = [p["at"][0] + 1, p["at"][1]], [p["lead_from"][0] + 1, p["lead_from"][1]]
    svg_case("bad_pin_misaligned", shift_pin,
             expect("pass", "fail", svg=[{"kind": "pin_misaligned", "pins": [{"device": "XM2", "pin": "D"}], "at": [13, 8]},
                                         {"kind": "open", "net": "VOUT"}]),
             "expected.svg: lead of pin--XM2--D moved 1 grid right (14,8) instead of pin_position (13,8)")

    def cut_bottom(t):
        t["viewbox"][3] = 17
    cut = svg_case("bad_viewbox_clip", cut_bottom,
                   expect("pass", "fail", svg=[{"kind": "viewbox_clip", "element_ids_include": ["dev--XM5"]}]),
                   "expected.svg: viewBox bottom moved from the table's value to y=17 grid, cutting XM5's box")
    assert "dev--XM5" in clipped(cut)

    top_text = min(element_boxes(table).items(), key=lambda kv: kv[1][1])
    def cut_text(t):
        t["viewbox"][1] = -0.2          # below the rail label, above the rail stroke (0 - 0.1)
    cut = svg_case("bad_text_clip", cut_text,
                   expect("pass", "fail", svg=[{"kind": "viewbox_clip", "element_ids": ["rail--VDD"]}],
                          note="pending: font and renderer used to measure text are not agreed yet (item 2)"),
                   "expected.svg: viewBox top moved to y=-0.2 grid; only the VDD rail's text is cut")
    assert clipped(cut) == ["rail--VDD"] and top_text[0] == "rail--VDD", clipped(cut)

    bad = copy.deepcopy(layout)
    bad.wires = [w for w in bad.wires if not (w.net == "VOUT" and w.points == [(13, 6), (13, 8)])]
    assert len(bad.wires) == len(layout.wires) - 1
    d = HERE / "five_t_ota" / "bad_layout_open"
    d.mkdir(parents=True, exist_ok=True)
    save_json(bad, d / "layout.json")
    write_case(d, {"geometry.json": geometry(n, bad)},
               expect("fail", "pass", ir=[{"kind": "open", "net": "VOUT"}],
                      note="expected.svg is the ok one: the drawing is still right, only layout.json lost a wire"),
               "layout.json: VOUT wire (13,6)-(13,8) between XM4.D and XM2.D removed; geometry.json re-derived")

    # ---------------- ok_body
    ok = HERE / "ok_body" / "ok"
    truth = ok_body_truth()
    ok.mkdir(parents=True, exist_ok=True)
    (ok / "netlist.sp").write_text(OK_BODY_SP, encoding="utf-8")
    dump(truth, ok / "netlist.json")
    n = ir01(truth)
    save_json(n, ok / "netlist.ir.json")
    if not (ok / "layout.json").exists():
        save_json(ok_body_layout(), ok / "layout.json")
    layout = load_json(Layout, ok / "layout.json")
    finish(ok, n, layout, draft)
    table = json.loads((ok / "coords.json").read_text())
    t = copy.deepcopy(table)
    t["junctions"].append({"id": "junction--6--14", "at": [6, 14]})
    write_case(HERE / "ok_body" / "bad_extra_junction", {"expected.svg": to_svg(t)},
               expect("pass", "fail", svg=[{"kind": "extra_junction", "at": [6, 14]},
                                           {"kind": "short", "nets": ["IN", "OUT"]}]),
               "expected.svg: dot added at (6,14), where IN crosses OUT without a dot")


def finish(ok: Path, n: Netlist, layout: Layout, draft: bool) -> None:
    problems = check_layout(n, layout)
    if problems:
        raise SystemExit(f"{ok}: {problems}")
    dump(geometry(n, layout), ok / "geometry.json")
    if draft or not (ok / "coords.json").exists():
        dump(draft_table(n, layout), ok / "coords.json")
    table = json.loads((ok / "coords.json").read_text())
    if clipped(table):
        raise SystemExit(f"{ok}: coords.json viewbox cuts {clipped(table)}")
    (ok / "expected.svg").write_text(to_svg(table), encoding="utf-8")
    dump(expect("pass", "pass"), ok / "expected_verify.json")


if __name__ == "__main__":
    build(route="--route" in sys.argv, draft="--draft-tables" in sys.argv)
