"""Shared fixtures (members/Zhaoting-Zhou/fixtures, v0.1) through the project's acceptance check,
both layers (SHARED_WORK_CN.md item 3 decision 5: statuses exactly; error diffs as an unordered set of
kind + the location fields the expectation names; hint/message text is not compared).

The fixtures stay in Zhaoting's folder until the team moves them to shared/fixtures/; set
FIXTURES_DIR to point elsewhere. Pin names are compared case-insensitively: the report uses the 0.2
pin names (d, g, s, b), while bad_pin_misaligned/expected_verify.json was written with "D".
Run:  python -m pytest tests"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from acceptance import verify  # noqa: E402
from acceptance.convert import to_geometry, verify_layout  # noqa: E402
from agents.ir import Layout, Netlist, load_json  # noqa: E402

FIX = Path(os.environ.get("FIXTURES_DIR", ROOT.parent / "members" / "Zhaoting-Zhou" / "fixtures"))
CASES = sorted(p.parent for p in FIX.glob("*/*/expected_verify.json"))
pytestmark = pytest.mark.skipif(not CASES, reason="shared fixtures not present")


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _inputs(case: Path):
    ok = case.parent / "ok"
    geo = case / "geometry.json" if (case / "geometry.json").exists() else ok / "geometry.json"
    svg = case / "expected.svg" if (case / "expected.svg").exists() else ok / "expected.svg"
    return _load(ok / "netlist.json"), _load(geo), svg.read_text(encoding="utf-8")


def _norm(v):
    if isinstance(v, list):
        return [_norm(x) for x in v]
    if isinstance(v, dict):
        return {k: (x.lower() if k == "pin" and isinstance(x, str) else _norm(x)) for k, x in v.items()}
    return v


def _matches(want: dict, got: dict) -> bool:
    if "element_ids_include" in want and not set(want["element_ids_include"]) <= set(got.get("element_ids", [])):
        return False
    return all(_norm(got.get(k)) == _norm(v) for k, v in want.items() if k not in ("layer", "element_ids_include"))


def _check_layer(rep, exp, layer):
    assert rep[f"{layer}_status"] == exp[f"{layer}_status"], rep["summary"]
    want = [d for d in exp["diffs"] if d["layer"] == layer]
    got = [d for d in rep["diffs"] if d["layer"] == layer and d["severity"] == "error"]
    for w in want:
        assert any(_matches(w, g) for g in got), f"missing {w}; got {got}"
    for g in got:
        assert any(_matches(w, g) for w in want), f"unexpected {g['kind']}: {g['message']}"


@pytest.mark.parametrize("case", CASES, ids=[f"{c.parent.name}/{c.name}" for c in CASES])
@pytest.mark.parametrize("layer", ["ir", "svg"])
def test_fixture_expectation(case, layer):
    netlist, geo, svg = _inputs(case)
    _check_layer(verify(netlist, geo, svg=svg), _load(case / "expected_verify.json"), layer)


@pytest.mark.parametrize("circuit", ["five_t_ota", "ok_body"])
def test_layout_converter_and_shared_junctions_rebuild_geometry(circuit):
    """agents/junctions.py + acceptance/convert.py give the fixtures' geometry.json, which was made
    with Yaohui's _junctions: the project's shared rule agrees with his."""
    ok = FIX / circuit / "ok"
    n, lay = load_json(Netlist, ok / "netlist.ir.json"), load_json(Layout, ok / "layout.json")
    assert to_geometry(n, lay) == _load(ok / "geometry.json")
    rep = verify_layout(_load(ok / "netlist.json"), lay, svg=(ok / "expected.svg").read_text(encoding="utf-8"))
    assert (rep["ir_status"], rep["svg_status"]) == ("pass", "pass"), rep["summary"]


# ---------- the SVG layer on small edits of the five_t_ota drawing ----------

def _ota():
    ok = FIX / "five_t_ota" / "ok"
    return _load(ok / "netlist.json"), _load(ok / "geometry.json"), (ok / "expected.svg").read_text(encoding="utf-8")


def _svg_errors(svg):
    netlist, geo, _ = _ota()
    rep = verify(netlist, geo, svg=svg)
    return rep, {d["kind"] for d in rep["diffs"] if d["layer"] == "svg" and d["severity"] == "error"}


def test_svg_ids_must_be_present_and_unique():
    _, _, svg = _ota()
    _, kinds = _svg_errors(svg.replace('id="wire--INN--0"', 'id="wire--INP--0"', 1))
    assert "duplicate_id" in kinds
    _, kinds = _svg_errors(svg.replace(' id="wire--INN--0"', "", 1))
    assert "missing_id" in kinds


def test_svg_off_grid_and_redundant_dot():
    _, _, svg = _ota()
    _, kinds = _svg_errors(svg.replace('x2="40" y2="100"', 'x2="40.5" y2="100"', 1))     # INP wire end
    assert "off_grid" in kinds
    dot = '<g id="junction--3--10" data-kind="junction"><circle cx="30" cy="100" r="1.5" fill="black"/></g>\n</svg>'
    rep, kinds = _svg_errors(svg.replace("</svg>", dot))                                   # dot on a plain wire
    assert kinds == {"extra_junction"} and rep["ir_status"] == "pass"


def test_svg_layer_is_independent_and_unreadable_svg_is_unverifiable():
    netlist, geo, svg = _ota()
    rep = verify(netlist, geo, svg="<svg><g/></svg>")
    assert rep["ir_status"] == "pass" and rep["svg_status"] == "unverifiable" and rep["svg_reason"] == "svg_unreadable"
    rep = verify(netlist, geo, svg=svg)
    assert rep["metrics"]["svg"]["nets_matched"] == rep["metrics"]["svg"]["nets_total"] == len(netlist["nets"]) == 8
