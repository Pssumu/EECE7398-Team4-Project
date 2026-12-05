"""Tests for agents/rubric (checks, stand-in structure) and agents/eval/perturb.py.
Run:  python -m pytest tests   (or)   python tests/test_rubric.py"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval.gallery_adapter import load_gallery  # noqa: E402
from agents.eval.perturb import BREAKS, mirror_drawing, translate  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.ir import BlockKind, Device, DeviceType, Layout, Mirror, Netlist, Placement  # noqa: E402
from agents.rubric.checks import CHECKS, load_rubric, score_all  # noqa: E402
from agents.rubric.structural import ALL_CHECKS  # noqa: E402
from agents.rubric.structure_lite import analyze, switches  # noqa: E402
from agents.spice import read_spice  # noqa: E402

GALLERY = ["ag-84", "ag-364", "ag-344", "ag-142", "ag-1046", "ag-329"]


def test_structure_of_the_ota():
    n, _, _ = five_t_ota()
    s = analyze(n)
    kinds = {b.kind: b.devices for b in s.blocks}
    assert kinds[BlockKind.DIFF_PAIR] == ["M1", "M2"] and kinds[BlockKind.TAIL_SOURCE] == ["M5"]
    assert kinds[BlockKind.CURRENT_MIRROR] == ["M3", "M4"]
    assert s.symmetry[0].pairs == [("M1", "M2"), ("M3", "M4")] and s.symmetry[0].on_axis == ["M5"]


def test_hand_drawn_ota_scores_well():
    n, _, l = five_t_ota()
    res, total = score_all(n, l, analyze(n))
    assert all(r.score in (None, 1.0) for cid, r in res.items() if cid != "R13"), \
        {cid: (r.score, r.violations) for cid, r in res.items()}
    assert res["R5"].score is None and res["R12"].score is None      # one stage, no wires
    assert total > 0.98


def test_each_break_lowers_its_rule():
    cases = [five_t_ota()[0::2]] + [load_gallery(ROOT / f"datasets/gallery-download/entries/{c}.json")[:2] for c in GALLERY]
    from agents.ir import NetRole
    from agents.rubric.checks import differential_port_pairs, port_roles
    caught = 0
    for n, l in cases:
        s = analyze(n)
        roles = port_roles(n, s)
        io = {r: [p.net for p in l.ports if roles.get(p.net) is r] for r in (NetRole.INPUT, NetRole.OUTPUT)}
        only_differential = all(net in {x for pr in differential_port_pairs(v) for x in pr} for v in io.values() for net in v)
        for cid, brk in BREAKS.items():
            if cid == "R3" and only_differential:
                continue        # mirrored differential ports stay mirrored when the drawing is mirrored
            before = ALL_CHECKS[cid](n, l, s).score
            broken = brk(n, l, s) if before == 1 else None
            if broken is not None:
                assert ALL_CHECKS[cid](n, broken, s).score < 1, (n.name, cid)
                caught += 1
    assert caught >= 30


def test_controls_change_nothing():
    for c in GALLERY:
        n, l, _ = load_gallery(ROOT / f"datasets/gallery-download/entries/{c}.json")
        s = analyze(n)
        moved, mirrored = translate(n, l, s), mirror_drawing(n, l, s)
        for cid, fn in ALL_CHECKS.items():
            assert fn(n, moved, s).score == fn(n, l, s).score, (c, cid)
        for cid in ("R4", "R6", "R11", "SYM", "GRP"):
            assert ALL_CHECKS[cid](n, mirrored, s).score == ALL_CHECKS[cid](n, l, s).score, (c, cid)


def _layout(name, *placements):
    return Layout(name, [Placement(*p) for p in placements])


def test_fixed_false_alarms():
    # 1. a clocked pass switch drawn horizontally is fine (Razavi ag-389)
    n = read_spice("M1 vin ck vout vss nmos\nC1 vout vss", first_line_title=False)
    assert switches(n) == {"M1"}
    assert CHECKS["R2"](n, _layout("sw", ("M1", 0, 0, 90)), analyze(n)).score is None
    # 2. higher potential is drawn higher: a PMOS degenerating an NMOS source sits below it (Razavi ag-14)
    n = read_spice("M1 out in x vss nmos\nM2 vss vss x vdd pmos\nR1 vdd out", first_line_title=False)   # = ag-14
    ok = _layout("deg", ("M1", 0, 0), ("M2", 0, 6))
    assert CHECKS["R2"](n, ok, analyze(n)).score == 1
    assert CHECKS["R2"](n, _layout("deg", ("M1", 0, 6), ("M2", 0, 0)), analyze(n)).score < 1
    # 3. a capacitor is not a tail, and two MOS sharing an output node are not a differential pair
    n = read_spice("M1 a in1 x vss nmos\nM2 b in2 x vss nmos\nC1 x vss", first_line_title=False)
    assert not any(b.kind is BlockKind.DIFF_PAIR for b in analyze(n).blocks)
    n = read_spice("M1 vdd in vout vss nmos\nM2 vdd g vout vss nmos\nR1 vout vss\n.end", first_line_title=False)
    n.ports = ["vout"]
    assert not any(b.kind is BlockKind.DIFF_PAIR for b in analyze(n).blocks)
    # 4. a load capacitor beside the output is not a branch link (R6)
    n = read_spice("M1 out in vss vss nmos\nR1 vdd out\nC1 out vss", first_line_title=False)
    from agents.rubric.checks import series_edges
    assert {(a, b) for _, a, _, b, _ in series_edges(n)} <= {("M1", "R1"), ("R1", "M1")}


def test_r7_r9_r14_r15():
    from agents.ir import PortPlacement, PortStyle, Side
    # R14: bias ports filled, signal ports open
    n = read_spice("M1 out vin vss vss nmos\nM2 out vb1 vdd vdd pmos", first_line_title=False)
    n.ports = ["vin", "vb1", "out"]
    good = Layout("p", [Placement("M1", 0, 6), Placement("M2", 0, 0)],
                  [PortPlacement("vin", -4, 6, Side.LEFT, PortStyle.OPEN),
                   PortPlacement("vb1", -4, 0, Side.LEFT, PortStyle.FILLED),
                   PortPlacement("out", 4, 3, Side.RIGHT, PortStyle.OPEN)])
    assert CHECKS["R14"](n, good, analyze(n)).score == 1
    bad = copy.deepcopy(good)
    bad.ports[1].style = PortStyle.OPEN
    assert CHECKS["R14"](n, bad, analyze(n)).score == 2 / 3
    # R15: rule B + M1, the same as placement (2026-12-03, Codex review finding 9): a body off the
    # rail is drawn, a body on the single default rail is not, even beside an off-rail body
    n = read_spice("M1 vss vin out out pmos\nM2 out vb vdd vdd pmos", first_line_title=False)
    lay = lambda b1, b2: Layout("b", [Placement("M1", 0, 6, show_body=b1), Placement("M2", 0, 0, show_body=b2)])
    assert CHECKS["R15"](n, lay(True, False), analyze(n)).score == 1
    assert CHECKS["R15"](n, lay(True, True), analyze(n)).score == 0.5     # no "contrast" bonus any more
    assert CHECKS["R15"](n, lay(False, False), analyze(n)).score == 0.5  # M1's body to its source hidden
    n2 = read_spice("M2 out vb vdd vdd pmos", first_line_title=False)
    assert CHECKS["R15"](n2, Layout("b", [Placement("M2", 0, 0, show_body=True)]), analyze(n2)).score == 0
    # M1: two ground nets, so every NMOS body is drawn, even one on a ground net
    n3 = Netlist("m1", [Device("M1", DeviceType.NMOS, {"D": "a", "G": "b", "S": "g1", "B": "g1"}),
                        Device("M2", DeviceType.NMOS, {"D": "c", "G": "b", "S": "g2", "B": "g2"})],
                 [], [], ["g1", "g2"])
    two = Layout("m1", [Placement("M1", 0, 0, show_body=True), Placement("M2", 4, 0, show_body=True)])
    assert CHECKS["R15"](n3, two, analyze(n3)).score == 1
    two.placements[0].show_body = False
    assert CHECKS["R15"](n3, two, analyze(n3)).score == 0.5
    # R7: free-standing bias network on one side (Razavi ag-344); a mirror half next to its partner
    #     is not counted (Allen & Holberg Fig. P6.3-13, ag-988)
    n, l, _ = load_gallery(ROOT / "datasets/gallery-download/entries/ag-344.json")
    assert CHECKS["R7"](n, l, analyze(n)).score == 1
    n, l, _ = load_gallery(ROOT / "datasets/gallery-download/entries/ag-988.json")
    assert CHECKS["R7"](n, l, analyze(n)).score is None
    # R9: Razavi's X and Y (first-stage outputs) are named in the redraw of ag-364
    n, l, _ = load_gallery(ROOT / "datasets/gallery-download/entries/ag-364.json")
    from agents.rubric.checks import important_nodes
    assert important_nodes(n, analyze(n)) == {"X", "Y"} and CHECKS["R9"](n, l, analyze(n)).score == 1


def test_rubric_file():
    rubric = load_rubric()
    assert [r["id"] for r in rubric] == [f"R{i}" for i in range(1, 16)]
    assert {r["id"] for r in rubric if r["status"] == "implemented"} == set(CHECKS)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
