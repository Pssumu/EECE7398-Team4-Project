"""IR v0 (ir_version 0.2): schema + cross-reference checks."""
# Copied from members/Zhaoting-Zhou/code/tests on 2026-12-03 (imports adapted to project/).
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # project/
import copy
import json
from pathlib import Path

import pytest

from netlist_ir import IRError, check, validate
from netlist_ir.parser import parse_file, parse_text

HERE = Path(__file__).parent
EXAMPLE = HERE / "data" / "netlist_ir" / "examples" / "hier_example.netlist.json"


def _example():
    return json.loads(EXAMPLE.read_text())


def _dev(ir, dev_id):
    return next(d for d in ir["devices"] if d["id"] == dev_id)


def test_parser_output_is_valid_ir():
    validate(parse_file(HERE / "data" / "netlist_ir" / "rc_divider.sp"))


def test_parser_value_and_warning():
    ir = parse_text("t\nR1 a 0 2.2kΩ\nC1 a 0 10fF\nR2 a 0 1k5\n")
    validate(ir)
    vals = {d["id"]: d["value"]["number"] for d in ir["devices"]}
    assert vals["R1"] == pytest.approx(2200)
    assert vals["C1"] == pytest.approx(1e-14)
    assert vals["R2"] is None
    assert [w["code"] for w in ir["warnings"]] == ["value_not_numeric"]


def test_source_without_value_is_zero():
    ir = parse_text("t\nV1 a 0\nR1 a 0 1k\n")
    validate(ir)
    assert _dev(ir, "V1")["value"] == {"raw": "", "number": 0.0}


def test_hand_written_example_is_valid():
    validate(_example())


def _break(fn):
    ir = _example()
    fn(ir)
    return ir


BROKEN = {
    "wrong ir_version": lambda ir: ir.update(ir_version="0.1"),
    "unknown top-level field": lambda ir: ir.update(extra=1),
    "mosfet missing bulk": lambda ir: _dev(ir, "X1.XM1")["pins"].pop("b"),
    "mosfet with bjt pin": lambda ir: _dev(ir, "X1.XM1")["pins"].update(c="VSS"),
    "mosfet polarity npn": lambda ir: _dev(ir, "X1.XM1").update(polarity="npn"),
    "mosfet without polarity": lambda ir: _dev(ir, "X1.XM1").pop("polarity"),
    "bjt polarity n": lambda ir: _dev(ir, "XQ1").update(polarity="n"),
    "resistor without value": lambda ir: _dev(ir, "X1.R1").pop("value"),
    "resistor with polarity": lambda ir: _dev(ir, "X1.R1").update(polarity="n"),
    "cccs without control": lambda ir: _dev(ir, "F1").pop("control"),
    "unknown device type": lambda ir: _dev(ir, "F1").update(type="vcvs"),
    "line 0": lambda ir: _dev(ir, "F1").update(line=0),
    "space in net name": lambda ir: _dev(ir, "F1")["pins"].update(n="V SS"),
    "empty net": lambda ir: ir["nets"].update(zz={"pins": []}),
    "bad role kind": lambda ir: ir["nets"]["VDD"].update(role={"kind": "power", "confidence": 1}),
    "confidence > 1": lambda ir: ir["nets"]["VDD"].update(role={"kind": "supply", "confidence": 2}),
    # cross-reference rules
    "pin missing from nets": lambda ir: ir["nets"]["s1"]["pins"].remove(["F1", "p"]),
    "net lists a pin devices do not have": lambda ir: ir["nets"]["VDD"]["pins"].append(["XQ1", "s"]),
    "pin moved to another net": lambda ir: _dev(ir, "F1")["pins"].update(n="mid"),
    "duplicate id by case": lambda ir: ir["devices"].append({**copy.deepcopy(_dev(ir, "F1")), "id": "f1"}),
    "nets not sorted": lambda ir: ir.update(nets=dict(reversed(list(ir["nets"].items())))),
    "port not a net": lambda ir: ir["ports"].append("nope"),
    "global not a net": lambda ir: ir["globals"].append("VCC"),
    "ports on flat file": lambda ir: ir.update(top=None),
    "hier id without subckt": lambda ir: _dev(ir, "X1.R1").update(subckt=None),
    "control not a vsource": lambda ir: _dev(ir, "F1").update(control="X1.R1"),
    "control missing": lambda ir: _dev(ir, "F1").update(control="Vnope"),
    "current_sense not 0 V": lambda ir: _dev(ir, "V__icm_sense_1")["value"].update(number=1.0),
    "warning names unknown device": lambda ir: ir["warnings"].append({"code": "x", "message": "m", "device": "Q9"}),
}


@pytest.mark.parametrize("name", sorted(BROKEN))
def test_broken_ir_is_rejected(name):
    ir = _break(BROKEN[name])
    assert check(ir), f"{name}: expected at least one problem"
    with pytest.raises(IRError):
        validate(ir)


def test_ground_rules():
    ir = parse_file(HERE / "data" / "netlist_ir" / "rc_divider.sp")
    ir["globals"] = []
    assert any("'0' is always global" in p for p in check(ir))

    ir = parse_text("t\nR1 a gnd 1k\n")
    ir["dialect"]["gnd_is_0"] = True
    assert any("gnd_is_0" in p for p in check(ir))


def test_dot_in_device_name_rejected_by_parser():
    from netlist_ir.parser import ParseError
    with pytest.raises(ParseError):
        parse_text("t\nR1.a a 0 1k\n")
