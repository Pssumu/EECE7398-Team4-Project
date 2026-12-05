"""Tests for stage 6's strict verification: the netlist read back from the drawing (agents/verify).
They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_verify.py"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.ir import Wire  # noqa: E402
from agents.loop.mocks import MockEnv, visible_pins  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402
from agents.verify import Fallback, compare, to_spice, typed_match, verify, verify_drawing  # noqa: E402

ENV = MockEnv()


def _routed(cid):
    n = read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))
    return n, ENV.route(n, place(n, analyze(n)))


def test_a_clean_drawing_reads_back_as_the_original():
    n, lay = _routed("ag-142")
    rep = verify_drawing(n, lay)
    assert rep.ok and not rep.mismatches
    orig = {d.id: d.pins for d in n.devices}
    for d in rep.drawn.devices:                      # every pin on its own net, under its own name
        for pin, net in d.pins.items():
            if pin != "B":
                assert net == orig[d.id][pin], (d.id, pin)
    assert "M0 " in to_spice(rep.drawn)


def test_open_short_and_crossing():
    n, lay = _routed("ag-142")
    pins = visible_pins(n, lay)
    # a net's wires taken out: drawn in pieces
    net = next(w.net for w in lay.wires if len(pins.get(w.net, [])) >= 2)
    cut = copy.deepcopy(lay)
    cut.wires = [w for w in cut.wires if w.net != net]
    rep = verify_drawing(n, cut)
    assert any(m.kind == "open" and m.nets == [net] for m in rep.mismatches)
    assert not ENV.verify(n, cut).ok
    # a wire ending on another net's pin: a short, blamed on the routing, with the place
    a, b = sorted(k for k, v in pins.items() if len(v) >= 2)[:2]
    pa, pb = pins[a][0][2], pins[b][0][2]
    bad = copy.deepcopy(lay)
    bad.wires.append(Wire(a, [pa, (pa[0], pb[1]), pb]))
    rep = verify_drawing(n, bad)
    sh = [m for m in rep.mismatches if m.kind == "short"]
    assert sh and set(sh[0].nets) >= {a, b} and sh[0].where is not None
    v = ENV.verify(n, bad)
    assert v.ok and v.shorts >= 1                     # shorts are counted, not an open
    # two wires crossing at a point that is an end of neither: not joined
    x = copy.deepcopy(lay)
    x.wires += [Wire("XA", [(-40, -40), (-30, -40)]), Wire("XB", [(-35, -45), (-35, -35)])]
    assert verify_drawing(n, x).counts()["short"] == 0


def test_pins_on_one_point_blame_the_placement():
    n, lay = _routed("ag-142")
    pins = visible_pins(n, lay)
    (da, pa_name, pa), (db, pb_name, pb) = pins["VIN1"][0], next(p for k, v in pins.items() if k != "VIN1" for p in v)
    moved = copy.deepcopy(lay)
    q = next(p for p in moved.placements if p.device == db)
    q.x += pa[0] - pb[0]
    q.y += pa[1] - pb[1]
    rep = verify_drawing(n, ENV.route(n, moved))
    assert any(m.kind == "short" and m.stage == "placement" for m in rep.mismatches)


def test_typed_match_keeps_types_and_pin_roles():
    n, lay = _routed("ag-142")
    same = typed_match(n, n)
    assert same.same and same.mapping == {d.id: d.id for d in n.devices}
    # every name changed: still the same circuit, found by the graph search alone
    rn = {net: f"n{k}" for k, net in enumerate(sorted({x for d in n.devices for x in d.pins.values()}))}
    renamed = copy.deepcopy(n)
    renamed.supply_nets = [rn.get(x, x) for x in n.supply_nets]
    renamed.ground_nets = [rn.get(x, x) for x in n.ground_nets]
    for k, d in enumerate(renamed.devices):
        d.id = f"X{k}"
        d.pins = {p: rn[x] for p, x in d.pins.items()}
    r = typed_match(n, renamed)
    assert r.same and set(r.mapping) == {d.id for d in n.devices}
    # a MOS with drain and source swapped is a different drawing of the circuit
    m = next(d for d in renamed.devices if d.type.value == "nmos" and d.pins["D"] != d.pins["S"])
    m.pins["D"], m.pins["S"] = m.pins["S"], m.pins["D"]
    assert not typed_match(n, renamed).same
    # a short (two nets drawn as one) changes the net count
    shorted = copy.deepcopy(n)
    a, b = sorted({x for d in n.devices for x in d.pins.values()} - set(n.supply_nets) - set(n.ground_nets))[:2]
    for d in shorted.devices:
        d.pins = {p: (a if x == b else x) for p, x in d.pins.items()}
    r = typed_match(n, shorted)
    assert not r.same and "short" in r.reason


def test_verify_feedback_compare_and_fallback():
    n, lay = _routed("ag-142")
    v = verify(n, lay)
    assert v.ok and v.exact and not v.feedback and ENV.verify(n, lay).exact
    cut = copy.deepcopy(lay)
    pins = visible_pins(n, lay)
    net = next(w.net for w in lay.wires if len(pins.get(w.net, [])) >= 2)
    cut.wires = [w for w in cut.wires if w.net != net]
    bad = verify(n, cut)
    assert not bad.ok and not bad.exact and bad.feedback.get("routing")
    # the proposal's metric comparison
    assert compare({"crossings": 2}, {"crossings": 1})[0].startswith("crossings 1 at the baseline")
    assert compare({"crossings": 1}, {"crossings": 1}, {"crossings": 0})
    assert not compare({"crossings": 1, "wire_length": 105}, {"crossings": 1, "wire_length": 100})
    # a stage output that fails goes back to the stage's input, then to the baseline after the limit
    fb = Fallback(limit=2)
    assert fb.choose("L1", lay, v, lay, v, lay) is lay and fb.fallbacks == 0
    base, start = copy.deepcopy(lay), copy.deepcopy(lay)
    assert fb.choose("L1", cut, bad, start, v, base) is start and fb.fallbacks == 1
    assert fb.choose("L2", cut, bad, start, v, base) is base and fb.fallbacks == 2


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
