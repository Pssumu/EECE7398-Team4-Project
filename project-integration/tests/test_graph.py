"""Tests for the graph-based structure analysis (agents/graph, proposal stage 2), on the 20-circuit
prototyping set and the hand-made 5T OTA. They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_graph.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval.subsets import circuits  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.graph import analyze, write_structure  # noqa: E402
from agents.graph.typed_graph import typed_graph  # noqa: E402
from agents.ir import BlockKind, Structure, from_dict, to_dict  # noqa: E402
from agents.rubric.structure_lite import analyze_rules  # noqa: E402
from agents.spice import read_spice  # noqa: E402

OLD_KINDS = (BlockKind.DIFF_PAIR, BlockKind.TAIL_SOURCE, BlockKind.CURRENT_MIRROR, BlockKind.OTHER)
NEW_SYMMETRY = {"ag-413", "ag-740", "ag-1006", "ag-364"}   # pairs the rules missed (cross-coupled on a rail,
#                                                         split pair, a later stage driven by the mirrored nodes)


def _one(cid):
    return read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))


def test_same_stages_pairs_and_symmetry_as_the_rules():
    """The graph method reproduces the rules' result, and only adds to it."""
    for index, rec in circuits("proto20"):
        n = read_spice(index.parent / rec["spice"])
        old, new = analyze_rules(n), analyze(n)
        cid = rec["id"]
        assert [(s.id, s.devices) for s in old.stages] == [(s.id, s.devices) for s in new.stages], cid
        assert old.bias_devices == new.bias_devices and old.net_roles == new.net_roles, cid
        old_blocks = {(b.kind, tuple(b.devices)) for b in old.blocks}
        new_blocks = {(b.kind, tuple(b.devices)) for b in new.blocks if b.kind in OLD_KINDS}
        old_sym = [(g.pairs, g.on_axis) for g in old.symmetry]
        new_sym = [(g.pairs, g.on_axis) for g in new.symmetry]
        if cid in NEW_SYMMETRY:
            assert old_blocks <= new_blocks, cid
            assert all(any(set(p) <= set(q) for q, _ in new_sym) for p, _ in old_sym), cid
            assert len(new_sym) > len(old_sym) or sum(map(len, (p for p, _ in new_sym))) > sum(map(len, (p for p, _ in old_sym)))
        else:
            assert old_blocks == new_blocks and old_sym == new_sym and old.differential == new.differential, cid


def test_typed_graph_labels_pins_by_role():
    n, _, _ = five_t_ota()
    G = typed_graph(n)
    assert G.edges[("dev", "M3"), ("net", "N1")]["pins"] == frozenset({"G", "D"})   # diode-connected
    assert G.edges[("dev", "M1"), ("net", "TAIL")]["pins"] == frozenset({"S"})
    assert G.nodes[("net", "VDD")]["rail"] == "supply" and G.nodes[("net", "TAIL")]["rail"] is None


def test_five_transistor_ota_blocks_stages_and_groups():
    n, _, _ = five_t_ota()
    s = analyze(n)
    kinds = {(b.kind, tuple(b.devices)): b.roles for b in s.blocks}
    assert (BlockKind.DIFF_PAIR, ("M1", "M2")) in kinds and (BlockKind.TAIL_SOURCE, ("M5",)) in kinds
    assert kinds[(BlockKind.CURRENT_MIRROR, ("M3", "M4"))] == {"M3": "reference", "M4": "output"}
    assert kinds[(BlockKind.ACTIVE_LOAD, ("M3",))] == {"M3": "diode load"}
    assert kinds[(BlockKind.ACTIVE_LOAD, ("M4",))] == {"M4": "mirror load"}
    (st,) = s.stages
    assert st.input_nets == ["INN", "INP"] and st.output_nets == ["VOUT"] and set(st.blocks) == {b.id for b in s.blocks}
    assert s.coupled == [["M1", "M2", "M3", "M4", "M5"]]


def test_split_pair_and_cascodes_of_a_class_b_op_amp():
    """Allen's ag-1006: four input devices on one tail, each feeding its own folded branch."""
    s = analyze(_one("ag-1006"))
    pairs = {tuple(b.devices) for b in s.blocks if b.kind is BlockKind.DIFF_PAIR}
    assert pairs == {("M8", "M10"), ("M9", "M11")}
    (g,) = s.symmetry
    assert g.on_axis == ["M12"] and ("M14", "M18") in g.pairs and len(g.pairs) == 11
    assert s.cascode_chains == [["M13", "M14"], ["M15", "M16"], ["M17", "M18"], ["M19", "M20"]]
    assert s.differential


def test_cross_coupled_pairs_on_a_rail():
    s = analyze(_one("ag-740"))                 # a latch: the whole stack under its cross-coupled loads
    assert [p for g in s.symmetry for p in g.pairs] == [("M14", "M4"), ("M15", "M3"), ("M13", "M5"),
                                                         ("M12", "M9"), ("M17", "M11"), ("M16", "M10")]
    s = analyze(_one("ag-413"))                 # an LC oscillator core with its tanks
    assert s.symmetry[0].pairs[0] == ("M0", "M1") and ("L0", "L1") in s.symmetry[0].pairs


def test_structure_json_round_trip(tmp=ROOT / "results" / "runs" / "test_structure.json"):
    s = analyze(_one("ag-142"))
    write_structure(s, tmp)
    back = from_dict(Structure, json.loads(tmp.read_text(encoding="utf-8")))
    tmp.unlink()
    assert to_dict(back) == to_dict(s)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)


def test_pair_on_a_tail_written_as_a_port():
    """AnalogGenie writes an ideal tail current as a port (IB1, "Source as port"): still a pair,
    with its loads, and nothing on the axis; the same pair on a voltage port stays unpaired, and a
    cross-coupled pair on a port tail is not taken for a differential pair."""
    ota = ("* five-transistor OTA, tail written as a port\n.subckt ota VDD VSS VIN1 VIN2 VOUT1 IB1\n"
           "M0 X VIN1 IB1 VSS nmos\nM1 VOUT1 VIN2 IB1 VSS nmos\n"
           "M2 X X VDD VDD pmos\nM3 VOUT1 X VDD VDD pmos\n.ends ota\n.end\n")
    s = analyze(read_spice(ota))
    assert {(b.kind, tuple(b.devices)) for b in s.blocks} >= {(BlockKind.DIFF_PAIR, ("M0", "M1"))}
    assert [(g.pairs, g.on_axis) for g in s.symmetry] == [([("M0", "M1"), ("M2", "M3")], [])]
    s = analyze(read_spice(ota.replace("IB1", "VB1")))
    assert not s.symmetry and BlockKind.DIFF_PAIR not in {b.kind for b in s.blocks}
    latch = ota.replace("M0 X VIN1", "M0 X VOUT1").replace("M1 VOUT1 VIN2", "M1 VOUT1 X")
    assert BlockKind.DIFF_PAIR not in {b.kind for b in analyze(read_spice(latch)).blocks}   # not a diff pair


def _net(body: str, ports: str) -> Structure:
    return analyze(read_spice(f"* test\n.subckt t {ports}\n{body}.ends t\n.end\n"))


def test_port_tail_needs_a_bare_current_port():
    """Only a whole IB<n> / IBIAS name counts, and not when a MOS body also sits on the node."""
    pair = "M0 X VIN1 {t} VSS nmos\nM1 Y VIN2 {t} VSS nmos\nR0 VDD X\nR1 VDD Y\n"
    ports = "VDD VSS VIN1 VIN2 X Y {t}"
    assert _net(pair.format(t="IBIAS"), ports.format(t="IBIAS")).symmetry
    assert not _net(pair.format(t="IB1_EN"), ports.format(t="IB1_EN")).symmetry
    body = pair.format(t="IB1") + "M2 Z VB1 VSS IB1 nmos\n"                 # another device's body
    assert not _net(body, ports.format(t="IB1") + " Z VB1").symmetry
    own = pair.format(t="IB1").replace("IB1 VSS nmos", "IB1 IB1 nmos")       # bulks on their own sources
    assert _net(own, ports.format(t="IB1")).symmetry
    ref = pair.format(t="IB1").replace("VIN2", "VB1")                         # one input on a bias reference
    assert {b.kind for b in _net(ref, ports.format(t="IB1") + " VB1").blocks} >= {BlockKind.DIFF_PAIR}


def test_port_tail_steering_pairs():
    """Control gates: a charge pump steering its current to a rail is no pair; a clocked CML pair
    with both drains off the rails is a symmetric pair but not a differential pair (no R4)."""
    pump = "M0 VCONT3 VB2 IB1 VSS nmos\nM1 VDD VCONT2 IB1 VSS nmos\n"
    s = _net(pump, "VDD VSS VB2 VCONT2 VCONT3 IB1")
    assert not s.symmetry and BlockKind.DIFF_PAIR not in {b.kind for b in s.blocks}
    cml = ("M0 X VCLK1 IB1 VSS nmos\nM1 Y VCLK2 IB1 VSS nmos\n"          # clocked pair under two stacks
           "M2 O1 VIN1 X VSS nmos\nM3 O2 VIN2 Y VSS nmos\nR0 VDD O1\nR1 VDD O2\n")
    s = _net(cml, "VDD VSS VCLK1 VCLK2 VIN1 VIN2 IB1")
    assert s.symmetry and s.symmetry[0].pairs[0] == ("M0", "M1") and ("M2", "M3") in s.symmetry[0].pairs
    assert {(b.kind, tuple(b.devices)) for b in s.blocks if "M0" in b.devices} == {(BlockKind.OTHER, ("M0", "M1"))}


def test_port_tail_pair_never_takes_another_groups_device():
    """ag-554: M1 is the tail of the pair M2/M3 and also shares the port IB1 with M0."""
    body = ("M2 O1 LOGICA1 T VSS nmos\nM3 O2 LOGICA2 T VSS nmos\nM1 T LOGICB1 IB1 VSS nmos\n"
            "M0 O2 LOGICB2 IB1 VSS nmos\nR0 VDD O1\nR1 VDD O2\n")
    s = _net(body, "VDD VSS LOGICA1 LOGICA2 LOGICB1 LOGICB2 O1 O2 IB1")
    members = [i for g in s.symmetry for p in g.pairs for i in p] + [i for g in s.symmetry for i in g.on_axis]
    assert len(members) == len(set(members)) and s.symmetry[0].on_axis == ["M1"]


def test_port_tail_pair_grows_into_the_next_stage_of_a_fully_differential_circuit():
    body = ("M0 X1 VIN1 IB1 VSS nmos\nM1 X2 VIN2 IB1 VSS nmos\nR0 VDD X1\nR1 VDD X2\n"
            "M2 VOUT1 X1 VSS VSS nmos\nM3 VOUT2 X2 VSS VSS nmos\nR2 VDD VOUT1\nR3 VDD VOUT2\n")
    s = _net(body, "VDD VSS VIN1 VIN2 VOUT1 VOUT2 IB1")
    assert s.differential and ("M2", "M3") in s.symmetry[0].pairs


def test_port_tail_group_is_not_taken_again_by_a_later_rail_pair():
    """A cross-coupled pair on a rail, grown later, must not collect the port-tail group's devices."""
    s = _net("M0 U VIN1 IB1 VSS nmos\nM1 V VIN2 IB1 VSS nmos\nM2 VOUT1 VOUT2 VSS VSS nmos\n"
             "M3 VOUT2 VOUT1 VSS VSS nmos\nM4 U VOUT1 VDD VDD pmos\nM5 V VOUT2 VDD VDD pmos\n",
             "VDD VSS VIN1 VIN2 VOUT1 VOUT2 IB1")
    members = [i for g in s.symmetry for p in g.pairs for i in p]
    assert len(members) == len(set(members)) and s.symmetry[0].pairs[0] == ("M0", "M1")


def test_skipped_port_tail_candidate_does_not_make_the_circuit_fully_differential():
    """M1 is the tail of the latch M2/M3, so M0/M1 is no pair, and the latch's group does not
    grow into the next stage as if the circuit were fully differential."""
    s = _net("M2 X Y T VSS nmos\nM3 Y X T VSS nmos\nM1 T VIN1 IB1 VSS nmos\nM0 Z VIN2 IB1 VSS nmos\n"
             "R0 VDD X\nR1 VDD Y\nM4 VOUT1 X VSS VSS nmos\nM5 VOUT2 Y VSS VSS nmos\nR2 VDD VOUT1\nR3 VDD VOUT2\n",
             "VDD VSS VIN1 VIN2 VOUT1 VOUT2 IB1")
    assert not s.differential and all(("M4", "M5") not in g.pairs for g in s.symmetry)


def test_port_tail_pair_grown_into_an_earlier_group_keeps_its_block():
    """The input pair M0/M1 under a latch on its drains joins the latch's group as this very pair:
    it stays a differential pair, so the circuit is fully differential (Codex review, round 3)."""
    s = _net("M2 X Y T VSS nmos\nM3 Y X T VSS nmos\nM8 T VB1 VSS VSS nmos\nM0 X VIN1 IB1 VSS nmos\n"
             "M1 Y VIN2 IB1 VSS nmos\nR0 VDD X\nR1 VDD Y\nM4 VOUT1 X VSS VSS nmos\nM5 VOUT2 Y VSS VSS nmos\n"
             "R2 VDD VOUT1\nR3 VDD VOUT2\n", "VDD VSS VIN1 VIN2 VOUT1 VOUT2 IB1 VB1")
    assert s.differential and any(b.kind is BlockKind.DIFF_PAIR and b.devices == ["M0", "M1"] for b in s.blocks)
    assert len(s.symmetry) == 1 and ("M0", "M1") in s.symmetry[0].pairs


def test_no_growth_splits_a_port_tail_pair():
    """The latch's group may not take M0 with M6 (shared gate) away from its port-tail partner M1,
    neither from the latch's own nodes nor from the next stage M4/M5 reached by the fully
    differential growth (Codex review, rounds 3-5): M0/M1 keeps its pair, so the circuit is differential."""
    latch = "M2 X Y T VSS nmos\nM3 Y X T VSS nmos\nR0 VDD X\nR1 VDD Y\n"
    cases = (
        ("M8 T VB1 VSS VSS nmos\nM0 X VIN1 IB1 VSS nmos\nM1 Z VIN2 IB1 VSS nmos\nM6 Y VIN1 W VSS nmos\n"
         "R5 W VSS\nR6 VDD Z\nM4 VOUT1 X VSS VSS nmos\nM5 VOUT2 Y VSS VSS nmos\nR2 VDD VOUT1\nR3 VDD VOUT2\n",
         "VDD VSS VIN1 VIN2 VOUT1 VOUT2 IB1 VB1", False),
        ("M8 T VIN0 VSS VSS nmos\nM4 VOUT1 X VSS VSS nmos\nM5 VOUT2 Y VSS VSS nmos\nR2 VDD VOUT1\nR3 VDD VOUT2\n"
         "M0 VOUT1 VAUX1 IB1 VSS nmos\nM1 Z VAUX2 IB1 VSS nmos\nM6 VOUT2 VAUX1 W VSS nmos\nR5 W VSS\nR6 VDD Z\n",
         "VDD VSS VIN0 VAUX1 VAUX2 VOUT1 VOUT2 IB1", True))
    for body, ports, next_stage in cases:
        s = _net(latch + body, ports)
        assert s.differential and any(b.kind is BlockKind.DIFF_PAIR and b.devices == ["M0", "M1"] for b in s.blocks)
        assert any(("M0", "M1") in g.pairs for g in s.symmetry)
        assert not any(set(p) & {"M0", "M1"} and set(p) != {"M0", "M1"} for g in s.symmetry for p in g.pairs)
        if next_stage:                     # the growth did reach the next stage
            assert ("M4", "M5") in s.symmetry[0].pairs and {"M4", "M0"} <= set(s.stages[1].devices)


def test_complementary_input_pairs_on_port_tails_are_both_differential_pairs():
    """ag-320: the PMOS input pair grows into the NMOS pair's group; it still gets its block."""
    s = _net("M0 A1 VIN1 IB1 VSS nmos\nM1 A2 VIN2 IB1 VSS nmos\nM2 A1 VIN1 IB2 VDD pmos\nM3 A2 VIN2 IB2 VDD pmos\n"
             "R0 VDD A1\nR1 VDD A2\n", "VDD VSS VIN1 VIN2 A1 A2 IB1 IB2")
    diff = {tuple(b.devices) for b in s.blocks if b.kind is BlockKind.DIFF_PAIR}
    assert {("M0", "M1"), ("M2", "M3")} <= diff and len(s.symmetry) == 1
    assert ("M2", "M3") in s.symmetry[0].pairs


def test_steering_pair_skips_only_the_outward_gate_test_of_r4():
    from agents.place.initial import place
    from agents.rubric.checks import r4_symmetry
    n = read_spice("* t\n.subckt t VDD VSS VCLK1 VCLK2 VIN1 VIN2 IB1\nM0 X VCLK1 IB1 VSS nmos\nM1 Y VCLK2 IB1 VSS nmos\n"
                   "M2 O1 VIN1 X VSS nmos\nM3 O2 VIN2 Y VSS nmos\nR0 VDD O1\nR1 VDD O2\n.ends t\n.end\n")
    s = analyze(n)
    layout = place(n, s)
    r = r4_symmetry(n, layout, s)
    assert r.items == 2 and not any("gates of the differential pair" in why for _, why in r.violations)
    for b in s.blocks:                            # as a differential pair it gets the outward-gate item too
        if b.devices == ["M0", "M1"]:
            b.kind = BlockKind.DIFF_PAIR
    assert r4_symmetry(n, layout, s).items == 3
