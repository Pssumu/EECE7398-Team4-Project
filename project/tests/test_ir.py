"""Tests for agents/ir.py.  Run:  python -m pytest tests   (or)   python tests/test_ir.py"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.examples import five_t_ota  # noqa: E402
from agents.ir import (  # noqa: E402
    DeviceType, Layout, Mirror, Netlist, Placement, Structure, Wire, bbox,
    check_layout, check_netlist, check_structure, from_dict, load_json, pin_position, save_json, to_dict,
)


def test_example_is_consistent():
    n, s, l = five_t_ota()
    assert check_netlist(n) == []
    assert check_structure(n, s) == []
    assert check_layout(n, l, s) == []


def test_round_trip_in_memory():
    for obj, cls in zip(five_t_ota(), (Netlist, Structure, Layout)):
        assert from_dict(cls, to_dict(obj)) == obj


def test_round_trip_on_disk():
    with tempfile.TemporaryDirectory() as tmp:
        for obj, cls, name in zip(five_t_ota(), (Netlist, Structure, Layout), ("n", "s", "l")):
            save_json(obj, Path(tmp) / f"{name}.json")
            assert load_json(cls, Path(tmp) / f"{name}.json") == obj


def test_nets_index():
    n, _, _ = five_t_ota()
    assert sorted(n.nets()["TAIL"]) == [("M1", "S"), ("M2", "S"), ("M5", "D")]


def test_pin_geometry():
    n, _, l = five_t_ota()
    # M3 is mirrored, so its gate is on the RIGHT, facing M4
    assert pin_position(l.placement("M3"), DeviceType.PMOS, "G") == (10, 4)
    assert pin_position(l.placement("M4"), DeviceType.PMOS, "G") == (10, 4)   # the two gates meet
    # PMOS source is on top (smaller y), NMOS source at the bottom
    # (the channel, with D and S, sits one unit right of the centre, as in the gallery's symbols)
    assert pin_position(l.placement("M4"), DeviceType.PMOS, "S") == (13, 2)
    assert pin_position(l.placement("M1"), DeviceType.NMOS, "S") == (7, 12)
    # 90 deg clockwise: drain (up, at x = +1) goes to the right (and y = +1)
    p = Placement("X", 0, 0, rotation=90)
    assert pin_position(p, DeviceType.NMOS, "D") == (2, 1)
    assert bbox(Placement("R", 0, 0, rotation=90), DeviceType.RESISTOR) == (-2, -1, 2, 1)


def test_checks_catch_errors():
    n, s, l = five_t_ota()
    missing = replace(l, placements=l.placements[:-1])
    assert any("not placed" in e for e in check_layout(n, missing))
    diagonal = replace(l, wires=[Wire("VOUT", [(0, 0), (3, 4)])])
    assert any("diagonal" in e for e in check_layout(n, diagonal))
    bad_group = replace(l, placements=[replace(l.placements[0], group="B9")] + l.placements[1:])
    assert any("unknown group" in e for e in check_layout(n, bad_group, s))
    bad_sym = replace(s, symmetry=[replace(s.symmetry[0], pairs=[("M1", "M3")])])
    assert any("different types" in e for e in check_structure(n, bad_sym))


def test_enums_serialise_as_strings():
    _, _, l = five_t_ota()
    d = to_dict(l)
    assert d["placements"][0]["mirror"] == "horizontal"
    assert from_dict(Layout, d).placements[0].mirror is Mirror.HORIZONTAL


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok ", t.__name__)
    print(f"{len(tests)} passed")
