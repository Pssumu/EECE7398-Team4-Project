"""Tests for the initial placement (agents/place, proposal stage 3), the switch and clock rules it
shares with the rubric (agents/rubric/structure_lite.py) and the prototyping subset
(datasets/subsets/proto20.json). They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_place.py"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval import subsets  # noqa: E402
from agents.ir import NetRole, Side, pin_position, to_dict  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.place.initial import ground, plan  # noqa: E402
from agents.rubric.structure_lite import analyze, net_role, switches  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def _one(cid):
    n = read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))
    return n, analyze(n)


def _pins(n, lay):
    types = {d.id: d.type for d in n.devices}
    pl = {p.device: p for p in lay.placements}
    return lambda dev, pin: pin_position(pl[dev], types[dev], pin)


def test_place_is_plan_then_ground():
    for cid in ("ag-88", "ag-394", "ag-1038", "ag-1006"):
        n, s = _one(cid)
        assert to_dict(ground(n, plan(n, s))) == to_dict(place(n, s)), cid


def test_symmetric_block_is_one_mirror_image():
    """Razavi's ag-88: current sources outermost with their bias ports outside, diode loads inside,
    each input transistor under its diode load, the tail on the axis, V_b1 drawn three times."""
    n, s = _one("ag-88")
    lay = place(n, s)
    pin = _pins(n, lay)
    x = {p.device: pin(p.device, "D")[0] for p in lay.placements}           # channel line of each MOS
    axis = x["M1"]
    for a, b in (("M5", "M6"), ("M3", "M4"), ("M0", "M2")):
        assert x[a] + x[b] == 2 * axis, (a, b)                               # mirror images
    assert x["M5"] < x["M3"] == x["M0"] < axis                               # M0 hangs under M3
    assert pin("M5", "G")[0] < x["M5"] and pin("M6", "G")[0] > x["M6"]       # gates out, toward V_b1
    vb = sorted(p.x for p in lay.ports if p.net == "VB1")
    assert len(vb) == 3 and vb[0] < min(x.values()) and vb[-1] > max(x.values())
    assert ENV.metrics(n, ENV.route(n, lay))["crossings"] == 0


def test_switches_lie_flat_in_the_signal_path():
    """Razavi's ag-394: VIN -> M3 -> node with C0 -> M4 -> node with C1 -> VOUT, clocks above."""
    n, s = _one("ag-394")
    lay = place(n, s)
    pin = _pins(n, lay)
    pl = {p.device: p for p in lay.placements}
    for m in ("M3", "M4"):
        assert pl[m].rotation in (90, 270)
        (dx, dy), (sx, sy), (gx, gy) = pin(m, "D"), pin(m, "S"), pin(m, "G")
        assert dy == sy and gy < dy                                          # channel flat, gate up
    assert pl["M3"].x < pl["C0"].x < pl["M4"].x < pl["C1"].x
    ports = {p.net: p for p in lay.ports}
    assert ports["VIN1"].x < pl["M3"].x and ports["VOUT1"].x > pl["C1"].x
    assert ports["VOUT1"].y == pin("M4", "S")[1]                             # on the switch's line
    assert ports["VCLK1"].side is Side.TOP and ports["VCLK1"].y < pin("M3", "G")[1]
    m = ENV.metrics(n, ENV.route(n, lay))
    assert m["crossings"] == m["through_symbols"] == m["net_contacts"] == 0


def test_ground_end_down_also_without_a_supply():
    for cid in ("ag-389", "ag-394", "ag-386"):
        n, s = _one(cid)
        lay = place(n, s)
        pin = _pins(n, lay)
        for d in n.devices:
            if d.type.value == "capacitor":
                low = [p for p, net in d.pins.items() if net == "VSS"]
                high = [p for p in d.pins if p not in low]
                assert low and pin(d.id, low[0])[1] > pin(d.id, high[0])[1], (cid, d.id)


def test_which_clocked_mos_lie_flat():
    """Sampling switches lie flat; clocked devices stacked on another transistor stay upright."""
    want = {"ag-394": {"M3", "M4"}, "ag-386": {"M1", "M2"}, "ag-1038": {"M3", "M4"},
            "ag-496": {"M0", "M1", "M2", "M3"},               # passive mixer: switches between ports
            "ag-740": set(), "ag-568": set(),                 # latch and TSPC stacks
            "ag-500": set(), "ag-508": set(),                 # LO pairs on their RF device
            "ag-1039": set()}                                 # reset / feedback switches bridge lines
    for cid, flat in want.items():
        n, s = _one(cid)
        assert switches(n, s.net_roles) == flat, (cid, switches(n, s.net_roles))


def test_clock_names():
    for name in ("VCLK1", "VCLK2", "CK", "CKbar", "phi1", "VLATCH1", "VLO1", "LO+", "VLObar"):
        assert net_role(name) is NetRole.CLOCK, name
    assert net_role("vlow") is None and net_role("VB1") is NetRole.BIAS and net_role("VIN1") is NetRole.INPUT


def test_prototyping_subset():
    d = subsets.load("proto20")
    rows = d["circuits"]
    assert len(rows) == 20 and Counter(r["tier"] for r in rows) == Counter(easy=12, medium=4, hard=4)
    assert not {r["book"] for r in rows} & {"papers / other circuits", "Image2Net (papers / web)"}
    found = subsets.circuits("proto20")
    assert {rec["id"] for _, rec in found} == {r["id"] for r in rows}
    assert {rec["tier"] for _, rec in found if rec["id"] in {r["id"] for r in rows if r["tier"] == "hard"}} == {"hard"}



def _placed(cid):
    n, s = _one(cid)
    return n, s, place(n, s)


def test_straight_lines_shunts_parallel_parts_and_bridges():
    from agents.loop.recommend import bends, jogs
    # ag-394: the sampling capacitors' top pins on the switches' line, so no wire jogs
    n, s, lay = _placed("ag-394")
    routed = ENV.route(n, lay)
    assert sum(bends(w.points) for w in routed.wires) == 0 and not jogs(n, routed)
    # ag-413: L, C and R of each tank in parallel: their lower ends on one line
    n, s, lay = _placed("ag-413")
    pl = {q.device: q for q in lay.placements}
    dev = {d.id: d for d in n.devices}
    for tank in (("L0", "C0", "R0"), ("L1", "C1", "R1")):
        ends = {pin_position(pl[i], dev[i].type, pn)[1] for i in tank for pn, m in dev[i].pins.items() if m != "VDD"}
        assert len(ends) == 1, tank
    # ag-707: the coupling capacitor between the parts it joins, not after the output column
    n, s, lay = _placed("ag-707")
    pl = {q.device: q for q in lay.placements}
    assert pl["M0"].x < pl["C0"].x < pl["M17"].x
    # the jog check: the old ag-394 drawing (capacitors 3 units low) has three, all fixable
    n, s, lay = _placed("ag-394")
    for q in lay.placements:
        if q.device in ("C0", "C1"):
            q.y += 3
    for r in lay.rails:
        r.y += 3
    assert len(jogs(n, ENV.route(n, lay))) == 3

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
