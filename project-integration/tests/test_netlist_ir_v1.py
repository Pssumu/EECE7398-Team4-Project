"""The 0.2 parser at the v1 capability matrix, and the adapter to agents/ir.py (2026-12-03).

Rules: members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1; docs/contracts/netlist_dialects.md.
Run:  python -m pytest tests"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.ir import SCHEMA_VERSION, DeviceType, to_dict  # noqa: E402
from netlist_ir import ParseError, check, parse_file, parse_text  # noqa: E402
from netlist_ir.adapter import AdapterError, to_netlist  # noqa: E402

DATA = ROOT / "tests" / "data" / "netlist_ir"
FIXTURES = ROOT.parent / "members" / "Zhaoting-Zhou" / "fixtures"


def _dev(ir, dev_id):
    return next(d for d in ir["devices"] if d["id"] == dev_id)


# ----------------------------------------------------------------------------- parser

def test_hand_flattened_example_is_reproduced_exactly():
    got = parse_file(DATA / "examples" / "hier_example.sp")
    assert got == json.loads((DATA / "examples" / "hier_example.netlist.json").read_text())


@pytest.mark.parametrize("path", sorted((DATA / "samples").glob("*.spi")), ids=lambda p: p.stem)
def test_every_analog_canvas_sample_parses(path):
    ir = parse_file(path)                                # dialect doc section 4: all 12 parse
    assert check(ir) == []


def test_every_dataset_netlist_parses():
    files = sorted(ROOT.glob("datasets/*/spice/*.sp"))
    assert len(files) == 189
    for f in files:
        assert check(parse_file(f)) == [], f.name


@pytest.mark.skipif(not FIXTURES.exists(), reason="shared fixtures not present")
@pytest.mark.parametrize("circuit", ["five_t_ota", "ok_body"])
def test_parser_regenerates_the_fixture_truth(circuit):
    """Item 3 decision 2: the hand-written 0.2 truth is now produced by the parser, unchanged."""
    ok = FIXTURES / circuit / "ok"
    assert parse_file(ok / "netlist.sp") == json.loads((ok / "netlist.json").read_text())


def test_flattening_scopes_and_bindings():
    ir = parse_text("t\n.global VB\n.subckt cell a y vss\nR1 a n1 1k\nR2 n1 y 1k\nR3 y VB 1\nC1 y vss 1p\n.ends\n"
                    ".subckt top IN OUT VSS\nX1 IN m VSS cell\nX2 m OUT VSS cell\n.ends\n")
    assert ir["top"] == "top" and ir["ports"] == ["IN", "OUT", "VSS"] and ir["globals"] == ["VB"]
    assert _dev(ir, "X1.R1")["pins"] == {"p": "IN", "n": "X1.n1"}        # local net prefixed
    assert _dev(ir, "X2.R2")["pins"] == {"p": "X2.n1", "n": "OUT"}       # port bound, not merged by name
    assert _dev(ir, "X1.C1")["pins"]["n"] == "VSS"                       # bound through the port
    assert _dev(ir, "X2.R3")["pins"]["n"] == "VB" and _dev(ir, "X1.R1")["subckt"] == "cell"
    assert "X1.n1" in ir["nets"] and "X2.n1" in ir["nets"] and "n1" not in ir["nets"]


def test_local_rail_name_is_not_the_top_net():
    ir = parse_text("t\n.subckt cell a\nR1 a vss 1k\n.ends\n.subckt top a vss\nX1 a cell\nR2 a vss 1\n.ends\n")
    assert _dev(ir, "X1.R1")["pins"]["n"] == "X1.vss" and _dev(ir, "R2")["pins"]["n"] == "vss"


def test_mos_and_bjt_lines_and_polarity():
    ir = parse_text("t\n.model qn NPN()\nM1 d g s b nmos4 w=1u\nM2 d g s b pmos4\nM3 d g s b mystery\n"
                    "Q1 c b e qn\nQ2 c b e pnp 2\nQ3 c b e sub pnp\nD1 a k diode\n")
    assert [_dev(ir, m)["polarity"] for m in ("M1", "M2", "M3")] == ["n", "p", "unknown"]
    assert _dev(ir, "M1")["pins"] == {"d": "d", "g": "g", "s": "s", "b": "b"} and _dev(ir, "M1")["params"] == {"w": "1u"}
    assert _dev(ir, "Q1")["polarity"] == "npn" and _dev(ir, "Q2")["params"] == {"area": "2"}
    assert _dev(ir, "Q3")["pins"]["s"] == "sub"
    assert [w["code"] for w in ir["warnings"]] == ["model_not_defined"]   # diode without .model
    assert check(ir) == []


def test_sky130_cells_and_multiplicity():
    ir = parse_text("t\nXM1 d g s b sky130_fd_pr__nfet_01v8 l=0.15 w=1 m=3\n"
                    "XQ1 c b e sky130_fd_pr__pnp_05v5_W0p68L0p68\nXQ2 c b e s sky130_fd_pr__npn_05v5_W1p00L1p00\n")
    m = _dev(ir, "XM1")
    assert (m["type"], m["polarity"], m["multiplicity"], m["params"]["m"]) == ("mosfet", "n", 3, "3")
    assert _dev(ir, "XQ1")["pins"] == {"c": "c", "b": "b", "e": "e"} and "s" in _dev(ir, "XQ2")["pins"]


def test_values_missing_or_exact():
    ir = parse_text("t\nR1 a b\nC1 a b 100u\n")
    assert _dev(ir, "R1")["value"] == {"raw": "", "number": None}
    assert _dev(ir, "C1")["value"]["number"] == 1e-4                     # not 9.999999999999999e-05
    assert [w["code"] for w in ir["warnings"]] == ["value_missing"]


def test_unused_port_is_dropped_with_a_warning():
    ir = parse_text("t\n.subckt top a b c\nR1 a b 1k\n.ends\n")
    assert ir["ports"] == ["a", "b"] and ir["warnings"][0]["code"] == "unused_port"


@pytest.mark.parametrize("text, code", [
    ("t\nX1 a b opamp\n", "unknown_subckt"),
    ("t\n.subckt s a\nX1 a s\n.ends\n", "ambiguous_top"),                 # only subckt instantiates itself
    ("t\n.subckt a p\nR1 p 0 1\n.ends\n.subckt b p\nR1 p 0 1\n.ends\n", "ambiguous_top"),
    ("t\n.subckt u p\nR1 p 0 1\n.ends\nR1 a 0 1\n", "unused_subckt"),
    ("t\nV1 a 0 1\nR1 a gnd 1k\n", "ground_alias"),
    ("t\n.subckt c a\nR1 a n1 1\n.ends\nX1 q c\nR2 X1.n1 q 1\n", "net_name_collision"),
])
def test_refused_with_a_reason(text, code):
    with pytest.raises(ParseError) as e:
        parse_text(text)
    assert e.value.code == code


def test_name_collision_and_nesting_and_ends():
    for text in ("t\n.subckt a p\n.subckt b q\n.ends\n.ends\n",          # nested definition
                 "t\n.subckt a p\nR1 p 0 1\n.ends b\n",                  # .ends name does not match
                 "t\n.subckt a p\nR1 p 0 1\n",                           # no .ends
                 "t\nF1 a b Vx 2\n",                                     # control not a source
                 "t\n.subckt a p q\nR1 p q 1\n.ends\nX1 n1 a\n"):        # node count
        with pytest.raises(ParseError):
            parse_text(text)


# ----------------------------------------------------------------------------- checker additions

def test_checker_refuses_0_and_gnd_and_foreign_control():
    ir = parse_text("t\nV1 a 0 1\nR1 a b 1k\n")
    bad = json.loads(json.dumps(ir))
    bad["nets"]["gnd"] = bad["nets"].pop("b")
    bad["devices"][1]["pins"]["n"] = "gnd"
    bad["nets"] = dict(sorted(bad["nets"].items()))
    assert any("gnd_is_0 is false" in p for p in check(bad))
    hier = json.loads((DATA / "examples" / "hier_example.netlist.json").read_text())
    f1 = _dev(hier, "F1")
    f1["control"] = "V__icm_sense_1"
    assert check(hier) == []
    sense = _dev(hier, "V__icm_sense_1")
    sense["id"] = "X1.Vs"
    for n in hier["nets"].values():
        n["pins"] = sorted([["X1.Vs" if d == "V__icm_sense_1" else d, p] for d, p in n["pins"]])
    f1["control"] = "X1.Vs"
    sense["subckt"] = "amp"
    assert any("same hierarchy scope" in p for p in check(hier))


# ----------------------------------------------------------------------------- adapter

@pytest.mark.skipif(not FIXTURES.exists(), reason="shared fixtures not present")
@pytest.mark.parametrize("circuit", ["five_t_ota", "ok_body"])
def test_adapter_regenerates_the_fixture_ir01(circuit):
    ok = FIXTURES / circuit / "ok"
    n = to_netlist(parse_file(ok / "netlist.sp"))
    assert {"schema_version": SCHEMA_VERSION, **to_dict(n)} == json.loads((ok / "netlist.ir.json").read_text())


def test_adapter_refuses_what_v1_cannot_draw():
    for name, code, dev in (("ar-3999", "bjt_substrate", "XQ1"), ("i2n-1040", "unsupported_type", "J1"),
                            ("i2n-236", "unsupported_type", "F1")):
        with pytest.raises(AdapterError) as e:
            to_netlist(parse_file(DATA / "samples" / f"{name}.spi"))
        p = e.value.problems[0]
        assert (p["code"], p["device"]) == (code, dev) and p["line"] >= 1
    with pytest.raises(AdapterError) as e:
        to_netlist(parse_text("t\nM1 d g s b mystery\n"))
    assert e.value.problems[0]["code"] == "unknown_polarity"
    with pytest.raises(AdapterError):
        to_netlist({"ir_version": "0.1"})


def test_adapter_rails_come_from_role_hints_and_nets_are_not_merged():
    ir = parse_text("t\n.subckt top VDD VSS gnd out\nM1 out out VSS VSS nmos\nR1 VDD out 1k\nR2 gnd out 1k\n.ends\n")
    n = to_netlist(ir)
    assert n.supply_nets == ["VDD"] and n.ground_nets == ["VSS", "gnd"]      # two ground nets, both kept
    assert {d.id: d.pins for d in n.devices}["R2"]["P"] == "gnd"
    assert n.devices[0].type is DeviceType.NMOS and n.devices[0].pins["B"] == "VSS"


def test_adapter_keeps_the_hierarchy():
    n = to_netlist(parse_file(DATA / "samples" / "ag-1605.spi"))
    assert [(i.path, i.subckt) for i in n.hierarchy] == [("X1", "opamp")]
    assert "X1.XM1" in n.hierarchy[0].devices and n.supply_nets == ["VDD"] and n.ground_nets == ["VSS"]


def test_every_dataset_netlist_adapts():
    for f in sorted(ROOT.glob("datasets/*/spice/*.sp")):
        to_netlist(parse_file(f))
