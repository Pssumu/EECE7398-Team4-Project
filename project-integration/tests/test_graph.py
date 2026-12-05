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
