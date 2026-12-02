"""Minimal verifier (M1-C, IR layer): correct samples pass, every fault is caught."""
import copy
import json
from pathlib import Path

import pytest

from parser import parse_file, parse_text
from verify import verify

DATA = Path(__file__).parent / "data"
V = DATA / "verify"


def _load(name):
    return json.loads((V / name).read_text())


RC_IR = parse_file(DATA / "rc_divider.sp")
RC_LAYOUT = _load("rc_divider.layout.json")
INV_IR = _load("inverter.netlist.json")
INV_LAYOUT = _load("inverter.layout.json")


def _types(rep):
    return sorted({e["type"] for e in rep["errors"]})


def _dev(layout, dev_id):
    return next(d for d in layout["devices"] if d["id"] == dev_id)


def _wire(layout, wire_id):
    return next(w for w in layout["wires"] if w["id"] == wire_id)


# ---------- correct drawings pass ----------

@pytest.mark.parametrize("ir, layout", [(RC_IR, RC_LAYOUT), (INV_IR, INV_LAYOUT)], ids=["rc", "inverter"])
def test_correct_drawing_passes(ir, layout):
    rep = verify(ir, layout)
    assert rep["ir_status"] == "pass", rep["summary"]
    assert rep["exact_match"] and rep["net_match_rate"] == 1.0
    assert rep["errors"] == []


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
    wp = [e for e in verify(INV_IR, lay)["errors"] if e["type"] == "wrong_pin"]
    assert wp and wp[0]["instance"] == "XM2" and wp[0]["pins"] == ["d", "s"]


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
    assert verify(bad, RC_LAYOUT)["ir_status"] == "unverifiable"


@pytest.mark.parametrize("mutate", [
    lambda l: l.update(layout_version="9"),
    lambda l: _wire(l, "w1").update({"from": [0.5, 10]}),
    lambda l: l["wires"].append({"id": "w1", "from": [0, 0], "to": [1, 1]}),
])
def test_bad_layout_is_unverifiable(mutate):
    rep = verify(RC_IR, _fault(RC_LAYOUT, mutate))
    assert rep["ir_status"] == "unverifiable" and not rep["exact_match"]


def test_ports_need_labels():
    ir = copy.deepcopy(INV_IR)
    ir["top"], ir["ports"] = "inv", ["in", "out"]
    rep = verify(ir, INV_LAYOUT)
    assert [e["net"] for e in rep["errors"] if e["type"] == "missing_port_label"] == ["in"]


def test_report_shape():
    rep = verify(RC_IR, RC_LAYOUT)
    assert rep["report_version"] == "0.1" and rep["svg_status"] == "unverifiable"
    assert rep["summary"].startswith("PASS")
