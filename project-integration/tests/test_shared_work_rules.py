"""2026-12-03 rule changes in Alessio's stages (members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md):
the shared junction rule (item 2), T needs a dot, ports must touch their net, MOS body B + M1,
rails from role hints, strict load_json (item 1 update points 5, 6, 8).
Run:  python -m pytest tests"""
import copy
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.examples import five_t_ota  # noqa: E402
from agents.ir import (DeviceType, IRFormatError, Layout, Netlist, Placement, PortPlacement, Rail,  # noqa: E402
                       Side, Wire, load_json, save_json)
from agents.junctions import junctions  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze, rails  # noqa: E402
from agents.verify import verify, verify_drawing  # noqa: E402
from agents.verify.extract import hidden_bodies  # noqa: E402
from netlist_ir import parse_text  # noqa: E402
from netlist_ir.adapter import to_netlist  # noqa: E402

ENV = MockEnv()


def _routed():
    n, _, lay = five_t_ota()
    for p in lay.placements:
        p.show_body = False                      # every body on its default rail (VSS / VDD)
    return n, ENV.route(n, lay)


# ----------------------------------------------------------------------------- junctions

def test_shared_junction_rule():
    n, _, _ = five_t_ota()
    lay = Layout("j", [], wires=[Wire("A", [(0, 0), (10, 0)]), Wire("A", [(5, 0), (5, 5)]),      # T -> dot
                                 Wire("B", [(20, 0), (25, 0)]), Wire("B", [(25, 0), (25, 5)]),    # corner
                                 Wire("C", [(30, 0), (40, 0)]), Wire("D", [(35, -5), (35, 5)]),   # crossing
                                 Wire("E", [(50, 0), (55, 0)]), Wire("E", [(55, 0), (60, 0)]),    # split line
                                 Wire("F", [(70, 0), (80, 0)]), Wire("F", [(75, 0), (75, 5)]),   # 4-way:
                                 Wire("F", [(75, 0), (75, -5)])])                                 # one dot
    assert junctions(n, lay) == [(5, 0), (75, 0)]


def test_clean_drawing_still_reads_back_exactly():
    n, lay = _routed()
    v = verify(n, lay)
    assert v.ok and v.exact, v.feedback


# ----------------------------------------------------------------------------- T needs a dot

def test_t_without_dot_is_not_joined_but_reported():
    n, lay = _routed()
    # a VOUT wire ending on the middle of the INP wire: no dot (different nets), so not joined
    inp = next(w for w in lay.wires if w.net == "INP" and len(w.points) >= 2)
    (x0, y0), (x1, y1) = inp.points[0], inp.points[1]
    mid = ((x0 + x1) // 2, (y0 + y1) // 2)
    if mid in (tuple(inp.points[0]), tuple(inp.points[1])):
        pytest.skip("INP wire too short for a mid point")
    bad = copy.deepcopy(lay)
    step = (0, -3) if y0 == y1 else (-3, 0)
    bad.wires.append(Wire("VOUT", [(mid[0] + step[0], mid[1] + step[1]), mid]))
    rep = verify_drawing(n, bad, dots=junctions(n, lay))     # the dots of the clean drawing only
    t = [m for m in rep.mismatches if "without a junction dot" in m.hint]
    assert t and set(t[0].nets) == {"INP", "VOUT"} and t[0].where == mid
    joined = [m for m in rep.mismatches if m.kind == "short" and "without a junction dot" not in m.hint]
    assert not joined                                         # INP and VOUT are not one drawn net


# ----------------------------------------------------------------------------- ports must touch

def test_floating_port_is_an_open_and_missing_port_is_reported():
    n, lay = _routed()
    away = copy.deepcopy(lay)
    q = next(p for p in away.ports if p.net == "INP")
    q.x, q.y = -50, -50
    rep = verify_drawing(n, away)
    assert any(m.kind == "open" and m.nets == ["INP"] and "touches no wire" in m.hint for m in rep.mismatches)
    gone = copy.deepcopy(lay)
    gone.ports = [p for p in gone.ports if p.net != "INP"]
    gone.wires = [w for w in gone.wires if w.net != "INP"]
    rep = verify_drawing(n, gone)
    assert any(m.kind == "missing" and m.nets == ["INP"] for m in rep.mismatches)
    assert not verify(n, gone).ok


# ----------------------------------------------------------------------------- body B + M1

def test_hidden_body_on_its_rail_is_compared_and_off_rail_is_an_error():
    n, lay = _routed()
    assert all(v[0] in ("VSS", "VDD") for v in hidden_bodies(n, lay).values())
    assert verify(n, lay).exact                               # bodies compared (bulk=True) and right
    off = copy.deepcopy(n)
    off.device("M1").pins["B"] = "TAIL"                       # body on the source: must be drawn
    rep = verify_drawing(off, lay)
    assert any(m.kind == "open" and "M1.B" in m.pins and "rule B" in m.hint for m in rep.mismatches)
    two = copy.deepcopy(n)
    two.ground_nets = ["VSS", "VSS2"]
    rep = verify_drawing(two, lay)
    assert sum("rule M1" in m.hint for m in rep.mismatches) == 3      # every NMOS body (M1, M2, M5)


def test_placement_shows_bodies_by_b_and_m1():
    ir = parse_text("t\n.subckt top VDD VSS in out\nM1 out in VSS VSS nmos\nM2 out in VDD VDD pmos\n"
                    "M3 out in out out nmos\n.ends\n")
    n = to_netlist(ir)
    shown = {p.device: p.show_body for p in place(n, analyze(n)).placements}
    assert shown == {"M1": False, "M2": False, "M3": True}             # B: off the rail -> drawn
    ir2 = parse_text("t\n.subckt top VDD VSS VSS2 in out\nM1 out in VSS VSS nmos\nM2 out in VDD VDD pmos\n"
                     "R1 VSS2 out 1\n.ends\n")
    n2 = to_netlist(ir2)
    shown = {p.device: p.show_body for p in place(n2, analyze(n2)).placements if p.device != "R1"}
    assert shown == {"M1": True, "M2": False}                          # M1: two ground nets


def test_rails_come_from_the_netlist_lists_only():
    n = Netlist("r", [], supply_nets=["VDD", "VSS"], ground_nets=["VSS"])
    assert rails(n) == ({"VDD"}, {"VSS"})
    assert rails(Netlist("r", [])) == (set(), set())                 # names are not guessed any more


# ----------------------------------------------------------------------------- strict load_json

def test_load_json_refuses_bad_files():
    n, s, lay = five_t_ota()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "l.json"
        save_json(lay, path)
        assert load_json(Layout, path) == lay
        good = json.loads(path.read_text())
        for change, needle in [
            (lambda d: d.update(schema_version="9"), "schema_version"),
            (lambda d: d.pop("schema_version"), "schema_version"),
            (lambda d: d["placements"][0].update(x="7"), "placements[0].x"),
            (lambda d: d["placements"][0].update(x=True), "placements[0].x"),
            (lambda d: d["placements"][0].update(rotation=45.5), "rotation"),
            (lambda d: d.update(wires=[{"net": "A", "points": [[0, 0, 1]]}]), "points[0]"),
            (lambda d: d["placements"][0].pop("device"), "missing fields"),
            (lambda d: d["placements"][0].update(colour="red"), "unknown fields"),
            (lambda d: d["placements"][0].update(mirror="diagonal"), "mirror"),
        ]:
            bad = copy.deepcopy(good)
            change(bad)
            path.write_text(json.dumps(bad))
            with pytest.raises(IRFormatError) as e:
                load_json(Layout, path)
            assert needle in str(e.value), (needle, str(e.value))


# ----------------------------------------------------------------------------- export + formal flow

def test_export_merges_same_net_overlaps_only():
    from agents.export import merge_overlaps
    lay = Layout("x", [], wires=[Wire("A", [(0, 0), (10, 0)]), Wire("A", [(5, 0), (15, 0)]),     # overlap
                                 Wire("A", [(15, 0), (20, 0)]),                                    # end to end
                                 Wire("B", [(0, 5), (10, 5)]), Wire("B", [(10, 5), (10, 9)])])    # untouched
    out, merged = merge_overlaps(lay)
    assert merged == 1
    a = sorted(tuple(w.points) for w in out.wires if w.net == "A")
    assert a == [((0, 0), (5, 0)), ((5, 0), (10, 0)), ((10, 0), (15, 0)), ((15, 0), (20, 0))]
    assert [w for w in out.wires if w.net == "B"] == [w for w in lay.wires if w.net == "B"]
    assert merge_overlaps(out)[1] == 0


def test_formal_flow_on_a_real_hierarchical_circuit():
    """Item 4, first half: ag-1605 (.subckt, user subckt X1, .global VDD, 4-pin XM, XQ) end to end
    up to the IR layer, verified against the original 0.2 document."""
    from agents.pipeline import run_from_spice
    r = run_from_spice(ROOT / "tests" / "data" / "netlist_ir" / "samples" / "ag-1605.spi", MockEnv())
    assert r.truth["top"] == "dut" and any(d["id"].startswith("X1.") for d in r.truth["devices"])
    assert r.acceptance["ir_status"] == "pass", r.acceptance["summary"]
    assert r.acceptance["metrics"]["ir"]["nets_matched"] == len(r.truth["nets"])
