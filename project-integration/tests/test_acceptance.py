"""Minimal verifier (M1-C, IR layer): correct samples pass, every fault is caught."""
# Copied from members/Zhaoting-Zhou/code/tests on 2026-12-03 (imports adapted to project/).
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # project/
import copy
import json
from pathlib import Path

import pytest

from netlist_ir.parser import parse_file, parse_text
from acceptance import verify
from acceptance.core import STAGE, exit_code
from acceptance.__main__ import main as cli

DATA = Path(__file__).parent / "data" / "netlist_ir"
V = DATA / "verify"


def _load(name):
    return json.loads((V / name).read_text())


RC_IR = parse_file(DATA / "rc_divider.sp")
RC_LAYOUT = _load("rc_divider.layout.json")
INV_IR = _load("inverter.netlist.json")
INV_LAYOUT = _load("inverter.layout.json")


def _errors(rep):
    return [d for d in rep["diffs"] if d["severity"] == "error"]


def _types(rep):
    return sorted({d["kind"] for d in _errors(rep)})


def _dev(layout, dev_id):
    return next(d for d in layout["devices"] if d["id"] == dev_id)


def _wire(layout, wire_id):
    return next(w for w in layout["wires"] if w["id"] == wire_id)


# ---------- correct drawings pass ----------

@pytest.mark.parametrize("ir, layout", [(RC_IR, RC_LAYOUT), (INV_IR, INV_LAYOUT)], ids=["rc", "inverter"])
def test_correct_drawing_passes(ir, layout):
    rep = verify(ir, layout)
    assert rep["ir_status"] == "pass", rep["summary"]
    assert rep["metrics"]["ir"]["net_match_rate"] == 1.0
    assert _errors(rep) == []


def test_resistor_drawn_reversed_still_passes():
    lay = copy.deepcopy(RC_LAYOUT)
    r1 = _dev(lay, "R1")["pins"]
    r1["p"], r1["n"] = r1["n"], r1["p"]  # R ends are interchangeable
    assert verify(RC_IR, lay)["ir_status"] == "pass"


def test_net_field_in_layout_is_ignored():
    # principle 3: never read `net` from the layout. A lying field changes nothing.
    lay = copy.deepcopy(RC_LAYOUT)
    for w in lay["wires"]:
        w["net"] = "0"
    _wire(lay, "w6")["from"] = [0, -5]  # and a real open the field would hide
    rep = verify(RC_IR, lay)
    assert "open" in _types(rep)


# ---------- faults must be caught (work plan M3 fault list, IR layer) ----------

def _fault(base, fn):
    lay = copy.deepcopy(base)
    fn(lay)
    return lay


FAULTS = {
    "delete wire -> open": (RC_IR, RC_LAYOUT,
        lambda l: l["wires"].remove(_wire(l, "w2")), {"open"}),
    "move pin off its wire -> open": (RC_IR, RC_LAYOUT,
        lambda l: _dev(l, "C1")["pins"].update(n=[35, 0]), {"open"}),
    "extra wire -> short": (RC_IR, RC_LAYOUT,  # drawn properly, with dots at both T's
        lambda l: (l["wires"].append({"id": "x", "from": [0, 10], "to": [0, 0]}),
                   l["junctions"].extend([[0, 10], [0, 0]])), {"short"}),
    "extra wire without dots -> ambiguous_t": (RC_IR, RC_LAYOUT,
        lambda l: l["wires"].append({"id": "x", "from": [0, 10], "to": [0, 0]}), {"ambiguous_t"}),
    "mos drain/source swapped -> wrong_pin": (INV_IR, INV_LAYOUT,
        lambda l: _dev(l, "XM2")["pins"].update(d=[10, -10], s=[10, 10]), {"wrong_pin", "open", "short"}),
    "missing junction dot -> ambiguous_t": (RC_IR, RC_LAYOUT,
        lambda l: l["junctions"].remove([20, 20]), {"ambiguous_t"}),
    "swapped labels -> short": (INV_IR, INV_LAYOUT,
        lambda l: [lab.update(text="vdd") for lab in l["labels"] if lab["at"] == [-40, 5]], {"short"}),
    "label on wrong net -> label_mismatch": (RC_IR, RC_LAYOUT,
        lambda l: l["labels"].append({"text": "in", "at": [30, 20]}), {"label_mismatch"}),
    "unknown label": (RC_IR, RC_LAYOUT,
        lambda l: l["labels"].append({"text": "vbias", "at": [30, 20]}), {"unknown_label"}),
    "floating label": (RC_IR, RC_LAYOUT,
        lambda l: l["labels"].append({"text": "out", "at": [50, 50]}), {"floating_label"}),
    "device not drawn": (RC_IR, RC_LAYOUT,
        lambda l: l["devices"].remove(_dev(l, "C1")), {"missing_device", "open"}),
    "extra device": (RC_IR, RC_LAYOUT,
        lambda l: l["devices"].append({"id": "R9", "type": "resistor", "pins": {"p": [60, 0], "n": [60, 10]}}),
        {"extra_device"}),
    "wrong device type": (RC_IR, RC_LAYOUT,
        lambda l: _dev(l, "C1").update(type="resistor"), {"type_mismatch"}),
    "pin missing": (INV_IR, INV_LAYOUT,
        lambda l: _dev(l, "XM1")["pins"].pop("b"), {"missing_pin"}),
    "collinear overlap": (RC_IR, RC_LAYOUT,
        lambda l: l["wires"].append({"id": "dup", "from": [5, 0], "to": [15, 0]}), {"overlap_wire"}),
    "floating wire": (RC_IR, RC_LAYOUT,
        lambda l: l["wires"].append({"id": "stub", "from": [50, 50], "to": [60, 50]}), {"floating_wire"}),
    "floating junction": (RC_IR, RC_LAYOUT,
        lambda l: l["junctions"].append([50, 50]), {"floating_junction"}),
    "zero-length wire": (RC_IR, RC_LAYOUT,
        lambda l: l["wires"].append({"id": "z", "from": [0, 20], "to": [0, 20]}), {"zero_length_wire"}),
}


@pytest.mark.parametrize("name", sorted(FAULTS))
def test_fault_is_caught(name):
    ir, base, fn, expected = FAULTS[name]
    rep = verify(ir, _fault(base, fn))
    assert rep["ir_status"] == "fail", f"{name}: not caught\n{rep['summary']}"
    assert expected <= set(_types(rep)), f"{name}: got {_types(rep)}"


def test_wrong_pin_names_the_device():
    lay = _fault(INV_LAYOUT, lambda l: _dev(l, "XM2")["pins"].update(d=[10, -10], s=[10, 10]))
    wp = [d for d in _errors(verify(INV_IR, lay)) if d["kind"] == "wrong_pin"]
    assert wp and wp[0]["device"] == "XM2"
    assert wp[0]["pins"] == [{"device": "XM2", "pin": "d"}, {"device": "XM2", "pin": "s"}]


# ---------- crossings: split or not, the result must be the same ----------

CROSS_IR = parse_text("t\nR1 a 0 1k\nR2 a 0 1k\nR3 b 0 1k\nR4 b 0 1k\n")
# net a runs left-right through (10,10); net b runs bottom-top through (10,10)
_CROSS_DEVICES = [
    {"id": "R1", "type": "resistor", "pins": {"p": [0, 10], "n": [0, 0]}},
    {"id": "R2", "type": "resistor", "pins": {"p": [20, 10], "n": [20, 0]}},
    {"id": "R3", "type": "resistor", "pins": {"p": [10, 0], "n": [-10, 0]}},
    {"id": "R4", "type": "resistor", "pins": {"p": [10, 20], "n": [30, 20]}},
]
_GND = [{"text": "0", "at": p} for p in ([0, 0], [20, 0], [-10, 0], [30, 20])]
H = [{"id": "h", "from": [0, 10], "to": [20, 10]}]
H_SPLIT = [{"id": "h1", "from": [0, 10], "to": [10, 10]}, {"id": "h2", "from": [10, 10], "to": [20, 10]}]
V_ = [{"id": "v", "from": [10, 0], "to": [10, 20]}]
V_SPLIT = [{"id": "v1", "from": [10, 0], "to": [10, 10]}, {"id": "v2", "from": [10, 10], "to": [10, 20]}]


def _cross(h, v, dot):
    return {"layout_version": "0.1-draft", "devices": copy.deepcopy(_CROSS_DEVICES),
            "wires": copy.deepcopy(h + v), "junctions": [[10, 10]] if dot else [],
            "labels": copy.deepcopy(_GND)}


@pytest.mark.parametrize("h, v", [(H, V_), (H_SPLIT, V_), (H_SPLIT, V_SPLIT)],
                         ids=["unsplit", "one-split", "both-split"])
def test_crossing_without_dot_does_not_connect(h, v):
    rep = verify(CROSS_IR, _cross(h, v, dot=False))
    assert rep["ir_status"] == "pass", rep["summary"]


@pytest.mark.parametrize("h, v", [(H, V_), (H_SPLIT, V_), (H_SPLIT, V_SPLIT)],
                         ids=["unsplit", "one-split", "both-split"])
def test_crossing_with_dot_connects(h, v):
    rep = verify(CROSS_IR, _cross(h, v, dot=True))
    assert "short" in _types(rep)


def test_pin_on_crossing_is_error():
    lay = _cross(H, V_, dot=False)
    lay["devices"].append({"id": "R5", "type": "resistor", "pins": {"p": [10, 10], "n": [40, 40]}})
    ir = parse_text("t\nR1 a 0 1k\nR2 a 0 1k\nR3 b 0 1k\nR4 b 0 1k\nR5 a c 1k\n")
    assert "pin_at_crossing" in _types(verify(ir, lay))


# ---------- unverifiable inputs ----------

def test_invalid_netlist_is_unverifiable():
    bad = copy.deepcopy(RC_IR)
    bad["nets"]["in"]["pins"].pop()
    rep = verify(bad, RC_LAYOUT)
    assert rep["ir_status"] == "unverifiable" and rep["ir_reason"] == "invalid_netlist"


@pytest.mark.parametrize("mutate, reason", [
    (lambda l: l.update(layout_version="9"), "unsupported_version"),
    (lambda l: _wire(l, "w1").update({"from": [0.5, 10]}), "layout_unreadable"),
    (lambda l: l["wires"].append({"id": "w1", "from": [0, 0], "to": [1, 1]}), "layout_unreadable"),
])
def test_bad_layout_is_unverifiable(mutate, reason):
    rep = verify(RC_IR, _fault(RC_LAYOUT, mutate))
    assert rep["ir_status"] == "unverifiable" and rep["ir_reason"] == reason
    assert rep["metrics"]["ir"] is None


def test_ports_need_labels():
    ir = copy.deepcopy(INV_IR)
    ir["top"], ir["ports"] = "inv", ["in", "out"]
    rep = verify(ir, INV_LAYOUT)
    assert [d["net"] for d in _errors(rep) if d["kind"] == "missing_port_label"] == ["in"]


def test_report_shape():
    rep = verify(RC_IR, RC_LAYOUT)
    assert rep["report_version"] == "0.2"
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "not_requested"
    assert rep["ir_reason"] is None and "exact_match" not in rep
    assert rep["summary"].startswith("IR PASS")          # 2026-12-03: the summary names both layers
    assert rep["metrics"]["svg"] is None


@pytest.mark.parametrize("name", sorted(FAULTS))
def test_every_diff_has_required_fields(name):
    ir, base, fn, _ = FAULTS[name]
    for d in verify(ir, _fault(base, fn))["diffs"]:
        assert d["layer"] == "ir" and d["severity"] in ("error", "warning")
        assert d["kind"] in STAGE, f"{d['kind']} has no default stage"
        assert d["stage"] == STAGE[d["kind"]] and "type" not in d and "instance" not in d
        for p in d.get("pins", []):
            assert set(p) == {"device", "pin"}


def test_open_lists_pieces_as_pins():
    lay = _fault(RC_LAYOUT, lambda l: l["wires"].remove(_wire(l, "w6")))
    opens = [d for d in _errors(verify(RC_IR, lay)) if d["kind"] == "open"]
    assert opens and all(len(d["actual"]) > 1 for d in opens)
    assert all(p in d["pins"] for d in opens for piece in d["actual"] for p in piece)


def test_svg_reasons():
    assert verify(RC_IR, RC_LAYOUT, svg="")["svg_reason"] == "missing_svg"
    # 2026-12-03: the SVG layer exists; an SVG without a viewBox cannot be read
    assert verify(RC_IR, RC_LAYOUT, svg="<svg/>")["svg_reason"] == "svg_unreadable"
    assert verify(RC_IR, RC_LAYOUT, svg="not xml")["svg_status"] == "unverifiable"
    bad = _fault(RC_LAYOUT, lambda l: l.update(layout_version="9"))
    assert verify(RC_IR, bad, svg="<svg/>")["svg_reason"] == "layout_unreadable"


def test_exit_codes(tmp_path):
    ok = verify(RC_IR, RC_LAYOUT)
    assert exit_code(ok) == 0
    assert exit_code(ok, svg_requested=True) == 2          # SVG requested but not given
    bad = verify(RC_IR, _fault(RC_LAYOUT, lambda l: l["wires"].remove(_wire(l, "w6"))))
    assert exit_code(bad) == 1
    n, l = tmp_path / "n.json", tmp_path / "l.json"
    n.write_text(json.dumps(RC_IR))
    l.write_text(json.dumps(RC_LAYOUT))
    assert cli([str(n), str(l)]) == 0
    assert cli([str(n), str(l), "--svg", str(tmp_path / "none.svg")]) == 2
    n.write_text("{not json")
    assert cli([str(n), str(l)]) == 2      # 2026-12-03: an unreadable input is unverifiable, not a crash


# ---------- MOS body: rule B + M1 (implied body put back on the default rail) ----------

def _implied_inverter():
    """Both bodies left out: remove the b anchors and the wires that drew them."""
    lay = copy.deepcopy(INV_LAYOUT)
    for dev in ("XM1", "XM2"):
        d = _dev(lay, dev)
        del d["pins"]["b"]
        d["body"] = "implied"
    lay["wires"] = [w for w in lay["wires"] if w["id"] not in ("vdd1", "vdd2", "gnd1", "gnd2")]
    return lay


def test_implied_body_on_default_rail_passes():
    rep = verify(INV_IR, _implied_inverter())
    assert rep["ir_status"] == "pass", rep["summary"]
    assert rep["metrics"]["ir"]["net_match_rate"] == 1.0


def test_body_must_be_drawn_with_two_ground_nets():
    ir = copy.deepcopy(INV_IR)
    ir["nets"]["in"]["role"] = {"kind": "ground", "confidence": 0.9}   # now 2 ground nets (M1)
    kinds = _types(verify(ir, _implied_inverter()))
    assert "body_must_be_drawn" in kinds and "open" in kinds


def test_body_off_the_default_rail_must_be_drawn():
    ir = copy.deepcopy(INV_IR)
    ir["nets"]["vdd"].pop("role")
    ir["nets"]["out"]["role"] = {"kind": "supply", "confidence": 0.9}  # default PMOS rail is now `out`
    errs = [d for d in _errors(verify(ir, _implied_inverter())) if d["kind"] == "body_not_on_rail"]
    assert [d["device"] for d in errs] == ["XM1"] and errs[0]["expected"] == "out"


def test_implied_body_with_anchor_is_unverifiable():
    lay = _implied_inverter()
    _dev(lay, "XM1")["pins"]["b"] = [20, 30]
    assert verify(INV_IR, lay)["ir_reason"] == "layout_unreadable"
