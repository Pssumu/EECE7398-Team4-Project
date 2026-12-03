"""Shared fixtures (notes/SHARED_WORK_CN.md item 3): every case gives the expected result.

Comparison rule (item 3 decision 5): statuses exactly; error diffs as an unordered set of
kind + the location fields the expectation names; hint/message text is not compared.
The SVG layer does not exist yet: its expectations are skipped until it reports.
"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from verify import verify

FIX = Path(__file__).resolve().parents[2] / "fixtures"
CASES = sorted(p.parent for p in FIX.glob("*/*/expected_verify.json"))


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _inputs(case: Path):
    ok = case.parent / "ok"
    geo = case / "geometry.json" if (case / "geometry.json").exists() else ok / "geometry.json"
    svg = case / "expected.svg" if (case / "expected.svg").exists() else ok / "expected.svg"
    return _load(ok / "netlist.json"), _load(geo), svg.read_text(encoding="utf-8")


def _matches(want: dict, got: dict) -> bool:
    return all(got.get(k) == v for k, v in want.items() if k not in ("layer", "element_ids_include"))


def _check_layer(rep, exp, layer):
    assert rep[f"{layer}_status"] == exp[f"{layer}_status"], rep["summary"]
    want = [d for d in exp["diffs"] if d["layer"] == layer]
    got = [d for d in rep["diffs"] if d["layer"] == layer and d["severity"] == "error"]
    for w in want:
        assert any(_matches(w, g) for g in got), f"missing {w}; got {got}"
    for g in got:
        assert any(_matches(w, g) for w in want), f"unexpected {g['kind']}: {g['message']}"


@pytest.mark.parametrize("case", CASES, ids=[f"{c.parent.name}/{c.name}" for c in CASES])
def test_ir_layer(case):
    netlist, geo, svg = _inputs(case)
    _check_layer(verify(netlist, geo, svg=svg), _load(case / "expected_verify.json"), "ir")


@pytest.mark.parametrize("case", CASES, ids=[f"{c.parent.name}/{c.name}" for c in CASES])
def test_svg_layer(case):
    netlist, geo, svg = _inputs(case)
    rep = verify(netlist, geo, svg=svg)
    if rep["svg_reason"] == "not_implemented":
        pytest.skip("SVG layer not implemented yet")
    _check_layer(rep, _load(case / "expected_verify.json"), "svg")


# ---------- the fixture files themselves follow the convention (item 2) ----------

SVG_NS = "{http://www.w3.org/2000/svg}"


@pytest.mark.parametrize("circuit", ["five_t_ota", "ok_body"])
def test_expected_svg_ids_and_scale(circuit):
    ok = FIX / circuit / "ok"
    root = ET.parse(ok / "expected.svg").getroot()
    groups = [g for g in root.iter(f"{SVG_NS}g")]
    ids = [g.get("id") for g in groups]
    assert len(ids) == len(set(ids)) and all(ids), "ids must be unique and present"
    assert {g.get("data-kind") for g in groups} <= {"device", "pin", "wire", "junction", "label", "port", "rail"}
    geo = _load(ok / "geometry.json")
    # every visible pin lead ends on pin_position x 10 (the verifier's anchors)
    for d in geo["devices"]:
        for pin, (x, y) in d["pins"].items():
            g = next(g for g in groups if g.get("id") == f"pin--{d['id']}--{pin.upper()}")
            line = g.find(f"{SVG_NS}line")
            assert (float(line.get("x2")), float(line.get("y2"))) == (x * 10, y * 10)
    # one drawn dot per junction of the shared rule, nothing else
    dots = {g.get("id") for g in groups if g.get("data-kind") == "junction"}
    assert dots == {f"junction--{x}--{y}" for x, y in geo["junctions"]}


def test_bad_cases_change_one_input():
    for case in CASES:
        if case.name == "ok":
            continue
        inputs = {p.name for p in case.iterdir()} - {"expected_verify.json"}
        assert inputs in ({"expected.svg"}, {"layout.json", "geometry.json"}), f"{case}: {inputs}"
