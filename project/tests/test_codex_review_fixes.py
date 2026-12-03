"""Regression tests for the Codex review of 2026-12-03 (run 20261203-060657-...; 14 findings) and for
Yaohui's answers in members/Yeyaohui11/YAOHUI_ALIGN_CN.md (2026-12-03). One test (or group) per
finding; the finding number is in each name.  Run:  python -m pytest tests"""
import copy
import json
import math
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from acceptance import verify  # noqa: E402
from acceptance.__main__ import main as cli  # noqa: E402
from acceptance.convert import dec, enc  # noqa: E402
from agents.ir import (Device, DeviceType, Layout, NetLabel, Netlist, Placement, PortPlacement,  # noqa: E402
                       Rail, Side, Wire)
from agents.junctions import junctions  # noqa: E402
from agents.verify.extract import verify_drawing  # noqa: E402
from netlist_ir.parser import ParseError, parse_text, spice_number  # noqa: E402

FIX = Path(os.environ.get("FIXTURES_DIR", ROOT.parent / "members" / "Zhaoting-Zhou" / "fixtures"))
OTA = FIX / "five_t_ota" / "ok"
need_fixtures = pytest.mark.skipif(not OTA.exists(), reason="shared fixtures not present")


def _kinds(rep, layer):
    return {d["kind"] for d in rep["diffs"] if d["layer"] == layer and d["severity"] == "error"}


# ------------------------------------------------------------------ 1, 2, 3, 13: parser

@pytest.mark.parametrize("text, code", [
    ("t\n.subckt a IN OUT\nR1 in OUT 1k\n.ends\nX1 n1 n2 a\nR2 n1 0 1k\nR3 n2 0 1k\n", "parse_failed"),
    ("t\n.global VDD\n.subckt a x\nR1 x vdd 1k\n.ends\nX1 n a\nR2 VDD n 1k\nR3 n 0 1k\n", "parse_failed"),
    ("t\n.subckt a 0 x\nR1 x 0 1k\n.ends\nX1 n m a\nR2 n 0 1k\nR3 m 0 1k\n", "parse_failed"),
    ("t\n.subckt b p\nR1 p n 1k\nR9 n 0 1k\n.ends\n.subckt a q\nX2 q b\nR2 q X2.n 1k\nR8 X2.n 0 1k\n.ends\n"
     "X1 t a\nR3 t 0 1k\n", "net_name_collision"),
    ("t\n.model 123 NPN\n.model npn NPN\nQ1 c b e npn 123\nR1 c 0 1k\nR2 b 0 1k\nR3 e 0 1k\n", "ambiguous_bjt"),
    ("t\n.model qn NPN\nQ1 c b e qn OFF\nR1 c 0 1k\nR2 b 0 1k\nR3 e 0 1k\n", "ambiguous_bjt"),
], ids=["1-port-case", "1-global-case", "1-port-0", "2-nested-collision", "3-q-ambiguous", "3-q-off"])
def test_1_2_3_parser_refuses_silent_merges(text, code):
    with pytest.raises(ParseError) as e:
        parse_text(text)
    assert e.value.code == code


def test_3_q_lines_that_have_one_reading_still_parse():
    for tail in ("qn", "qn 2"):
        ir = parse_text(f"t\n.model qn NPN\nQ1 c b e {tail}\nR1 c 0 1k\nR2 b 0 1k\nR3 e 0 1k\n")
        assert sorted(ir["devices"][0]["pins"]) == ["b", "c", "e"]


def test_13_numbers():
    got = [spice_number(v) for v in ["2e", "2e999", "1e-999", "2ex", "2e3", "1meg", "10fF", "0"]]
    assert got[:4] == [None] * 4
    assert got[4:] == [2000.0, 1e6, pytest.approx(1e-14), 0.0]


# ------------------------------------------------------------------ Yaohui 4 and 5

def test_yaohui_4_id_encoding_is_unique_and_reversible():
    names = ["VOUT", "X1.n1", "VCM-VGS22", "a--b", "50%", "Ω1", "x y", "a-b", "a%2Db"]
    codes = [enc(x) for x in names]
    assert len(set(codes)) == len(names) and all(dec(c) == x for c, x in zip(codes, names))
    assert enc("a--b") == "a%2D%2Db" and "--" not in "".join(codes) and enc("50%") == "50%25"


def test_yaohui_5_same_net_crossing_gets_a_dot_split_or_not():
    n = Netlist("x", [], [], [], [])
    whole = Layout("x", [], wires=[Wire("a", [(0, 5), (10, 5)]), Wire("a", [(5, 0), (5, 10)])])
    split = Layout("x", [], wires=[Wire("a", [(0, 5), (5, 5)]), Wire("a", [(5, 5), (10, 5)]),
                                   Wire("a", [(5, 0), (5, 5)]), Wire("a", [(5, 5), (5, 10)])])
    assert junctions(n, whole) == junctions(n, split) == [(5, 5)]
    other = Layout("x", [], wires=[Wire("a", [(0, 5), (10, 5)]), Wire("b", [(5, 0), (5, 10)])])
    assert junctions(n, other) == []                    # different nets: a crossing, no dot


# ------------------------------------------------------------------ 7: splitting changes nothing

def _lay(devs, wires, dots=(), labels=()):
    return {"layout_version": "0.1-draft", "devices": copy.deepcopy(devs), "wires": copy.deepcopy(wires),
            "junctions": [list(p) for p in dots], "labels": [{"text": t, "at": list(p)} for t, p in labels]}


_T_DEVS = [{"id": "R1", "type": "resistor", "pins": {"p": [0, 10], "n": [0, 14]}},
           {"id": "R2", "type": "resistor", "pins": {"p": [20, 10], "n": [20, 14]}},
           {"id": "R3", "type": "resistor", "pins": {"p": [10, 0], "n": [10, -4]}}]
_MAIN = [{"id": "h", "from": [0, 10], "to": [20, 10]}]
_MAIN_SPLIT = [{"id": "h1", "from": [0, 10], "to": [10, 10]}, {"id": "h2", "from": [10, 10], "to": [20, 10]}]
_BRANCH = [{"id": "v", "from": [10, 0], "to": [10, 10]}]


def _signature(rep):
    return sorted((d["kind"], d.get("net"), json.dumps(d.get("actual"), sort_keys=True))
                  for d in rep["diffs"] if d["severity"] == "error")


@pytest.mark.parametrize("branch_net", ["a", "b"])
def test_7_undotted_t_reads_the_same_split_or_not(branch_net):
    ir = parse_text(f"t\nR1 a c1 1k\nR2 a c2 1k\nR3 {branch_net} c3 1k\n")
    whole = verify(ir, _lay(_T_DEVS, _MAIN + _BRANCH))
    split = verify(ir, _lay(_T_DEVS, _MAIN_SPLIT + _BRANCH))
    assert _signature(whole) == _signature(split)
    assert "ambiguous_t" in _kinds(whole, "ir")
    # the straight line keeps R1.p and R2.p together; only the branch is cut
    opens = [d for d in whole["diffs"] if d["kind"] == "open"]
    if branch_net == "a":
        assert opens and [{"device": "R3", "pin": "p"}] in opens[0]["actual"]
    else:
        assert not opens


def _drawing(wires, ports=(), dev_specs=None):
    """Resistors (id, x, y, P net, N net) with P at (x, y-2) and N at (x, y+2); the N pins on net g
    sit on a ground rail."""
    specs = dev_specs or [(1, 0, 0, "a", "g"), (2, 10, 0, "b", "g"), (3, 20, 0, "a", "g"), (4, 10, -14, "x", "b")]
    devs = [Device(f"R{i}", DeviceType.RESISTOR, {"P": p, "N": nn}) for i, x, y, p, nn in specs]
    pls = [Placement(f"R{i}", x, y) for i, x, y, p, nn in specs]
    on_g = [(x, y + 2) for i, x, y, p, nn in specs if nn == "g"]
    rails = [Rail("g", yy, min(x for x, y in on_g if y == yy) - 1, max(x for x, y in on_g if y == yy) + 1)
             for yy in sorted({y for _, y in on_g})]
    n = Netlist("t", devs, [q.net for q in ports], [], ["g"])
    return n, Layout("t", pls, ports=list(ports), rails=rails, wires=wires)


def test_7_layout_layer_crossing_split_or_not_is_never_a_short():
    a_whole = [Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)])]
    a_split = [Wire("a", [(0, -2), (0, -6), (10, -6)]), Wire("a", [(10, -6), (20, -6), (20, -2)])]
    b_whole = [Wire("b", [(10, -2), (10, -12)])]
    b_split = [Wire("b", [(10, -2), (10, -6)]), Wire("b", [(10, -6), (10, -12)])]
    for wa in (a_whole, a_split):
        for wb in (b_whole, b_split):
            n, lay = _drawing(wa + wb)
            rep = verify_drawing(n, lay)
            assert not [m for m in rep.mismatches if m.kind in ("short", "open")], [m.text() for m in rep.mismatches]


def test_7_layout_layer_t_without_dot_split_or_not():
    # b's straight line R1.P - R3.P at y=-6; R2.P (net a) comes up to its middle without a dot
    specs = [(1, 0, 0, "b", "g"), (2, 10, 0, "a", "g"), (3, 20, 0, "b", "g")]
    main = [Wire("b", [(0, -2), (0, -6), (20, -6), (20, -2)])]
    main_split = [Wire("b", [(0, -2), (0, -6), (10, -6)]), Wire("b", [(10, -6), (20, -6), (20, -2)])]
    branch = [Wire("a", [(10, -2), (10, -6)])]
    seen = []
    for m in (main, main_split):
        n, lay = _drawing(m + branch, dev_specs=specs)
        rep = verify_drawing(n, lay, dots=[])
        seen.append(sorted((x.kind, tuple(x.nets)) for x in rep.mismatches))
    assert seen[0] == seen[1] == [("short", ("a", "b"))]


# ------------------------------------------------------------------ 6: a port must reach its net

def test_6_port_on_a_floating_wire_fails_both_layers():
    ir = parse_text("t\n.subckt top a\nR1 a c1 1k\nR2 a c2 1k\n.ends\n")
    devs = [{"id": "R1", "type": "resistor", "pins": {"p": [0, 0], "n": [0, 4]}},
            {"id": "R2", "type": "resistor", "pins": {"p": [10, 0], "n": [10, 4]}}]
    rep = verify(ir, _lay(devs, [{"id": "w", "from": [30, 0], "to": [40, 0]}], labels=[("a", (30, 0))]))
    assert rep["ir_status"] == "fail" and "port_not_connected" in _kinds(rep, "ir")
    # Layout layer: the port touches a wire, but that wire reaches no pin of a
    n, lay = _drawing([Wire("a", [(30, -6), (40, -6)])], ports=[PortPlacement("a", 30, -6, Side.LEFT)])
    hints = [m.hint for m in verify_drawing(n, lay).mismatches if m.kind == "open"]
    assert any("reaches no pin" in h for h in hints)


def test_yaohui_3_label_on_an_undotted_crossing_is_refused():
    n, lay = _drawing([Wire("a", [(0, -2), (0, -6), (20, -6), (20, -2)]), Wire("b", [(10, -2), (10, -12)])])
    lay.labels.append(NetLabel("a", 10, -6))
    assert any("without a junction dot" in m.hint for m in verify_drawing(n, lay).mismatches)


# ------------------------------------------------------------------ 8: net reached only by hidden bodies

def test_8_net_reached_only_by_implied_bodies_is_compared():
    ir = parse_text("t\nM1 d1 g1 s1 gnd nmos\nM2 d2 g2 s2 gnd nmos\n")
    devs = [{"id": "M1", "type": "mosfet", "body": "implied", "pins": {"d": [0, 0], "g": [-2, 2], "s": [0, 4]}},
            {"id": "M2", "type": "mosfet", "body": "implied", "pins": {"d": [10, 0], "g": [8, 2], "s": [10, 4]}}]
    rep = verify(ir, _lay(devs, []))
    m = rep["metrics"]["ir"]
    assert rep["ir_status"] == "pass" and m["nets_matched"] == m["nets_total"] == 7, rep["summary"]


# ------------------------------------------------------------------ 4, 5, 10, 11 + Yaohui 1, 2, 8: SVG layer

def _ota():
    return (json.loads((OTA / "netlist.json").read_text()), json.loads((OTA / "geometry.json").read_text()),
            (OTA / "expected.svg").read_text())


def _svg(mutate=None):
    ir, geo, svg = _ota()
    if mutate:
        svg = mutate(svg)
    return verify(ir, geo, svg=svg)


def _sub(old, new):
    def f(s):
        assert s.count(old) == 1, old
        return s.replace(old, new)
    return f


@need_fixtures
def test_svg_ok_still_passes_and_records_the_font():
    rep = _svg()
    assert rep["svg_status"] == "pass", rep["summary"]
    tm = rep["metrics"]["svg"]["text_measure"]
    assert tm["font"] == "DejaVu Sans" and tm["file"].endswith(".ttf") and tm["tool_version"].startswith("matplotlib")


INN = '<g id="wire--INN--0" data-kind="wire" data-net="INN">'
INN_LINE = '<line x1="160" y1="100" x2="200" y2="100" stroke="black" stroke-width="1.0" stroke-linecap="butt"/>'


@need_fixtures
@pytest.mark.parametrize("mutate", [
    _sub(INN, INN[:-1] + ' style="display:none">'),
    _sub(INN, INN[:-1] + ' visibility="hidden">'),
    _sub(INN, INN[:-1] + ' opacity="0">'),
    _sub(INN_LINE, INN_LINE.replace('stroke="black"', 'stroke="none"')),
    _sub(INN, INN[:-1] + ' transform="translate(1000,0)">'),
], ids=["display-none", "visibility-hidden", "opacity-0", "stroke-none", "moved-off-canvas"])
def test_4_a_wire_that_is_not_visibly_there_is_not_drawn(mutate):
    rep = _svg(mutate)
    assert rep["svg_status"] == "fail" and _kinds(rep, "svg") & {"open", "floating_label"}, rep["summary"]


@need_fixtures
def test_4_transforms_are_applied_yaohui_1():
    shifted = INN_LINE.replace('x1="160"', 'x1="150"').replace('x2="200"', 'x2="190"')
    rep = _svg(lambda s: _sub(INN_LINE, shifted)(_sub(INN, INN[:-1] + ' transform="translate(10 0)">')(s)))
    assert rep["svg_status"] == "pass", rep["summary"]
    halved = INN_LINE.replace('x1="160" y1="100" x2="200" y2="100"', 'x1="80" y1="50" x2="100" y2="50"') \
        .replace('stroke-width="1.0"', 'stroke-width="0.5"')
    rep = _svg(lambda s: _sub(INN_LINE, halved)(_sub(INN, INN[:-1] + ' transform="scale(2)">')(s)))
    assert rep["svg_status"] == "pass", rep["summary"]
    rep = _svg(_sub(INN, INN[:-1] + ' transform="translate(5,0)">'))
    assert "off_grid" in _kinds(rep, "svg")
    rep = _svg(_sub(INN, INN[:-1] + ' transform="wobble(3)">'))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable"


@need_fixtures
@pytest.mark.parametrize("mutate", [
    _sub(INN, INN[:-1] + ' clip-path="url(#c)">'),
    _sub(INN, INN[:-1] + ' filter="url(#f)">'),
    _sub(INN_LINE, '<path d="M160 100 Q180 90 200 100" stroke="black"/>'),
    _sub('<g id="port--INP"', '<use href="#x"/><g id="port--INP"'),
], ids=["clip-path", "filter", "curved-wire", "use"])
def test_4_features_the_checker_cannot_judge_are_unverifiable(mutate):
    rep = _svg(mutate)
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unsupported", rep["summary"]


@need_fixtures
def test_4_straight_path_is_a_wire():
    rep = _svg(_sub(INN_LINE, '<path d="M160 100 H200" stroke="black" stroke-width="1"/>'))
    assert rep["svg_status"] == "pass", rep["summary"]


@need_fixtures
def test_4_empty_device_zero_dot_and_inherited_stroke():
    dev = re.search(r'(<g id="dev--XM1"[^>]*>)(.*?)(</g>)', _ota()[2])
    rep = _svg(_sub(dev.group(0), dev.group(1) + dev.group(3)))
    assert "missing_device" in _kinds(rep, "svg")
    rep = _svg(_sub('cx="70" cy="60" r="1.5"', 'cx="70" cy="60" r="0"'))
    assert "missing_junction" in _kinds(rep, "svg")
    vdd = '<line x1="0" y1="0" x2="200" y2="0" stroke="black" stroke-width="2.0" stroke-linecap="butt"/>'
    rep = _svg(lambda s: _sub(vdd, vdd.replace(' stroke-width="2.0"', ''))(
        _sub('<g id="rail--VDD" data-kind="rail" data-net="VDD">',
             '<g id="rail--VDD" data-kind="rail" data-net="VDD" style="stroke-width: 60">')(s)))
    assert "viewbox_clip" in _kinds(rep, "svg")


@need_fixtures
def test_yaohui_2_font_other_than_dejavu_is_unmeasurable():
    rep = _svg(_sub('font-family="sans-serif" font-size="8" text-anchor="start">VDD',
                    'font-family="Arial" font-size="8" text-anchor="start">VDD'))
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "font_unmeasurable"


@need_fixtures
def test_5_pin_lead_must_touch_its_symbol():
    lead = '<line x1="130" y1="90" x2="130" y2="80"'
    rep = _svg(_sub(lead, '<line x1="130" y1="60" x2="130" y2="80"'))   # inner end pulled off the symbol
    assert rep["svg_status"] == "fail" and _kinds(rep, "svg") & {"pin_detached", "pin_misaligned"}


@need_fixtures
def test_5_rail_text_must_be_near_its_line():
    rep = _svg(_sub('<text x="0" y="-4" font-family="sans-serif" font-size="8" text-anchor="start">VDD',
                    '<text x="100" y="150" font-family="sans-serif" font-size="8" text-anchor="start">VDD'))
    assert "label_detached" in _kinds(rep, "svg")


def _with_label(body):
    return _sub('<g id="port--INP"', f'<g id="label--VOUT--0" data-kind="label" data-net="VOUT">{body}</g><g id="port--INP"')


TXT = '<text x="{x}" y="{y}" font-family="sans-serif" font-size="8">VOUT</text>'


@need_fixtures
def test_yaohui_8_labels_leaders():
    leader = '<line data-kind="label-leader" x1="200" y1="60" x2="{x}" y2="{y}" stroke="black" stroke-width="0.5"/>'
    ok = _svg(_with_label(leader.format(x=185, y=50) + TXT.format(x=183, y=50).replace('<text ', '<text text-anchor="end" ')))
    assert ok["svg_status"] == "pass", ok["summary"]
    dot = _svg(_with_label('<circle cx="200" cy="60" r="1" fill="black"/>' + TXT.format(x=203, y=57)))
    assert dot["svg_status"] == "pass", dot["summary"]
    touch = _svg(_with_label(leader.format(x=200, y=110) + TXT.format(x=203, y=116)))
    assert "leader_touches_net" in _kinds(touch, "svg")
    data_at = _svg(lambda s: _sub('<g id="label--VOUT--0" data-kind="label"',
                                  '<g id="label--VOUT--0" data-kind="label" data-at="20 6"')(
        _with_label(TXT.format(x=203, y=57))(s)))
    assert "label_unreadable" in _kinds(data_at, "svg")
    far = _svg(_with_label('<circle cx="200" cy="60" r="1" fill="black"/>' + TXT.format(x=100, y=180)))
    assert "label_detached" in _kinds(far, "svg")


def _resistor_svg(dots):
    """Nets a (y=10, x 0..40) and b (down at x=10, across y=20, up at x=30) cross twice."""
    pins = {"R1": {"p": (0, 10), "n": (0, 14)}, "R2": {"p": (40, 10), "n": (40, 14)},
            "R3": {"p": (10, 0), "n": (10, -4)}, "R4": {"p": (30, 0), "n": (30, -4)}}
    wires = [("a", [(0, 10), (40, 10)]), ("b0", [(10, 0), (10, 20)]), ("b1", [(10, 20), (30, 20)]),
             ("b2", [(30, 20), (30, 0)])]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-30 -70 460 300" data-grid="10">']
    for k, (name, pts) in enumerate(wires):
        (x1, y1), (x2, y2) = pts
        out.append(f'<g id="wire--{name}" data-kind="wire"><line x1="{x1*10}" y1="{y1*10}" x2="{x2*10}" '
                   f'y2="{y2*10}" stroke="black"/></g>')
    for dev, pp in pins.items():
        (px, py), (nx, ny) = pp["p"], pp["n"]
        s = 1 if ny > py else -1
        top, bot = min(py + s, ny - s) * 10, max(py + s, ny - s) * 10
        out.append(f'<g id="dev--{dev}" data-kind="device" data-device="{dev}" data-type="resistor">'
                   f'<rect x="{px*10-5}" y="{top}" width="10" height="{bot-top}" fill="none" stroke="black"/></g>')
        for pin, (x, y) in pp.items():
            inner = (y + s) if pin == "p" else (y - s)
            out.append(f'<g id="pin--{dev}--{pin}" data-kind="pin" data-device="{dev}" data-pin="{pin}">'
                       f'<line x1="{x*10}" y1="{inner*10}" x2="{x*10}" y2="{y*10}" stroke="black"/></g>')
    for k, (x, y) in enumerate(dots):
        out.append(f'<g id="junction--{k}" data-kind="junction"><circle cx="{x*10}" cy="{y*10}" r="1.5" fill="black"/></g>')
    out.append("</svg>")
    geo = {"layout_version": "0.1-draft",
           "devices": [{"id": d, "type": "resistor", "pins": {k: list(v) for k, v in pp.items()}} for d, pp in pins.items()],
           "wires": [{"id": f"w{k}", "from": list(p[0]), "to": list(p[1])} for k, (_, p) in enumerate(wires)],
           "junctions": [], "labels": []}
    return parse_text("t\nR1 a c1 1k\nR2 a c2 1k\nR3 b c3 1k\nR4 b c4 1k\n"), geo, "\n".join(out)


def test_10_two_wrong_crossing_dots_are_both_reported():
    ir, geo, svg = _resistor_svg([])
    assert verify(ir, geo, svg=svg)["svg_status"] == "pass"
    ir, geo, svg = _resistor_svg([(10, 10), (30, 10)])
    rep = verify(ir, geo, svg=svg)
    where = sorted(tuple(d["at"]) for d in rep["diffs"] if d["kind"] == "extra_junction")
    assert where == [(10, 10), (30, 10)], rep["summary"]


@pytest.mark.parametrize("root", ['data-grid="0"', 'data-grid="nan"', 'viewBox="0 0 0 10"'])
def test_11_bad_grid_or_viewbox_is_unverifiable_not_a_crash(root):
    ir, geo, svg = _resistor_svg([])
    svg = svg.replace('data-grid="10"', root) if "grid" in root else svg.replace('viewBox="-30 -70 460 300"', root)
    rep = verify(ir, geo, svg=svg)
    assert rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable"
    assert rep["ir_status"] == "pass"                  # the IR result is kept


def test_11_cli_bad_alessio_layout_is_unverifiable(tmp_path):
    ir, geo, _ = _resistor_svg([])
    n, l = tmp_path / "n.json", tmp_path / "l.json"
    n.write_text(json.dumps(ir))
    l.write_text(json.dumps({"schema_version": "0.1", "circuit": "t", "placements": "oops"}))
    assert cli([str(n), str(l)]) == 2
    l.write_text(json.dumps({"schema_version": "9.9", "circuit": "t", "placements": []}))
    assert cli([str(n), str(l), "-o", str(tmp_path / "r.json")]) == 2
    assert json.loads((tmp_path / "r.json").read_text())["ir_reason"] == "unsupported_version"


# ------------------------------------------------------------------ 12: the picture is the accepted layout

def test_12_formal_flow_renders_the_exported_layout(tmp_path):
    from agents.loop.mocks import MockEnv
    from agents.pipeline import run_from_spice
    sp = ROOT / "tests" / "data" / "netlist_ir" / "samples" / "ag-1605.spi"
    env = MockEnv()
    drawn = []
    env.render = lambda n, layout, path: drawn.append(layout) or path
    r = run_from_spice(sp, env, picture=str(tmp_path / "x.png"))
    assert r.overlaps_merged > 0                       # the export step really changed the layout
    assert len(drawn) == 1 and drawn[0] is r.exported and r.pipeline.picture == str(tmp_path / "x.png")
