"""Z7 de-duplication on the 0.2 truth (agents/eval/strict_match.py)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval.strict_match import exact_groups, same, variant_pairs  # noqa: E402
from netlist_ir import parse_text  # noqa: E402

BASE = """* cs amp
.subckt top in out vdd
M1 out in 0 0 nch
R1 vdd out 1k
.ends
.model nch nmos
"""


def doc(text):
    return parse_text(text, source="t.sp")


def test_renaming_devices_and_nets_is_the_same_circuit():
    other = BASE.replace("M1", "MA").replace("R1", "RL").replace("out", "vo").replace("in", "vi")
    assert same(doc(BASE), doc(other))


def test_resistor_ends_are_interchangeable():
    assert same(doc(BASE), doc(BASE.replace("R1 vdd out", "R1 out vdd")))


def test_drain_source_swap_is_only_a_variant():
    swapped = BASE.replace("M1 out in 0 0", "M1 0 in out 0")
    a, b = doc(BASE), doc(swapped)
    assert not same(a, b)
    assert exact_groups({"a": a, "b": b}) == []
    assert variant_pairs({"a": a, "b": b}) == [("a", "b")]


def test_body_connection_counts():
    assert not same(doc(BASE), doc(BASE.replace("M1 out in 0 0", "M1 out in 0 out")))


def test_port_or_internal_net_counts():
    # the same graph, but one external port made internal: not the same test item
    inner = BASE.replace(".subckt top in out vdd", ".subckt top in vdd")
    assert not same(doc(BASE), doc(inner))


def test_groups():
    docs = {"x": doc(BASE), "y": doc(BASE.replace("M1", "M9")), "z": doc(BASE.replace("nch", "pch")
                                                                       .replace("nmos", "pmos"))}
    assert exact_groups(docs) == [["x", "y"]]


def test_ground_port_keeps_its_ground_flag():
    # node 0 listed as an external port vs an ordinary port: not the same circuit
    a = doc("* t\n.subckt top in out 0\nM1 out in 0 0 nch\nR1 out 0 1k\n.ends\n.model nch nmos\n")
    b = doc("* t\n.subckt top in out g\nM1 out in g g nch\nR1 out g 1k\n.ends\n.model nch nmos\n")
    assert not same(a, b)


def test_cccs_control_counts():
    base = "* t\n.subckt top a b\nV1 a x 0\nV2 b y 0\nR1 x 0 1k\nR2 y 0 1k\nF1 a 0 {} 2\n.ends\n"
    a, b = doc(base.format("V1")), doc(base.format("V2"))
    assert same(a, a) and not same(a, b)


def test_ordered_ports_option():
    a = doc(BASE)
    b = doc(BASE.replace(".subckt top in out vdd", ".subckt top out in vdd"))
    assert same(a, b) and not same(a, b, ordered_ports=True)


def test_ordered_ports_reach_variants_and_cli(tmp_path, capsys):
    from agents.eval.strict_match import main
    a = doc(BASE)
    b = doc(BASE.replace(".subckt top in out vdd", ".subckt top out in vdd"))
    assert variant_pairs({"a": a, "b": b}) == []                   # exact without order
    assert variant_pairs({"a": a, "b": b}, ordered_ports=True) == [("a", "b")]
    (tmp_path / "a.sp").write_text(BASE)
    (tmp_path / "b.sp").write_text(BASE.replace(".subckt top in out vdd", ".subckt top out in vdd"))
    main([str(tmp_path), "--ordered-ports"])
    assert capsys.readouterr().out.strip() == "variant (judge by hand): a b"
