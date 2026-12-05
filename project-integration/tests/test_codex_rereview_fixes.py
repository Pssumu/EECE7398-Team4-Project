"""Regression tests for the Codex re-review of 2026-12-03 (round 2 of run 20261203-060657-...;
14 findings). One test (or group) per finding; the finding number is in each name.
Helpers come from test_codex_review_fixes.py (round 1).  Run:  python -m pytest tests"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_codex_review_fixes import (INN, INN_LINE, _drawing, _kinds, _lay, _ota, _resistor_svg,  # noqa: E402
                                     _sub, _svg, need_fixtures)

from acceptance import verify  # noqa: E402
from acceptance.__main__ import main as cli  # noqa: E402
from acceptance.convert import to_geometry  # noqa: E402
from acceptance.layout import load  # noqa: E402
from agents.ir import Layout, Rail, Wire  # noqa: E402
from agents.verify.extract import verify_drawing  # noqa: E402
from netlist_ir.parser import ParseError, parse_text, spice_number  # noqa: E402

RES = "t\nR1 a c1 1k\nR2 a c2 1k\nR3 b c3 1k\nR4 b c4 1k\n"


# ------------------------------------------------------------------ 1: SVG ids never merge wires

def test_1_a_group_named_like_another_groups_segment_stays_separate():
    ir, geo, svg = _resistor_svg([])
    # net b: wire--b0 now ends at (15, 20) after a corner; a separate group named "wire--b0#1" goes on
    # from (16, 20). Old reader: both pieces were called "wire--b0#1" and joined.
    svg = svg.replace('<g id="wire--b0" data-kind="wire"><line x1="100" y1="0" x2="100" y2="200" stroke="black"/></g>',
                      '<g id="wire--b0" data-kind="wire"><polyline points="100,0 100,200 150,200" fill="none" '
                      'stroke="black"/></g>')
    svg = svg.replace('<g id="wire--b1" data-kind="wire"><line x1="100" y1="200" x2="300" y2="200" stroke="black"/></g>',
                      '<g id="wire--b0#1" data-kind="wire"><line x1="160" y1="200" x2="300" y2="200" stroke="black"/></g>')
    assert "wire--b0#1" in svg and "wire--b1" not in svg
    rep = verify(parse_text(RES), geo, svg=svg)
    assert rep["svg_status"] == "fail" and "open" in _kinds(rep, "svg"), rep["summary"]


def test_1_ids_are_unique_over_the_whole_document():
    ir, geo, svg = _resistor_svg([])
    svg = svg.replace('<line x1="0" y1="100" x2="400" y2="100" stroke="black"/>',
                      '<line id="wire--b1" x1="0" y1="100" x2="400" y2="100" stroke="black"/>')
    assert "duplicate_id" in _kinds(verify(parse_text(RES), geo, svg=svg), "svg")


# ------------------------------------------------------------------ 2: what is not painted, or cannot be read

@need_fixtures
@pytest.mark.parametrize("mutate, status, reason", [
    (_sub(INN, INN[:-1] + ' style="display:none !important">'), "unverifiable", "svg_unsupported"),
    (_sub(INN, INN[:-1] + ' stroke-dasharray="0 1000">'), "unverifiable", "svg_unsupported"),
    (_sub('data-grid="10">', 'data-grid="10" width="0" height="0">'), "unverifiable", "svg_unreadable"),
    (_sub(INN_LINE, '<path d="M160 100 X H200" stroke="black"/>'), "unverifiable", "svg_unreadable"),
    (_sub(INN_LINE, '<path d="M160 100 H1e999" stroke="black"/>'), "unverifiable", "svg_unreadable"),
], ids=["important", "dasharray", "root-size-0", "bad-path-command", "path-1e999"])
def test_2_hidden_or_unreadable_drawing(mutate, status, reason):
    rep = _svg(mutate)
    assert rep["svg_status"] == status and rep["svg_reason"] == reason, rep["summary"]
    assert rep["ir_status"] == "pass"


@need_fixtures
def test_2_clipping_is_checked_outside_the_data_kind_groups_too():
    rep = _svg(_sub('</svg>', '<line x1="-500" y1="0" x2="-400" y2="0" stroke="black"/></svg>'))
    assert "viewbox_clip" in _kinds(rep, "svg"), rep["summary"]


@need_fixtures
@pytest.mark.parametrize("join, clipped", [("miter", True), ("bevel", False)])
def test_2_only_a_miter_tip_that_really_sticks_out_is_clipped(join, clipped):
    # an acute corner 3 units inside the left edge: its miter tip (4.5 units out) crosses the edge,
    # its sides do not; with a bevel join nothing crosses (round 3, finding 6)
    x0 = -34.2
    corner = (f'<polyline points="{x0 + 30},0 {x0 + 3},10 {x0 + 30},20" fill="none" stroke="black" '
              f'stroke-width="4" stroke-miterlimit="10" stroke-linejoin="{join}"/></svg>')
    rep = _svg(_sub('</svg>', corner))
    assert ("viewbox_clip" in _kinds(rep, "svg")) == clipped, rep["summary"]


@need_fixtures
def test_2_thick_right_angle_near_the_edge_is_not_clipped():
    # left side 1 unit inside the edge: a right-angle miter reaches no further than the side
    x0 = -34.2
    corner = (f'<polyline points="{x0 + 8},20 {x0 + 8},10 {x0 + 30},10" fill="none" stroke="black" '
              f'stroke-width="14"/></svg>')
    assert "viewbox_clip" not in _kinds(_svg(_sub('</svg>', corner)), "svg")


# ------------------------------------------------------------------ 3: pins touch the drawn symbol; leaders; rail text

@need_fixtures
def test_3_lead_inside_the_bounding_box_but_off_every_shape_is_detached():
    rect = '<rect x="120" y="80" width="40" height="40" fill="none" stroke="black" stroke-width="1.0"/>'
    two = ('<rect x="120" y="80" width="4" height="4" fill="none" stroke="black" stroke-width="1.0"/>'
           '<rect x="156" y="116" width="4" height="4" fill="none" stroke="black" stroke-width="1.0"/>')
    rep = _svg(_sub(rect, two))
    kinds = _kinds(rep, "svg")
    assert "pin_detached" in kinds and "pin_misaligned" not in kinds, rep["summary"]
    # the outer end is still read right: only the contact is wrong
    assert {d["pins"][0]["device"] for d in rep["diffs"] if d["kind"] == "pin_detached"} == {"XM2"}


@need_fixtures
def test_3_label_with_two_leaders_is_unreadable():
    leader = '<line data-kind="label-leader" x1="200" y1="60" x2="{x}" y2="{y}" stroke="black" stroke-width="0.5"/>'
    txt = '<text x="183" y="50" font-family="sans-serif" font-size="8" text-anchor="end">VOUT</text>'
    body = leader.format(x=185, y=50) + leader.format(x=200, y=110) + txt
    rep = _svg(_sub('<g id="port--INP"', f'<g id="label--VOUT--0" data-kind="label" data-net="VOUT">{body}</g>'
                                         f'<g id="port--INP"'))
    assert "label_unreadable" in _kinds(rep, "svg"), rep["summary"]


@need_fixtures
def test_3_rail_text_between_two_separate_pieces_is_unreadable():
    vdd = '<line x1="0" y1="0" x2="200" y2="0" stroke="black" stroke-width="2.0" stroke-linecap="butt"/>'
    rep = _svg(_sub(vdd, vdd + '<line x1="0" y1="-10" x2="-20" y2="-10" stroke="black" stroke-width="2.0"/>'))
    assert "label_unreadable" in _kinds(rep, "svg"), rep["summary"]


# ------------------------------------------------------------------ 4: a rail must reach its net (Layout gate)

def test_4_port_written_only_by_a_floating_rail_fails_the_layout_gate():
    wires = [Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("b", [(10, -2), (10, -12)])]
    n, lay = _drawing(wires)
    n.ports.append("a")
    lay.rails.append(Rail("a", -20, -5, 5))
    rep = verify_drawing(n, lay)
    assert not rep.ok
    assert any(m.kind == "open" and "rail a reaches no pin" in m.hint for m in rep.mismatches), \
        [m.text() for m in rep.mismatches]


# ------------------------------------------------------------------ 5: decision A, with its diagnostics

def test_5_t_without_dot_keeps_the_branch_apart():
    specs = [(1, 0, 0, "b", "g"), (2, 10, 0, "a", "g"), (3, 20, 0, "b", "g")]
    wires = [Wire("b", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("a", [(10, -2), (10, -6)])]
    n, lay = _drawing(wires, dev_specs=specs)
    rep = verify_drawing(n, lay, dots=[])
    net = {d.id: d.pins for d in rep.drawn.devices}
    assert net["R1"]["P"] == net["R3"]["P"] != net["R2"]["P"]      # the line holds; the branch is cut
    assert [m.kind for m in rep.mismatches].count("short") == 1


def test_5_pin_of_another_net_on_a_wire_is_reported_even_before_that_wire_reaches_its_net():
    specs = [(1, 0, 0, "a", "g"), (2, 10, 0, "b", "g"), (3, 20, 0, "a", "g")]
    wires = [Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("z", [(5, -2), (15, -2)])]
    n, lay = _drawing(wires, dev_specs=specs)
    rep = verify_drawing(n, lay, dots=[])
    assert any(m.kind == "short" and set(m.nets) == {"b", "z"} for m in rep.mismatches), \
        [m.text() for m in rep.mismatches]


# ------------------------------------------------------------------ 6: same-net crossing without a dot

def _same_net_crossing(dots):
    """Nets a and b of _resistor_svg made one net (a), joined on the left by an extra wire (round R1), so the two
    crossings at (10, 10) and (30, 10) join one net that is connected elsewhere."""
    ir, geo, svg = _resistor_svg(dots)
    extra = ('<g id="wire--j" data-kind="wire"><polyline points="0,100 -50,100 -50,200 100,200" fill="none" '
             'stroke="black"/></g>')
    svg = svg.replace("</svg>", extra + "</svg>").replace('viewBox="-30 -70 460 300"', 'viewBox="-80 -70 510 300"')
    for k, (x, y) in enumerate([(0, 10), (10, 20)]):
        svg = svg.replace("</svg>", f'<g id="junction--j{k}" data-kind="junction"><circle cx="{x * 10}" '
                                    f'cy="{y * 10}" r="1.5" fill="black"/></g></svg>')
    geo["wires"] += [{"id": "j1", "from": [0, 10], "to": [-5, 10]}, {"id": "j2", "from": [-5, 10], "to": [-5, 20]},
                     {"id": "j3", "from": [-5, 20], "to": [10, 20]}]
    geo["junctions"] = [[0, 10], [10, 20]] + [list(p) for p in dots]
    return parse_text("t\nR1 a c1 1k\nR2 a c2 1k\nR3 a c3 1k\nR4 a c4 1k\n"), geo, svg


def test_6_same_net_crossing_needs_a_dot_on_both_layers():
    ir, geo, svg = _same_net_crossing([])
    rep = verify(ir, geo, svg=svg)
    for layer in ("ir", "svg"):
        where = sorted(tuple(d["at"]) for d in rep["diffs"] if d["layer"] == layer and d["kind"] == "missing_junction")
        assert where == [(10, 10), (30, 10)], (layer, rep["summary"])
        assert "open" not in _kinds(rep, layer)
    ir, geo, svg = _same_net_crossing([(10, 10), (30, 10)])
    rep = verify(ir, geo, svg=svg)
    assert rep["ir_status"] == rep["svg_status"] == "pass", rep["summary"]


def test_6_crossing_of_different_nets_needs_no_dot():
    ir, geo, svg = _resistor_svg([])
    rep = verify(parse_text(RES), geo, svg=svg)
    assert rep["ir_status"] == rep["svg_status"] == "pass", rep["summary"]


# ------------------------------------------------------------------ 7, 8, 12: parser

def test_7_numeric_bjt_model_names():
    base = "R1 c 0 1k\nR2 b 0 1k\nR3 e 0 1k\n"
    ir = parse_text(f"t\n.model 123 NPN\nQ1 c b e 123 2\n{base}")
    assert sorted(ir["devices"][0]["pins"]) == ["b", "c", "e"]
    with pytest.raises(ParseError) as e:
        parse_text(f"t\n.model 123 NPN\n.model 456 NPN\nQ1 c b e 123 456\n{base}R4 s 0 1k\n")
    assert e.value.code == "ambiguous_bjt"


def test_8_top_level_subckt_may_expose_a_global_net():
    ir = parse_text("t\n.global VDD\n.subckt dut VDD y\nR1 VDD y 1k\nR2 y 0 1k\n.ends\n")
    assert "VDD" in ir["nets"]
    with pytest.raises(ParseError):                    # ... but an instance may not rebind it
        parse_text("t\n.global VDD\n.subckt dut VDD y\nR1 VDD y 1k\n.ends\nX1 a b dut\nR2 a 0 1k\n")


def test_12_numbers_judged_on_the_exact_text():
    assert spice_number("0." + "0" * 400 + "1") is None          # non-zero, below float: not read as 0
    assert spice_number("0." + "0" * 400) == 0.0
    assert spice_number("1μ") == spice_number("1µ") == 1e-6      # both micro signs
    assert spice_number("1e99999999999") is None


# ------------------------------------------------------------------ 9: tolerance in root units; grid from the Layout

def test_9_tolerance_is_in_root_units():
    ir, geo, svg = _resistor_svg([])
    off = svg.replace('<line x1="0" y1="100" x2="400"', '<line x1="0.000005" y1="100" x2="400"')
    assert "off_grid" in _kinds(verify(parse_text(RES), geo, svg=off), "svg")
    near = svg.replace('<line x1="0" y1="100" x2="400"', '<line x1="0.0000005" y1="100" x2="400"')
    assert verify(parse_text(RES), geo, svg=near)["svg_status"] == "pass"


def test_9_svg_grid_must_match_the_layout_grid():
    ir, geo, svg = _resistor_svg([])
    assert verify(parse_text(RES), {**geo, "grid": 10}, svg=svg)["svg_status"] == "pass"
    rep = verify(parse_text(RES), {**geo, "grid": 20}, svg=svg)
    assert "grid_mismatch" in _kinds(rep, "svg"), rep["summary"]


# ------------------------------------------------------------------ 10: font (candidate; Yaohui to confirm)

@need_fixtures
def test_10_generic_font_is_flagged_as_assumed_and_dejavu_is_not():
    rep = _svg()
    assert rep["svg_status"] == "pass"
    assert any(d["kind"] == "font_assumed" and d["severity"] == "warning" for d in rep["diffs"])
    rep = _svg(lambda s: s.replace('font-family="sans-serif"', 'font-family="DejaVu Sans"'))
    assert rep["svg_status"] == "pass" and not any(d["kind"] == "font_assumed" for d in rep["diffs"])


@need_fixtures
@pytest.mark.parametrize("attr", ['font-weight="bold"', 'font-style="italic"', 'letter-spacing="2"',
                                  'dominant-baseline="middle"'])
def test_10_text_styles_that_change_the_glyphs_are_unmeasurable(attr):
    rep = _svg(_sub('font-size="8" text-anchor="start">VDD', f'font-size="8" {attr} text-anchor="start">VDD'))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "font_unmeasurable", rep["summary"]


# ------------------------------------------------------------------ 11: inputs that used to crash

@pytest.mark.parametrize("key", ["devices", "wires", "junctions", "labels"])
def test_11_layout_with_null_list_is_unreadable(key):
    ir, geo, _ = _resistor_svg([])
    rep = verify(parse_text(RES), {**geo, key: None})
    assert rep["ir_status"] == "unverifiable" and rep["ir_reason"] == "layout_unreadable"


def test_11_tiny_grid_is_unreadable_not_a_crash():
    ir, geo, svg = _resistor_svg([])
    rep = verify(parse_text(RES), geo, svg=svg.replace('data-grid="10"', 'data-grid="1e-320"'))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable"


def test_11_cli_svg_that_cannot_be_decoded(tmp_path):
    ir, geo, _ = _resistor_svg([])
    n, g, s, out = tmp_path / "n.json", tmp_path / "g.json", tmp_path / "x.svg", tmp_path / "r.json"
    n.write_text(json.dumps(parse_text(RES)))
    g.write_text(json.dumps(geo))
    s.write_bytes(b"<svg \xff\xfe>")
    assert cli([str(n), str(g), "--svg", str(s), "-o", str(out)]) == 2
    rep = json.loads(out.read_text())
    assert rep["ir_status"] == "pass" and rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable"


# ------------------------------------------------------------------ 13: every id of a converted document is unique

def test_13_two_rails_of_one_net_get_unique_ids():
    n, lay = _drawing([Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("b", [(10, -2), (10, -12)])])
    lay.rails.append(Rail("g", 30, 0, 5))
    doc = to_geometry(n, lay)
    ids = [w["id"] for w in doc["wires"]] + [d["id"] for d in doc["devices"]]
    assert len(ids) == len(set(ids))
    assert sorted(i for i in ids if i.startswith("rail--g")) == ["rail--g--0", "rail--g--1"]
    load(doc)                                          # the verifier reads its own conversion


# ------------------------------------------------------------------ 14: stronger checks

def test_14_svg_layer_split_or_not_reads_the_same():
    ir, geo, svg = _resistor_svg([])
    one = '<g id="wire--a" data-kind="wire"><line x1="0" y1="100" x2="400" y2="100" stroke="black"/></g>'
    two = ('<g id="wire--a" data-kind="wire"><line x1="0" y1="100" x2="100" y2="100" stroke="black"/>'
           '<line x1="100" y1="100" x2="400" y2="100" stroke="black"/></g>')
    assert one in svg
    a = verify(parse_text(RES), geo, svg=svg)
    b = verify(parse_text(RES), geo, svg=svg.replace(one, two))
    sig = [sorted((d["kind"], json.dumps(d.get("at"))) for d in r["diffs"] if d["layer"] == "svg") for r in (a, b)]
    assert a["svg_status"] == b["svg_status"] == "pass" and sig[0] == sig[1]


def test_14_svg_port_on_a_floating_wire_is_port_not_connected():
    ir, geo, svg = _resistor_svg([])
    ir = parse_text("t\n.subckt top a\nR1 a c1 1k\nR2 a c2 1k\nR3 b c3 1k\nR4 b c4 1k\n.ends\n")
    port = ('<g id="wire--f" data-kind="wire"><line x1="0" y1="-500" x2="100" y2="-500" stroke="black"/></g>'
            '<g id="port--a" data-kind="port"><circle cx="0" cy="-500" r="2" fill="white" stroke="black"/>'
            '<text x="3" y="-503" font-family="DejaVu Sans" font-size="8">a</text></g>')
    svg = svg.replace('viewBox="-30 -70 460 300"', 'viewBox="-30 -600 460 830"').replace("</svg>", port + "</svg>")
    rep = verify(ir, geo, svg=svg)
    assert "port_not_connected" in _kinds(rep, "svg"), rep["summary"]


def test_14_export_keeps_the_topology():
    from agents.loop.mocks import MockEnv
    from agents.pipeline import run_from_spice
    r = run_from_spice(ROOT / "tests" / "data" / "netlist_ir" / "samples" / "ag-1605.spi", MockEnv())
    assert r.overlaps_merged > 0
    before = verify_drawing(r.netlist, r.pipeline.layout).drawn
    after = verify_drawing(r.netlist, r.exported).drawn
    assert {d.id: d.pins for d in before.devices} == {d.id: d.pins for d in after.devices}


# ================================================================== round 3 of the re-review (run unchanged)
# Codex re-review round 3 (11 findings). The SVG layer now reads a whitelisted subset (Zhaoting,
# 2026-12-03): anything outside it is svg_unsupported / font_unmeasurable, never guessed.

from test_codex_review_fixes import _with_label  # noqa: E402


@need_fixtures
@pytest.mark.parametrize("mutate, reason", [
    (_sub('data-grid="10">', 'data-grid="10" width="0%" height="0%">'), "svg_unsupported"),
    (_sub(INN, INN[:-1] + ' style="display:none !important;display:inline">'), "svg_unsupported"),
    (_sub(INN, INN[:-1] + ' style="display:none;display:inline">'), "svg_unsupported"),
    (_sub(INN_LINE, INN_LINE.replace('stroke="black"', 'stroke="rgba(0,0,0,0)"')), "svg_unsupported"),
    (_sub(INN_LINE, '<path d="M160 100,,200 100" stroke="black"/>'), "svg_unreadable"),
    (_sub(INN_LINE, '<path d="M160 100 H200 Z 7" stroke="black"/>'), "svg_unreadable"),
    (_sub('font-size="8" text-anchor="start">VDD', 'font-size="8" style="font: italic bold 8px DejaVu Sans" '
                                                   'text-anchor="start">VDD'), "font_unmeasurable"),
    (_sub('<rect x="120" y="80" width="40" height="40"', '<rect x="120" y="80" width="40" height="40" rx="8"'),
     "svg_unsupported"),
    (_sub(INN_LINE, INN_LINE.replace('/>', ' marker-end="url(#m)"/>')), "svg_unsupported"),
    (_sub('</svg>', '<defs/></svg>'), "svg_unsupported"),
], ids=["root-0%", "important-overridden", "style-twice", "rgba-transparent", "double-comma", "number-after-Z",
        "font-shorthand", "rounded-rect", "marker", "defs"])
def test_r3_1_2_8_9_outside_the_whitelist_is_unverifiable(mutate, reason):
    rep = _svg(mutate)
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == reason, rep["summary"]
    assert rep["ir_status"] == "pass"                      # the IR result is kept


@need_fixtures
def test_r3_2_filled_open_path_counts_its_implied_closure():
    # XM2 drawn as a filled triangle by an open path: D's and S's inner ends are inside or on it,
    # G's is not (both directions of finding 2)
    rect = '<rect x="120" y="80" width="40" height="40" fill="none" stroke="black" stroke-width="1.0"/>'
    rep = _svg(_sub(rect, '<path d="M120 80 L160 80 L120 120" fill="black" stroke="none"/>'))
    detached = sorted(p["pin"] for d in rep["diffs"] if d["kind"] == "pin_detached" for p in d["pins"])
    assert detached == ["g"], rep["summary"]


def test_r3_3_rail_must_reach_a_shown_pin_even_with_a_hidden_body_on_its_net():
    from agents.ir import Device, DeviceType, Netlist, Placement
    n = Netlist("t", [Device("M1", DeviceType.NMOS, {"D": "d", "G": "x", "S": "g", "B": "g"})], ["g"], [], ["g"])
    lay = Layout("t", [Placement("M1", 0, 0, show_body=False)], rails=[Rail("g", 30, -5, 5)])
    rep = verify_drawing(n, lay)
    assert any(m.kind == "open" and "rail g reaches no pin" in m.hint for m in rep.mismatches), \
        [m.text() for m in rep.mismatches]


@pytest.mark.parametrize("left, right", [("a", "b"), ("b", "a")])
def test_r3_4_pin_at_a_joint_of_two_nets_is_reported_on_either_side(left, right):
    specs = [(1, 0, 0, "a", "g"), (2, 10, 0, "a", "g"), (3, 40, 0, "c", "g")]
    wires = [Wire(left, [(0 if left == "a" else 5, -2), (10, -2)]),
             Wire(right, [(10, -2), (20 if right == "a" else 15, -2)])]
    n, lay = _drawing(wires, dev_specs=specs)
    rep = verify_drawing(n, lay, dots=[])
    assert any(m.kind == "short" and set(m.nets) == {"a", "b"} for m in rep.mismatches), \
        [m.text() for m in rep.mismatches]


def test_r3_5_crossing_check_uses_the_swapped_pin_reading():
    # R3 drawn the other way round (allowed for a resistor): its "n" end sits on the vertical line
    from test_codex_rereview_fixes import _same_net_crossing as base
    ir, geo, svg = base([])
    svg = svg.replace('data-device="R3" data-pin="p"', 'data-device="R3" data-pin="TMP"') \
             .replace('data-device="R3" data-pin="n"', 'data-device="R3" data-pin="p"') \
             .replace('data-device="R3" data-pin="TMP"', 'data-device="R3" data-pin="n"')
    r3 = next(d for d in geo["devices"] if d["id"] == "R3")
    r3["pins"] = {"p": r3["pins"]["n"], "n": r3["pins"]["p"]}
    rep = verify(ir, geo, svg=svg)
    for layer in ("ir", "svg"):
        where = sorted(tuple(d["at"]) for d in rep["diffs"] if d["layer"] == layer and d["kind"] == "missing_junction")
        assert where == [(10, 10), (30, 10)], (layer, rep["summary"])
        assert "short" not in _kinds(rep, layer)


@need_fixtures
def test_r3_7_label_marker_and_leader_start_compared_in_root_units():
    body = ('<circle cx="200" cy="60" r="1" fill="black"/>'
            '<line data-kind="label-leader" x1="200.000005" y1="60" x2="185" y2="50" stroke="black" stroke-width="0.5"/>'
            '<text x="183" y="50" font-family="sans-serif" font-size="8" text-anchor="end">VOUT</text>')
    rep = _svg(_with_label(body))
    assert _kinds(rep, "svg") & {"label_unreadable", "off_grid"}, rep["summary"]


@need_fixtures
def test_r3_9_missing_matplotlib_is_font_unmeasurable(monkeypatch):
    import acceptance.svg as svgmod
    monkeypatch.setattr(svgmod, "_FONT", None)
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    rep = _svg()
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "font_unmeasurable"
    assert rep["ir_status"] == "pass"


def test_r3_10_tiny_control_voltage_is_not_a_current_sense():
    def role(value):
        ir = parse_text(f"t\nV1 a b {value}\nF1 c 0 V1 2\nR1 a 0 1k\nR2 b 0 1k\nR3 c 0 1k\n")
        return next(d for d in ir["devices"] if d["id"] == "V1").get("role")
    assert role("0") == "current_sense"
    assert role("1e-1000027") is None and role("0." + "0" * 400 + "1") is None
    assert spice_number("1e-1000027") is None


def test_r3_11_top_level_global_port_keeps_its_value_and_order():
    ir = parse_text("t\n.global VDD\n.subckt dut VDD y\nR1 VDD y 1k\nR2 y 0 1k\n.ends\n")
    assert ir["ports"] == ["VDD", "y"]


def test_r3_11_export_keeps_crossing_t_and_label():
    """The export step merges an overlap; crossing (no dot), dotted T and a label keep their reading."""
    from agents.export import merge_overlaps
    from agents.ir import NetLabel
    specs = [(1, 0, 0, "a", "g"), (2, 10, 0, "b", "g"), (3, 20, 0, "a", "g"), (4, 10, -14, "x", "b"),
             (5, 30, 0, "a", "g")]
    wires = [Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("a", [(5, -6), (15, -6)]),   # overlap
             Wire("a", [(20, -6), (30, -6), (30, -2)]),                                              # corner
             Wire("b", [(10, -2), (10, -12)])]                                                      # crossing
    n, lay = _drawing(wires, dev_specs=specs)
    lay.labels.append(NetLabel("a", 25, -6))
    exported, merged = merge_overlaps(lay)
    assert merged > 0
    want = {"R1": "a", "R3": "a", "R5": "a", "R2": "b"}
    for drawing in (lay, exported):
        rep = verify_drawing(n, drawing)
        p_net = {d.id: d.pins["P"] for d in rep.drawn.devices}
        groups = {}
        for dev, net in want.items():
            groups.setdefault(net, set()).add(p_net[dev])
        assert all(len(v) == 1 for v in groups.values()) and len(set().union(*groups.values())) == 2
        assert p_net["R2"] == {d.id: d.pins for d in rep.drawn.devices}["R4"]["N"]
    before = {d.id: d.pins for d in verify_drawing(n, lay).drawn.devices}
    after = {d.id: d.pins for d in verify_drawing(n, exported).drawn.devices}
    assert before == after


# ================================================================== round 4 of the re-review (serious bugs only)

def _with(svg, extra):
    return svg.replace("</svg>", extra + "</svg>")


def test_r4_1_roleless_short_is_not_let_through():
    ir, geo, svg = _resistor_svg([])
    short = ('<polyline points="200,100 200,200" fill="none" stroke="black"/>'
             '<circle cx="200" cy="100" r="1.5" fill="black"/><circle cx="200" cy="200" r="1.5" fill="black"/>')
    rep = verify(parse_text(RES), geo, svg=_with(svg, short))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unsupported", rep["summary"]
    assert rep["ir_status"] == "pass"
    # the same drawing in proper groups is read, and is a short
    grouped = ('<g id="wire--x" data-kind="wire"><line x1="200" y1="100" x2="200" y2="200" stroke="black"/></g>'
               '<g id="junction--x0" data-kind="junction"><circle cx="200" cy="100" r="1.5" fill="black"/></g>'
               '<g id="junction--x1" data-kind="junction"><circle cx="200" cy="200" r="1.5" fill="black"/></g>')
    assert "short" in _kinds(verify(parse_text(RES), geo, svg=_with(svg, grouped)), "svg")
    # a circle inside a wire group is not a dot either
    in_wire = svg.replace('<g id="wire--a" data-kind="wire"><line x1="0" y1="100" x2="400" y2="100" stroke="black"/>',
                          '<g id="wire--a" data-kind="wire"><line x1="0" y1="100" x2="400" y2="100" stroke="black"/>'
                          '<circle cx="100" cy="100" r="1.5" fill="black"/>')
    assert verify(parse_text(RES), geo, svg=in_wire)["svg_reason"] == "svg_unsupported"
    # decoration that touches nothing is fine
    frame = '<rect x="-25" y="-65" width="450" height="290" fill="none" stroke="gray"/>'
    assert verify(parse_text(RES), geo, svg=_with(svg, frame))["svg_status"] == "pass"


@need_fixtures
def test_r4_2_mos_drawn_with_the_wrong_polarity():
    rep = _svg(_sub('data-device="XM1" data-type="nmos"', 'data-device="XM1" data-type="pmos"'))
    assert any(d["kind"] == "type_mismatch" and d.get("device") == "XM1" for d in rep["diffs"]
               if d["layer"] == "svg"), rep["summary"]


def test_r4_2_bjt_drawn_with_the_wrong_polarity():
    from acceptance.compare import check_devices
    ir = parse_text("t\n.model qn NPN\nQ1 c b e qn\nR1 c 0 1k\nR2 b 0 1k\nR3 e 0 1k\n")
    pins = {"c": (0, 0), "b": (0, 1), "e": (0, 2)}
    wrong = check_devices({**ir, "devices": [d for d in ir["devices"] if d["id"] == "Q1"]},
                          {"Q1": {"type": "bjt", "polarity": "pnp", "pins": pins}})
    right = check_devices({**ir, "devices": [d for d in ir["devices"] if d["id"] == "Q1"]},
                          {"Q1": {"type": "bjt", "polarity": "npn", "pins": pins}})
    assert [e["type"] for e in wrong] == ["type_mismatch"] and right == []


def test_r4_3_dots_on_a_legal_same_net_crossing_with_a_reversed_resistor():
    from test_codex_rereview_fixes import _same_net_crossing as base
    ir, geo, svg = base([(10, 10), (30, 10)])
    svg = svg.replace('data-device="R3" data-pin="p"', 'data-device="R3" data-pin="TMP"') \
             .replace('data-device="R3" data-pin="n"', 'data-device="R3" data-pin="p"') \
             .replace('data-device="R3" data-pin="TMP"', 'data-device="R3" data-pin="n"')
    r3 = next(d for d in geo["devices"] if d["id"] == "R3")
    r3["pins"] = {"p": r3["pins"]["n"], "n": r3["pins"]["p"]}
    rep = verify(ir, geo, svg=svg)
    assert rep["svg_status"] == "pass" and rep["ir_status"] == "pass", rep["summary"]


def test_r4_4_port_reached_only_by_an_implied_body_needs_no_label(tmp_path):
    """Decision A (Zhaoting 2026-12-03): same rule as the Layout gate."""
    sp = tmp_path / "t.spi"
    sp.write_text("t\n.subckt top D G S VSS\nM1 D G S VSS nmos\n.model nmos NMOS\n.ends\n.end\n")
    from agents.loop.mocks import MockEnv
    from agents.pipeline import run_from_spice
    r = run_from_spice(sp, MockEnv())
    assert r.acceptance["ir_status"] == "pass", r.acceptance["summary"]
    assert not any(d["kind"] == "missing_port_label" for d in r.acceptance["diffs"])
    # a port that also has a shown pin still needs its label
    ir = parse_text("t\n.subckt top D G VSS\nM1 D G VSS VSS nmos\n.model nmos NMOS\n.ends\n")
    devs = [{"id": "M1", "type": "mosfet", "body": "implied", "pins": {"d": [0, 0], "g": [-2, 2], "s": [0, 4]}}]
    rep = verify(ir, _lay(devs, [], labels=[("D", (0, 0)), ("G", (-2, 2))]))
    assert "missing_port_label" in _kinds(rep, "ir"), rep["summary"]


@need_fixtures
def test_r4_5_path_must_start_with_m():
    rep = _svg(_sub(INN_LINE, '<path d="H200" transform="translate(160 100)" stroke="black"/>'))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable", rep["summary"]
    rep = _svg(_sub(INN_LINE, '<path d="M0 0 H40" transform="translate(160 100)" stroke="black"/>'))
    assert rep["svg_status"] == "pass", rep["summary"]


# ================================================================== round 5 of the re-review (plan agreed with Codex)

def test_r5_1_leader_marked_line_in_a_wire_group_cannot_hide_a_short():
    ir, geo, svg = _resistor_svg([])
    dots = ('<g id="junction--s0" data-kind="junction"><circle cx="200" cy="100" r="1.5" fill="black"/></g>'
            '<g id="junction--s1" data-kind="junction"><circle cx="200" cy="200" r="1.5" fill="black"/></g>')
    head = '<g id="wire--a" data-kind="wire"><line x1="0" y1="100" x2="400" y2="100" stroke="black"/>'
    hidden = svg.replace(head, head + '<line data-kind="label-leader" x1="200" y1="100" x2="200" y2="200" '
                                      'stroke="black"/>')
    rep = verify(parse_text(RES), geo, svg=_with(hidden, dots))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unsupported", rep["summary"]
    plain = svg.replace(head, head + '<line x1="200" y1="100" x2="200" y2="200" stroke="black"/>')
    assert "short" in _kinds(verify(parse_text(RES), geo, svg=_with(plain, dots)), "svg")


def test_r5_1_role_group_inside_a_device_group_is_unsupported():
    ir, geo, svg = _resistor_svg([])
    nested = svg.replace('<g id="dev--R1" data-kind="device" data-device="R1" data-type="resistor">',
                         '<g id="dev--R1" data-kind="device" data-device="R1" data-type="resistor">'
                         '<g id="wire--z" data-kind="wire"><line x1="0" y1="100" x2="0" y2="200" stroke="black"/></g>')
    rep = verify(parse_text(RES), geo, svg=nested)
    assert rep["svg_reason"] == "svg_unsupported", rep["summary"]


def _single_crossing(dot):
    """a: y=10 from R1.p to R2.p; R3 drawn the other way round, its 'n' end at the top of a vertical
    line that crosses a at (10, 10) and ends at (10, 20). With the dot, that is R3's only connection."""
    ir_text = "t\nR1 a c1 1k\nR2 a c2 1k\nR3 a c3 1k\n"
    _, geo, svg = _resistor_svg([dot] if dot else [])
    for k in ("dev--R4", "pin--R4--p", "pin--R4--n", "wire--b1", "wire--b2"):
        svg = re.sub(rf'<g id="{k}"[^>]*>.*?</g>\n?', "", svg)
    svg = svg.replace('data-device="R3" data-pin="p"', 'data-device="R3" data-pin="TMP"') \
             .replace('data-device="R3" data-pin="n"', 'data-device="R3" data-pin="p"') \
             .replace('data-device="R3" data-pin="TMP"', 'data-device="R3" data-pin="n"')
    geo["devices"] = [d for d in geo["devices"] if d["id"] != "R4"]
    r3 = next(d for d in geo["devices"] if d["id"] == "R3")
    r3["pins"] = {"p": r3["pins"]["n"], "n": r3["pins"]["p"]}
    geo["wires"] = [w for w in geo["wires"] if w["id"] in ("w0", "w1")]
    geo["junctions"] = [list(dot)] if dot else []
    return parse_text(ir_text), geo, svg


def test_r5_2_dot_that_is_the_only_path_to_a_reversed_resistor_is_legal():
    ir, geo, svg = _single_crossing((10, 10))
    rep = verify(ir, geo, svg=svg)
    assert rep["svg_status"] == "pass" and rep["ir_status"] == "pass", rep["summary"]
    # a dot really joining two different nets is still reported, as a short and as a wrong dot
    ir, geo, svg = _resistor_svg([(10, 10), (30, 10)])
    kinds = _kinds(verify(parse_text(RES), geo, svg=svg), "svg")
    assert {"short", "extra_junction"} <= kinds


@need_fixtures
@pytest.mark.parametrize("mutate", [
    _sub('data-device="XM1" data-type="nmos"', 'data-device="XM1" data-type="mosfet"'),
    _sub('data-device="XM1" data-type="nmos"', 'data-device="XM1" data-type="widget"'),
    _sub('data-device="XM1" data-type="nmos"', 'data-device="XM1"'),
    _sub('<g id="dev--XM1" data-kind="device"', '<g id="dev--XM1b" data-kind="device" data-device="XM1" '
         'data-type="pmos"><rect x="40" y="80" width="40" height="40" fill="none" stroke="black"/></g>'
         '<g id="dev--XM1" data-kind="device"'),
], ids=["generic-mosfet", "unknown", "missing", "second-group"])
def test_r5_3_device_type_must_be_checkable(mutate):
    rep = _svg(mutate)
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unsupported", rep["summary"]
    assert rep["ir_status"] == "pass"


@need_fixtures
@pytest.mark.parametrize("empty", ['<polygon points=""/>', '<polyline points="" stroke="black"/>',
                                   '<path d="" stroke="black"/>'])
def test_r5_4_empty_shapes_do_not_break_a_passing_report(empty, tmp_path):
    ir, geo, svg = _ota()
    svg = svg.replace("</svg>", empty + "</svg>")
    rep = verify(ir, geo, svg=svg)
    assert rep["ir_status"] == rep["svg_status"] == "pass", rep["summary"]
    n, g, s = tmp_path / "n.json", tmp_path / "g.json", tmp_path / "x.svg"
    n.write_text(json.dumps(ir))
    g.write_text(json.dumps(geo))
    s.write_text(svg)
    assert cli([str(n), str(g), "--svg", str(s)]) == 0
