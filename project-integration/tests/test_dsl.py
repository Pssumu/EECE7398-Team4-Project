"""Tests for the edit language (agents/dsl).  Run:  python -m pytest tests   (or)   python tests/test_dsl.py"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.dsl import EditError, apply, apply_one, describe_ops, edit_to_dict, parse_edit  # noqa: E402
from agents.dsl.geometry import channel_x, gate_side  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.ir import DeviceType, Layout, Mirror, NetLabel, Placement, PortStyle, Wire, pin_position  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402


def ota():
    n, _, l = five_t_ota()
    return n, l, analyze(n)


def rejects(edit, n, l, s, words):
    try:
        apply_one(edit, n, l, s)
    except EditError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f"accepted: {edit}")


def test_parser():
    e = parse_edit({"op": "flip", "device": "M1", "direction": "vertical"})
    assert edit_to_dict(e) == {"op": "FLIP", "device": "M1", "direction": "vertical"}
    for bad, words in [({"device": "M1"}, '"op"'), ({"op": "TELEPORT"}, "unknown op"),
                       ({"op": "FLIP", "device": "M1"}, "missing field"),
                       ({"op": "FLIP", "device": "M1", "direction": "up"}, "not one of"),
                       ({"op": "FLIP", "device": "M1", "direction": "vertical", "x": 3}, "unknown field"),
                       ({"op": "MOVE", "items": ["M1"], "dx": 1.5}, "integer"),
                       ({"op": "MOVE", "items": ["M1"], "dx": 500}, "limited"),
                       ({"op": "STACK", "devices": ["M1", "M3"], "pitch": 99}, "pitch"),
                       ({"op": "SHOW_BODY", "device": "M1", "show": "yes"}, "true or false")]:
        try:
            parse_edit(bad)
            raise AssertionError(bad)
        except EditError as err:
            assert words in str(err), (bad, str(err))
    assert len(describe_ops().splitlines()) == 15


def test_move_align_space():
    n, l, s = ota()
    out = apply_one({"op": "MOVE", "items": ["M5", "port:BIAS"], "dx": 2, "dy": 1}, n, l, s)
    assert (out.placement("M5").x, out.placement("M5").y) == (11, 17)
    assert [(p.x, p.y) for p in out.ports if p.net == "BIAS"] == [(2, 17)]
    rejects({"op": "MOVE", "items": ["port:NOPE"], "dx": 1}, n, l, s, "no port")
    out = apply_one({"op": "MOVE", "items": ["rail:VDD"], "dy": -2}, n, l, s)
    assert out.rails[0].y == -2
    out = apply_one({"op": "ALIGN", "devices": ["M1", "M5"], "axis": "row"}, n, l, s)
    assert out.placement("M5").y == out.placement("M1").y
    out = apply_one({"op": "ALIGN", "devices": ["M1", "M5"], "axis": "column"}, n, l, s)
    assert channel_x(out.placement("M5"), DeviceType.NMOS) == channel_x(out.placement("M1"), DeviceType.NMOS)
    rejects({"op": "ALIGN", "devices": ["M1", "M2"], "axis": "row"}, n, l, s, "changes nothing")
    rejects({"op": "ALIGN", "devices": ["M1", "M2"], "axis": "row", "ref": "M5"}, n, l, s, "not one of")
    out = apply_one({"op": "SPACE", "devices": ["M3", "M1", "M5"], "axis": "y", "pitch": 5}, n, l, s)
    assert [out.placement(i).y for i in ("M3", "M1", "M5")] == [4, 9, 14]


def test_flip_rotate_swap():
    n, l, s = ota()
    out = apply_one({"op": "FLIP", "device": "M1", "direction": "vertical"}, n, l, s)
    p = out.placement("M1")
    assert pin_position(p, DeviceType.NMOS, "S")[1] < pin_position(p, DeviceType.NMOS, "D")[1]   # upside down
    out = apply_one({"op": "ROTATE", "device": "M5", "degrees": 90}, n, l, s)
    assert out.placement("M5").rotation == 90
    out = apply_one({"op": "SWAP", "a": "M1", "b": "M2"}, n, l, s)
    assert (out.placement("M1").x, out.placement("M1").mirror) == (14, Mirror.HORIZONTAL)
    rejects({"op": "SWAP", "a": "M1", "b": "M3"}, n, l, s, "nmos")       # different types


def test_mirror_needs_a_symmetric_pair():
    n, l, s = ota()
    broken = apply_one({"op": "FLIP", "device": "M2", "direction": "horizontal"}, n, l, s)   # gate now inward
    assert gate_side(broken.placement("M2"), DeviceType.NMOS) == -1
    out = apply_one({"op": "MIRROR", "a": "M1", "b": "M2", "gates": "outward"}, n, broken, s)
    assert gate_side(out.placement("M1"), DeviceType.NMOS) == -1 and gate_side(out.placement("M2"), DeviceType.NMOS) == 1
    # MIRROR keeps each device's drain/source line where it is (FLIP turned M2 about its centre: 13 -> 15)
    assert channel_x(out.placement("M2"), DeviceType.NMOS) == channel_x(broken.placement("M2"), DeviceType.NMOS) == 15
    rejects({"op": "MIRROR", "a": "M1", "b": "M5"}, n, l, s, "not mark")
    rejects({"op": "MIRROR", "a": "M1", "b": "M3"}, n, l, s, "different device types")
    rejects({"op": "MIRROR", "a": "M1", "b": "M2"}, n, l, None, "needs the circuit structure")


def test_stack_order_place_bias():
    n, l, s = ota()
    out = apply_one({"op": "STACK", "devices": ["M3", "M1", "M5"], "pitch": 6}, n, l, s)
    assert [out.placement(i).y for i in ("M3", "M1", "M5")] == [4, 10, 16]
    assert len({channel_x(out.placement(i), n.device(i).type) for i in ("M3", "M1", "M5")}) == 1
    rejects({"op": "STACK", "devices": ["M3", "M2"]}, n, l, s, "not in series")
    rejects({"op": "ORDER_STAGES", "order": ["S1", "S2"]}, n, l, s, "each stage once")
    rejects({"op": "PLACE_BIAS", "side": "left"}, n, l, s, "no auxiliary")
    # a circuit with two stages and a bias branch
    n2 = read_spice("""t
M1 x vin vss vss nmos
R1 vdd x
M2 out x vss vss nmos
R2 vdd out
M3 vb vb vss vss nmos
R3 vdd vb
.end""")
    s2 = analyze(n2)
    assert [st.devices for st in s2.stages] == [["M1", "R1"], ["M2", "R2"]] and s2.bias_devices == ["M3", "R3"]
    l2 = Layout("t", [Placement("M1", 10, 6), Placement("R1", 11, 0, 0), Placement("M2", 0, 6), Placement("R2", 1, 0),
                      Placement("M3", 5, 6), Placement("R3", 6, 0)])
    out = apply_one({"op": "ORDER_STAGES", "order": ["S1", "S2"]}, n2, l2, s2)
    assert out.placement("M1").x < out.placement("M2").x
    out = apply_one({"op": "PLACE_BIAS", "side": "right"}, n2, l2, s2)
    assert out.placement("M3").x > max(out.placement(i).x for i in ("M1", "M2"))


def test_labels_ports_body():
    n, l, s = ota()
    out = apply_one({"op": "NAME", "net": "TAIL"}, n, l, s)
    assert [lb.net for lb in out.labels] == ["TAIL"]
    rejects({"op": "NAME", "net": "TAIL"}, n, out, s, "already named")
    rejects({"op": "NAME", "net": "NOPE"}, n, l, s, "unknown net")
    # a name label on a pin travels with its device (NAME put TAIL's label on M1's source pin)
    assert (out.labels[0].x, out.labels[0].y) == pin_position(l.placement("M1"), DeviceType.NMOS, "S")
    moved = apply_one({"op": "MOVE", "items": ["M1"], "dx": 3}, n, out, s)
    assert (moved.labels[0].x, moved.labels[0].y) == (out.labels[0].x + 3, out.labels[0].y)
    assert apply_one({"op": "MOVE", "items": ["M5"], "dx": 3}, n, out, s).labels == out.labels   # not M5's pin
    out = apply_one({"op": "LABELIZE", "net": "N1"}, n, l, s)
    assert sorted((lb.x, lb.y) for lb in out.labels) == sorted(
        {pin_position(l.placement(i), n.device(i).type, p) for i, p in (("M1", "D"), ("M3", "D"), ("M3", "G"), ("M4", "G"))})
    rejects({"op": "LABELIZE", "net": "VDD"}, n, l, s, "supply and ground")
    out = apply_one({"op": "SET_PORT_STYLE", "net": "BIAS", "style": "filled"}, n, l, s)
    assert [p.style for p in out.ports if p.net == "BIAS"] == [PortStyle.FILLED]
    out = apply_one({"op": "SHOW_BODY", "device": "M1", "show": True}, n, l, s)
    assert out.placement("M1").show_body is True
    rejects({"op": "SHOW_BODY", "device": "M9", "show": True}, n, l, s, "unknown device")


def test_wires_and_connectivity():
    n, l, s = ota()
    wired = copy.deepcopy(l)
    wired.wires = [Wire("N1", [(7, 2), (7, 0)]), Wire("TAIL", [(7, 12), (13, 12)])]
    before = copy.deepcopy(n)
    assert apply_one({"op": "MOVE", "items": ["M5"], "dx": 1}, n, wired, s).wires == []       # router must rerun
    assert len(apply_one({"op": "NAME", "net": "TAIL"}, n, wired, s).wires) == 2              # style edit keeps them
    assert [w.net for w in apply_one({"op": "LABELIZE", "net": "N1"}, n, wired, s).wires] == ["TAIL"]
    assert n == before                                                                        # netlist never touched


def test_batches():
    n, l, s = ota()
    edits = [{"op": "FLIP", "device": "M1", "direction": "vertical"}, {"op": "FLIP", "device": "M9", "direction": "vertical"}]
    res = apply(edits, n, l, s)
    assert len(res.applied) == 1 and len(res.rejected) == 1 and "unknown device" in res.rejected[0][1]
    res = apply(edits, n, l, s, atomic=True)
    assert res.applied == [] and res.layout == l                                              # all or nothing


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
