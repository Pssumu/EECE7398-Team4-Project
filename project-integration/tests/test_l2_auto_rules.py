"""Learned L2 rules (docs/L2_AUTO_RULES.md): loading beside the base rules, validation, the check
primitives, the refiner's dispatch, the gate's soft reference and the learning loop's rule edits."""
import importlib.util
import sys
from pathlib import Path

import pytest

from agents.ir import (Device, DeviceType, Layout, Netlist, NetRole, Placement, PortPlacement, PortStyle, Side,
                       Structure)
from agents.loop.gate import gate
from agents.loop.interfaces import Critique, VerifyResult
from agents.rubric import l2_auto_rules as ar
from agents.rubric.l2_rules import l2_checks, load_l2_rules

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("learn_rules", ROOT / "scripts" / "l2_auto" / "learn_rules.py")
learn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(learn)

RULES = """- id: A1
  name: Inputs left
  definition: Signal inputs enter from the left edge.
  check: port_side
  role: input
  side: left
  weight: 1.5
- id: A2
  name: Textbook look
  definition: Draw like a textbook.
"""


@pytest.fixture
def rules_file(tmp_path, monkeypatch):
    p = tmp_path / "auto.yaml"
    p.write_text(RULES, encoding="utf-8")
    monkeypatch.setenv(ar.ENV, str(p))
    return p


def amp():
    """M1 (input NMOS) under M2 (PMOS load); input port VIN, output VOUT."""
    n = Netlist("t", [Device("M1", DeviceType.NMOS, {"D": "VOUT", "G": "VIN", "S": "VSS"}),
                      Device("M2", DeviceType.PMOS, {"D": "VOUT", "G": "VB", "S": "VDD"})],
                ports=["VIN", "VOUT", "VB", "VDD", "VSS"], supply_nets=["VDD"], ground_nets=["VSS"])
    s = Structure("t", net_roles={"VIN": NetRole.INPUT, "VOUT": NetRole.OUTPUT, "VB": NetRole.BIAS})
    return n, s


def layout(vin_x):
    return Layout("t", [Placement("M1", 0, 10), Placement("M2", 0, 0)],
                  ports=[PortPlacement("VIN", vin_x, 10, Side.LEFT, PortStyle.OPEN),
                         PortPlacement("VOUT", 6, 5, Side.RIGHT, PortStyle.OPEN)])


def test_learned_rules_are_peers_of_the_base_rules(rules_file, monkeypatch):
    ids = [r["id"] for r in load_l2_rules()]
    assert ids[-2:] == ["A1", "A2"] and "R14" in ids
    assert "A1" in l2_checks() and "A2" not in l2_checks()       # text-only: prompts, not the score
    monkeypatch.setenv(ar.ENV, "off")
    assert not any(i.startswith("A") for i in (r["id"] for r in load_l2_rules()))


def test_validation_refuses_bad_rules(tmp_path, monkeypatch):
    assert ar.validate({"id": "R3", "name": "x", "definition": "y"})            # base ids are not learned ids
    assert ar.validate({"id": "A1", "name": "x", "definition": "y", "check": "port_side", "role": "input"})
    assert ar.validate({"id": "A1", "name": "x", "definition": "y", "check": "pair_gap",
                        "min_gap": 9.0, "max_gap": 4.0})
    assert not ar.validate({"id": "A1", "name": "x", "definition": "y", "check": "port_side",
                            "role": "input", "side": "left", "weight": 1.0})
    bad = tmp_path / "bad.yaml"
    bad.write_text("- id: A1\n  name: x\n  definition: y\n  check: nothing\n", encoding="utf-8")
    monkeypatch.setenv(ar.ENV, str(bad))
    with pytest.raises(ValueError):
        load_l2_rules()


def test_port_side_check_and_fix():
    n, s = amp()
    p = {"role": "input", "side": "left"}
    assert ar.port_side_check("A1", p, n, layout(-6), s).score == 1.0
    bad = ar.port_side_check("A1", p, n, layout(8), s)
    assert bad.score == 0.0 and bad.violations[0][0] == ["VIN"]
    batches = ar.port_side_propose(p, Critique("A1", ["VIN"], "", 1.0), n, layout(8), s)
    assert batches[0] == [{"op": "MOVE", "items": ["port:VIN"], "dx": -13, "dy": 0}]   # parts from x=-2: edge - 3


def test_port_style_and_lead_primitives():
    n, s = amp()
    lay = layout(-6)
    assert ar.port_style_check("A", {"role": "output", "style": "filled"}, n, lay, s).score == 0.0
    assert ar.port_lead_check("A", {"role": "input", "max_length": 3.0}, n, lay, s).score == 0.0   # G at x=-2: 4
    assert ar.port_lead_check("A", {"role": "input", "max_length": 4.0}, n, lay, s).score == 1.0
    assert ar.port_level_check("A", {"role": "input"}, n, lay, s).score == 1.0


def test_column_swap_exchanges_matching_columns():
    n = Netlist("t", [Device("M1", DeviceType.NMOS, {"D": "A", "G": "IN", "S": "T"}),
                      Device("M2", DeviceType.NMOS, {"D": "B", "G": "B", "S": "T"}),
                      Device("M3", DeviceType.PMOS, {"D": "A", "G": "A", "S": "VDD"}),
                      Device("M4", DeviceType.PMOS, {"D": "B", "G": "A", "S": "VDD"})], ports=["IN"])
    lay = Layout("t", [Placement("M1", 0, 10), Placement("M3", 0, 0), Placement("M2", 8, 10), Placement("M4", 8, 0)])
    g = ar._Geo(n, lay)
    assert ar.column_swap(n, g, "M1", "M2") == [{"op": "SWAP", "a": "M3", "b": "M4"},
                                                {"op": "SWAP", "a": "M1", "b": "M2"}]


def test_refiner_dispatches_learned_rules(rules_file):
    from agents.loop.rule_agents import RuleRefiner
    n, s = amp()
    out = RuleRefiner().propose(Critique("A1", ["VIN"], "", 1.0), n, layout(8), s)
    assert out and out[0][0]["items"] == ["port:VIN"]
    assert RuleRefiner().propose(Critique("A2", [], "", 1.0), n, layout(8), s) == []


def test_gate_soft_reference():
    ok = VerifyResult(True)
    cur = {"wire_length": 100}
    assert not gate(ok, {"wire_length": 120}, 0.9, cur, 0.8).accepted
    assert gate(ok, {"wire_length": 120}, 0.9, cur, 0.8, soft_ref={"wire_length": 115}).accepted


def test_dump_and_reload_round_trip(tmp_path):
    rules = [{"id": "A1", "name": "Inputs left", "definition": "Inputs # enter: left.", "check": "port_side",
              "role": "input", "side": "left", "weight": 1.5, "support": 2, "learned_from": "ag-1"}]
    p = ar.dump_auto_rules(rules, tmp_path / "r.yaml", note="test")
    back = ar.load_auto_rules(p)
    assert back[0]["side"] == "left" and back[0]["weight"] == 1.5 and back[0]["support"] == 2.0
    assert "#" not in back[0]["definition"]


def test_learning_edits():
    base = [{"id": "A1", "name": "Inputs left", "definition": "d", "check": "port_side", "role": "input",
             "side": "left", "weight": 1.0, "support": 3}]
    add = {"action": "add", "id": "", "name": "Outputs right", "definition": "Outputs leave at the right.",
           "check": "port_side(role=output, side=right)", "params": {}, "weight": 1.0, "reason": ""}
    dup = {**add, "check": "port_side", "params": {"role": "input", "side": "left"}}
    seen = set()
    rules, applied, refused = learn.apply_edits(base, [add, dup], "ag-1", seen)
    assert applied == ["add A2", "confirm A1 (duplicate add)"] and rules[1]["side"] == "right"
    assert rules[0]["support"] == 4
    confirm = {**add, "action": "confirm", "id": "A1"}
    _, applied, refused = learn.apply_edits(rules, [confirm], "ag-1", seen)
    assert not applied and "already supported" in refused[0]                # one circuit, one vote
    remove = {**add, "action": "remove", "id": "A1"}
    rules2, applied, _ = learn.apply_edits(rules, [remove], "ag-2", set())
    assert applied == ["weaken A1"] and rules2[0]["weight"] == 0.75
    rules3, applied, _ = learn.apply_edits(rules, [{**remove, "id": "A2"}], "ag-2", set())
    assert applied == ["remove A2"] and [r["id"] for r in rules3] == ["A1"]
    _, _, refused = learn.apply_edits(rules, [{**add, "check": "port_side", "params": {"role": "x"}}], "ag-3", set())
    assert refused


def test_grid_targets_and_ranges():
    # Codex review 2026-12-08, finding 10: fractional bounds round to a grid value inside the range
    assert ar.int_target(8, 8.2, 9.1) == 9 and ar.int_target(8, 8.2, 8.9) is None
    assert ar.int_target(40, 2, 40, (2, 30)) == 30
    assert ar.validate({"id": "A1", "name": "x", "definition": "y", "check": "pair_gap",
                        "min_gap": 8.2, "max_gap": 8.9})
    n = Netlist("t", [Device("M1", DeviceType.NMOS, {"D": "A", "G": "P", "S": "T"}),
                      Device("M2", DeviceType.NMOS, {"D": "B", "G": "Q", "S": "T"})])
    s = Structure("t", symmetry=[__import__("agents.ir", fromlist=["SymmetryGroup"]).SymmetryGroup("AX1", [("M1", "M2")])])
    lay = Layout("t", [Placement("M1", 0, 0), Placement("M2", 8, 0)])
    out = ar.pair_gap_propose({"min_gap": 8.2, "max_gap": 9.1}, Critique("A1", ["M1", "M2"], "", 1), n, lay, s)
    assert out[0] == [{"op": "MOVE", "items": ["M2"], "dx": 1, "dy": 0}]   # no zero MOVE in the batch


def test_gate_toward_port_skips_turned_devices_and_keeps_the_channel():
    # finding 11
    n, s = amp()
    lay = layout(8)
    lay.placements[0] = Placement("M1", 0, 10, rotation=90)
    assert ar.gate_toward_port_check("A", {"role": "input"}, n, lay, s).items == 0
    lay = layout(8)
    out = ar.gate_toward_port_propose({"role": "input"}, Critique("A", ["M1"], "", 1), n, lay, s)
    assert out[0] == [{"op": "FLIP", "device": "M1", "direction": "horizontal"},
                      {"op": "MOVE", "items": ["M1"], "dx": 2, "dy": 0}]


def test_one_circuit_one_vote_against():
    # finding 9: two removes from one circuit do not delete a rule supported by three
    base = [{"id": "A1", "name": "n", "definition": "d", "check": "port_side", "role": "input",
             "side": "left", "weight": 1.0, "support": 3}]
    rm = {"action": "remove", "id": "A1", "name": "", "definition": "", "check": "", "params": {},
          "weight": 1.0, "reason": ""}
    rules, applied, refused = learn.apply_edits(base, [rm, rm], "ag-1", set(), set())
    assert applied == ["weaken A1"] and len(refused) == 1 and rules[0]["id"] == "A1"


def test_relaxed_gate_only_for_active_learned_rules(monkeypatch):
    # finding 8: with the learned rules off, an "A1" critique gets the ordinary gate
    monkeypatch.setenv(ar.ENV, "off")
    assert ar.active_auto_ids() == set()


def test_missing_learned_rule_file_is_an_error(tmp_path, monkeypatch):
    # finding 4: a named file that does not exist must not fall back to the base rules silently
    monkeypatch.setenv(ar.ENV, str(tmp_path / "missing.yaml"))
    with pytest.raises(FileNotFoundError):
        load_l2_rules()


def test_l2_weight_adjustments(tmp_path, monkeypatch):
    # Zhaoting 2026-12-08: small L2 scoring changes allowed (base-rule weights in L2 only, never Level 1)
    p = tmp_path / "w.yaml"
    p.write_text(RULES + "- id: WR13\n  weight: 0.75\n", encoding="utf-8")
    monkeypatch.setenv(ar.ENV, str(p))
    rules = {r["id"]: r for r in load_l2_rules()}
    assert rules["R13"]["weight"] == 0.75 and "WR13" not in rules
    assert ar.active_auto_ids() == {"A1", "A2"}
    from agents.l1.loop import _default_score                 # Level 1 scores with rubric.yaml alone
    import inspect
    assert "l2" not in inspect.getsource(_default_score)
    assert ar.validate({"id": "WR8", "weight": 1.0})          # R8 has no check: its weight scores nothing
    assert ar.validate({"id": "WR13", "weight": 2.0})         # outside the range
    seen, against = set(), set()
    e = {"action": "reweight", "id": "R13", "name": "", "definition": "", "check": "", "params": {},
         "weight": 0.2, "reason": ""}
    out, applied, refused = learn.apply_edits([], [e, e], "ag-1", seen, against)
    assert applied == ["reweight R13 1->0.75"] and out[0]["id"] == "WR13" and refused   # one step, one vote
    many = [{"id": f"WR{i}", "weight": 0.75} for i in (1, 2, 3, 4, 5)]
    _, applied, refused = learn.apply_edits(many, [{**e, "id": "R6"}], "ag-2", set(), set())
    assert not applied and "already 5" in refused[0]


def test_structural_faults_come_before_heavy_learned_rules(monkeypatch, rules_file):
    """A learned rule of weight 3 must not outrank a symmetry fault (ag-1010, batch-2 test).
    Experiment on (rules_file); in the baseline the ordering is main's."""
    from types import SimpleNamespace

    from agents.loop import rule_agents
    critic = rule_agents.RuleCritic.__new__(rule_agents.RuleCritic)
    critic.rules, critic.weights = [], {"A9": 3.0}
    monkeypatch.setattr(rule_agents, "structural_checks",
                        lambda n, l, s: {"SYM": SimpleNamespace(score=0.9, violations=[(("M1", "M2"), "mirror")])})
    monkeypatch.setattr(rule_agents, "l2_score_all",
                        lambda n, l, s, r: ({"A9": SimpleNamespace(score=0.0, violations=[(("M3",), "far")])}, None))
    out = critic.critique(None, None, None)
    assert [c.rule for c in out] == ["SYM", "A9"] and out[1].severity > out[0].severity


# ----------------------------------------------------------------------------- two separate experiments

def test_baseline_is_the_default(monkeypatch):
    # unset: the L2 baseline, exactly as main (no learned rule, no weight change, no extra check)
    monkeypatch.delenv(ar.ENV, raising=False)
    assert not ar.auto_rules_enabled() and ar.load_auto_rules() == []
    ids = [r["id"] for r in load_l2_rules()]
    assert not any(ar.is_auto_id(i) for i in ids)
    from agents.rubric.checks import CHECKS
    from agents.rubric.l2_rules import L2_CHECK_OVERRIDES
    assert set(l2_checks()) == set(CHECKS) | set(L2_CHECK_OVERRIDES)
    from agents.loop.gate import GateConfig
    assert ar.soft_budget(GateConfig(), {"wire_length": 10}) is None


def test_on_uses_the_repository_rule_file(monkeypatch):
    monkeypatch.setenv(ar.ENV, "on")
    assert ar.auto_rules_path() == ar.AUTO_RULES_FILE


def test_critic_order_unchanged_in_baseline(monkeypatch):
    # SYM/GRP-first ordering belongs to the experiment; base weights (<= 1.5) never outrank them anyway
    monkeypatch.delenv(ar.ENV, raising=False)
    import inspect
    from agents.loop import rule_agents
    src = inspect.getsource(rule_agents.RuleCritic.critique)
    assert "auto_rules_enabled()" in src


def test_freeze_records_are_separate(tmp_path, monkeypatch, rules_file):
    import json
    from agents.llm import split_guard
    base = tmp_path / "final_eval_freeze.json"
    auto = tmp_path / "l2_auto_freeze.json"
    base.write_text(json.dumps({"b1": {"files": split_guard.file_hashes(), "log": str(tmp_path / "b.jsonl")}}))
    monkeypatch.setattr(split_guard, "FREEZE_FILE", base)
    monkeypatch.setattr(ar, "AUTO_FREEZE_FILE", auto)
    ar.freeze_auto("x1", "abc")                                   # experiment on (rules_file)
    assert "x1" in json.loads(auto.read_text()) and "x1" not in json.loads(base.read_text())
    monkeypatch.setenv("TEAM4_FINAL_EVAL", "x1")
    assert split_guard.final_eval()["name"] == "x1"
    monkeypatch.setenv("TEAM4_FINAL_EVAL", "b1")                  # a baseline record needs the experiment off
    with pytest.raises(split_guard.TestSetLeak):
        split_guard.final_eval()
    monkeypatch.setenv(ar.ENV, "off")
    assert split_guard.final_eval()["name"] == "b1"
    monkeypatch.setenv("TEAM4_FINAL_EVAL", "x1")                  # an experiment record needs it on
    with pytest.raises(split_guard.TestSetLeak):
        split_guard.final_eval()
    rules_file.write_text(RULES.replace("1.5", "1.25"), encoding="utf-8")
    monkeypatch.setenv(ar.ENV, str(rules_file))                   # a changed learned file is refused
    with pytest.raises(split_guard.TestSetLeak):
        split_guard.final_eval()
