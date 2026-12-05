"""Tests for agents/spice.py, agents/eval/netlist_match.py and agents/eval/gallery_adapter.py.
Run:  python -m pytest tests   (or)   python tests/test_gallery_adapter.py"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval.gallery_adapter import MARKER_PINS, _marker_pin, _orientation, load_gallery  # noqa: E402
from agents.eval.netlist_match import same_circuit  # noqa: E402
from agents.ir import SYMBOLS, DeviceType, Placement, pin_position  # noqa: E402
from agents.spice import read_spice  # noqa: E402

AMP = """Common-source amplifier (title line)
* comment
.subckt cs vdd vss in out
M1 out in vss vss nmos w=1u
+ l=180n
R1 vdd out 10k $ load
.ends cs
.end
"""


def test_spice_reader():
    n = read_spice(AMP)
    assert n.name == "cs" and n.ports == ["vdd", "vss", "in", "out"]
    assert n.supply_nets == ["vdd"] and n.ground_nets == ["vss"]
    m1, r1 = n.devices
    assert (m1.type, m1.pins, m1.params, m1.model) == (
        DeviceType.NMOS, {"D": "out", "G": "in", "S": "vss", "B": "vss"}, {"w": "1u", "l": "180n"}, "nmos")
    assert (r1.type, r1.pins, r1.params) == (DeviceType.RESISTOR, {"P": "vdd", "N": "out"}, {"value": "10k"})
    q = read_spice("Q1 c b e npn\nI1 vdd n1 dc 1u", first_line_title=False).devices
    assert q[0].pins == {"C": "c", "B": "b", "E": "e"}
    assert q[1].pins == {"P": "vdd", "N": "n1"} and q[1].params == {"value": "dc 1u"}
    # 2026-12-03 (SHARED_WORK item 1, update points 3 and 4): a BJT substrate is refused instead of
    # being hidden in params, and an undefined subckt is refused instead of becoming a black box
    for bad in ("Q2 c b e 0 pnp", "X1 a b opamp"):
        try:
            read_spice(bad, first_line_title=False)
            raise AssertionError(f"accepted {bad!r}")
        except ValueError:
            pass
    flat = read_spice("X1 a b opamp", first_line_title=False, flatten=False).devices   # kept on request only
    assert flat[0].type is DeviceType.SUBCKT and flat[0].pins == {"p0": "a", "p1": "b"} and flat[0].model == "opamp"
    try:
        read_spice("M1 d g s b nmos\nE1 a b c d 10", first_line_title=False)
        raise AssertionError("unsupported element accepted")
    except ValueError:
        pass


def test_same_circuit_rules():
    a = read_spice(AMP)
    swapped = copy.deepcopy(a)
    swapped.devices[0].pins.update(D="vss", S="out")          # drain/source swapped
    assert same_circuit(a, swapped)
    body = copy.deepcopy(a)
    body.devices[0].pins["B"] = "out"                          # bulk differs
    assert same_circuit(a, body) and not same_circuit(a, body, bulk=True)
    moved = copy.deepcopy(a)
    moved.devices[0].pins["G"] = "out"                         # gate moved: another circuit
    assert not same_circuit(a, moved)
    renamed = read_spice(AMP.replace("vss", "0").replace(" in ", " vin ").replace("out", "x"))
    assert same_circuit(a, renamed)                            # names ignored, 0 = vss = ground


def _gallery_transform(dx, dy, rotation, mirror):
    """The gallery's own rule: mirror(rotate(local)), clockwise rotation, y down."""
    for _ in range(rotation // 90):
        dx, dy = -dy, dx
    if mirror in ("horizontal", "both"):
        dx = -dx
    if mirror in ("vertical", "both"):
        dy = -dy
    return dx, dy


def test_orientation_matches_gallery_rule():
    for rotation in (0, 90, 180, 270):
        for mirror in ("none", "horizontal", "vertical", "both"):
            inst = {"rotation": rotation, "mirror": mirror, "coordinate": [0, 0]}
            rot, mir = _orientation(inst)
            for dtype, spec in SYMBOLS.items():
                for pin, (dx, dy) in spec.pins.items():
                    assert pin_position(Placement("X", 0, 0, rot, mir), dtype, pin) == \
                        _gallery_transform(dx, dy, rotation, mirror), (dtype, pin, rotation, mirror)
            for kind, pins in MARKER_PINS.items():
                for pin, (dx, dy) in pins.items():
                    assert _marker_pin({**inst, "type": kind}, pin) == _gallery_transform(dx, dy, rotation, mirror)


def test_all_dataset_circuits():
    """Gallery drawing and SPICE netlist are the same circuit; touching pins coincide."""
    checked = 0
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            spice = read_spice(index.parent / rec["spice"])
            netlist, layout, report = load_gallery(ROOT / "datasets" / rec["gallery_entry"])
            assert same_circuit(spice, netlist), rec["id"]
            assert report.get("contacts not coinciding", 0) == 0, rec["id"]
            assert len(layout.placements) == len(netlist.devices), rec["id"]
            checked += 1
    print(f"  {checked} dataset circuits checked")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
