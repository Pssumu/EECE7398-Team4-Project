"""Tests for stage 1's stand-in parser (agents/spice.py): hierarchy, errors, netlist.json.
Run:  python -m pytest tests   (or)   python tests/test_parser.py"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.ir import DeviceType, Netlist, load_json  # noqa: E402
from agents.spice import main, read_spice  # noqa: E402

INV = """* two inverters in a buffer, one inside a nand-like cell
.subckt inv in out vdd vss
Mp out in vdd vdd pmos
Mn out in vss vss nmos
.ends
.subckt cell a y vdd vss
X1 a m vdd vss inv
X2 m y vdd vss inv
Cm m vss 1f
.ends
.global VB
Xc IN OUT VDD 0 cell
R1 OUT VB 1k
"""


def test_flattened_hierarchy_with_spice_names():
    n = read_spice(INV)
    ids = sorted(d.id for d in n.devices)
    assert ids == ["R1", "Xc.Cm", "Xc.X1.Mn", "Xc.X1.Mp", "Xc.X2.Mn", "Xc.X2.Mp"]
    pins = {d.id: d.pins for d in n.devices}
    assert pins["Xc.X1.Mp"] == {"D": "Xc.m", "G": "IN", "S": "VDD", "B": "VDD"}     # inner net prefixed
    assert pins["Xc.X2.Mn"]["D"] == "OUT" and pins["Xc.X2.Mn"]["S"] == "0"           # ports tied, ground kept
    assert pins["Xc.Cm"] == {"P": "Xc.m", "N": "0"} and pins["R1"]["N"] == "VB"
    paths = [(i.path, i.subckt) for i in n.hierarchy]
    assert paths == [("Xc", "cell"), ("Xc.X1", "inv"), ("Xc.X2", "inv")]           # outer first
    assert n.hierarchy[0].ports == {"a": "IN", "y": "OUT", "vdd": "VDD", "vss": "0"}
    assert n.hierarchy[0].devices == ["Xc.Cm"] and n.hierarchy[1].devices == ["Xc.X1.Mp", "Xc.X1.Mn"]
    assert n.supply_nets == ["VDD"] and n.ground_nets == ["0"]
    flat = read_spice(INV, flatten=False)
    assert [d.type for d in flat.devices] == [DeviceType.SUBCKT, DeviceType.RESISTOR] and not flat.hierarchy


def test_the_root_subckt_and_black_boxes():
    only_subckts = "* t\n.subckt inv in out vdd vss\nMp out in vdd vdd pmos\n.ends\n" \
                   ".subckt top a b vdd vss\nX1 a b vdd vss inv\nX9 a b opamp\n.ends\n"
    # 2026-12-03 (SHARED_WORK item 1, update point 3): an undefined subckt (opamp) is an error, not a black box
    try:
        read_spice(only_subckts)
        raise AssertionError("undefined subckt accepted")
    except ValueError as e:
        assert "opamp" in str(e)
    n = read_spice(only_subckts.replace("X9 a b opamp\n", ""))
    assert n.name == "top" and n.ports == ["a", "b", "vdd", "vss"]
    assert {d.id: d.type for d in n.devices} == {"X1.Mp": DeviceType.PMOS}


def test_local_rail_names_are_not_merged_with_the_top():
    """SHARED_WORK item 1, update point 2: a subckt-local vss is X1.vss, not the top-level vss."""
    text = "* t\n.subckt cell a\nM1 a a vss vss nmos\n.ends\nX1 in cell\nR1 in vss 1k\nV1 vdd 0 1\n"
    pins = {d.id: d.pins for d in read_spice(text).devices}
    assert pins["X1.M1"]["S"] == "X1.vss" and pins["R1"]["N"] == "vss"
    glob = "* t\n.global vss\n.subckt cell a\nM1 a a vss vss nmos\n.ends\nX1 in cell\nR1 in vss 1k\n"
    assert {d.id: d.pins for d in read_spice(glob).devices}["X1.M1"]["S"] == "vss"   # .global joins scopes


def test_errors_name_the_line():
    for text, needle in [("* t\nR1 a b 1k\nE1 a b c d 2\n", "line 3"),
                         ("* t\n.subckt inv in out\nR1 in out 1\n.ends\nX1 a inv\n", "1 nodes for subckt inv"),
                         ("* t\n.subckt s a\nX1 a s\n.ends\nX0 n s\n", "contains itself")]:
        try:
            read_spice(text)
        except ValueError as e:
            assert needle in str(e), (needle, str(e))
        else:
            raise AssertionError(f"no error for {needle}")


def test_netlist_json_round_trip_and_command_line():
    with tempfile.TemporaryDirectory() as tmp:
        sp, js = Path(tmp) / "buf.sp", Path(tmp) / "netlist.json"
        sp.write_text(INV, encoding="utf-8")
        assert main([str(sp), "-o", str(js)]) == 0
        back = load_json(Netlist, js)
        n = read_spice(sp)
        assert [(d.id, d.type, d.pins) for d in back.devices] == [(d.id, d.type, d.pins) for d in n.devices]
        assert [(i.path, i.ports, i.devices) for i in back.hierarchy] == [(i.path, i.ports, i.devices) for i in n.hierarchy]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
