"""The L2 rule file (agents/rubric/l2_rules.yaml, docs/L2_RULES_DISCUSSION_CN.md): it reaches every
L2 consumer (score, rule critic, critic/refiner/judge prompts) and never Level 1. Never calls Claude.
Run:  python -m pytest tests/test_l2_rules.py"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.critic import vision_critic  # noqa: E402
from agents.ir import Device, DeviceType, Layout, Netlist, Placement  # noqa: E402
from agents.judge import pairwise  # noqa: E402
from agents.l1.loop import _default_score as l1_score  # noqa: E402
from agents.loop.interfaces import Critique  # noqa: E402
from agents.loop.loop import LoopConfig, run  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.loop.rule_agents import RuleCritic, RuleRefiner  # noqa: E402
from agents.place import place  # noqa: E402
from agents.refiner import llm_refiner  # noqa: E402
from agents.rubric.checks import load_rubric, score_all  # noqa: E402
from agents.rubric.l2_rules import ENV, L2_RULES_FILE, l2_score_all, load_l2_rules  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from netlist_ir import parse_file  # noqa: E402
from netlist_ir.adapter import to_netlist  # noqa: E402

PILOT_TEXT = "PILOT R6 TEXT: stack each branch in one column, shortest wires first."
PILOT = f"""# a test L2 rule file
- id: R6
  definition: {PILOT_TEXT}
  weight: 3.0

- id: R16
  name: Text-only test rule
  definition: A rule with no code check.
"""


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    path = tmp_path / "l2_rules.yaml"
    path.write_text(PILOT, encoding="utf-8")
    monkeypatch.setenv(ENV, str(path))
    return path


def reference_case():
    """l2_reference_style.sp as placed: R6 0.67 (a branch off its column), so its weight matters."""
    n = to_netlist(parse_file(ROOT / "tests/data/netlist_ir/l2_reference_style.sp"))
    s = analyze(n)
    return n, s, MockEnv().route(n, place(n, s))


def test_merge_by_id_keeps_rubric_order_and_fields(pilot):
    base = {r["id"]: r for r in load_rubric()}
    rules = load_l2_rules()
    ids = [r["id"] for r in rules]
    assert ids == [r["id"] for r in load_rubric()] + ["R16"]       # new ids last
    r6 = rules[ids.index("R6")]
    assert r6["definition"] == PILOT_TEXT and r6["weight"] == 3.0
    assert r6["name"] == base["R6"]["name"] and r6["scope"] == base["R6"]["scope"]   # kept
    assert rules[ids.index("R1")] == base["R1"]                    # untouched entries unchanged
    assert load_rubric()[ids.index("R6")]["weight"] == 1.0         # rubric.yaml itself unchanged


def test_bad_weight_is_refused(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("- id: R6\n  weight: heavy\n", encoding="utf-8")
    with pytest.raises(ValueError, match="weight"):
        load_l2_rules(bad)


def test_default_file_holds_the_pilot_wording_and_changes_no_score(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    rules = {r["id"]: r for r in load_l2_rules()}
    old = {r["id"]: r for r in load_rubric()}
    assert "keeps connected branches close and wires short" in rules["R6"]["definition"]
    assert "clear spacing for device and net names" in rules["R13"]["definition"]
    assert "keeps connected branches close" not in old["R6"]["definition"]   # moved out of rubric.yaml
    assert all(r.get("weight", 1.0) == 1.0 for r in rules.values())
    n, s, layout = reference_case()
    assert l2_score_all(n, layout, s)[1] == score_all(n, layout, s)[1]
    assert L2_RULES_FILE.exists()


def test_l2_weight_reaches_the_l2_score_and_the_rule_critic(pilot):
    n, s, layout = reference_case()
    results, l1_total = score_all(n, layout, s)
    assert results["R6"].score < 1
    l2_results, l2_total = l2_score_all(n, layout, s)
    assert l2_total < l1_total                 # R6 counts three times in L2
    applied = [(3.0 if k == "R6" else 1.0, r.score) for k, r in l2_results.items() if r.score is not None]
    assert l2_total == pytest.approx(sum(w * v for w, v in applied) / sum(w for w, _ in applied))
    critic = RuleCritic()
    assert critic.weights["R6"] == 3.0 and critic.weights["R16"] == 1.0
    r6 = [c for c in critic.critique(n, layout, s) if c.rule == "R6"]
    assert r6 and r6[0].severity == pytest.approx(3.0 * (1 - results["R6"].score))


def test_l2_loop_scores_with_l2_rules_and_l1_does_not(pilot):
    n, s, layout = reference_case()
    env = MockEnv()
    result = run(n, layout, s, env, RuleCritic(), RuleRefiner(), LoopConfig(max_rounds=1))
    cur = env.route(n, layout)
    assert result.start_score == pytest.approx(l2_score_all(n, cur, s)[1])
    assert result.start_score != pytest.approx(score_all(n, cur, s)[1])
    assert l1_score(n, cur, s)[0] == score_all(n, cur, s)[1]       # the L1 guard keeps rubric.yaml


def test_l2_wording_reaches_critic_refiner_and_judge_prompts(pilot):
    n, s, layout = reference_case()
    critic = vision_critic.build_prompt(n, s, [])
    refiner = llm_refiner.build_prompt(Critique("R6", ["M3"], "series branch"), n, layout, s)
    judge = pairwise.build_prompt(n, s)
    for prompt in (critic, refiner, judge):
        assert f"R6: {PILOT_TEXT}" in prompt and "R16: A rule with no code check." in prompt


def test_rule_ids_cover_every_l2_rule():
    assert vision_critic.RULE_IDS[:2] == ["SYM", "GRP"]
    assert vision_critic.RULE_IDS[2:] == [r["id"] for r in load_l2_rules()]
    assert vision_critic.RULE_IDS[2:17] == [f"R{i}" for i in range(1, 16)]


def test_r15_refiner_follows_rule_b_m1():
    """Board 1 #1: with two ground nets every NMOS body is drawn (the R15 check and acceptance);
    with one ground net a body on it stays hidden."""
    two = Netlist("m1", [Device("M1", DeviceType.NMOS, {"D": "a", "G": "b", "S": "g1", "B": "g1"}),
                         Device("M2", DeviceType.NMOS, {"D": "c", "G": "b", "S": "g2", "B": "g2"})],
                  [], [], ["g1", "g2"])
    lay = Layout("m1", [Placement("M1", 0, 0, show_body=False), Placement("M2", 4, 0, show_body=False)])
    edits = RuleRefiner().propose(Critique("R15", ["M1"], "body"), two, lay, None)
    assert edits == [[{"op": "SHOW_BODY", "device": "M1", "show": True}]]
    one = Netlist("one", [Device("M1", DeviceType.NMOS, {"D": "a", "G": "b", "S": "gnd", "B": "gnd"})],
                  [], [], ["gnd"])
    edits = RuleRefiner().propose(Critique("R15", ["M1"], "body"), one,
                                  Layout("one", [Placement("M1", 0, 0, show_body=True)]), None)
    assert edits == [[{"op": "SHOW_BODY", "device": "M1", "show": False}]]


# ---------------------------------------------------------------- L2-only check registry (step 6.2)

CLOCKED = "M1 out clk vin vss nmos\nM2 out vb vdd vdd pmos"


def clocked_case():
    """A clocked switch with a PMOS load: ports vin, out (signal), vb (bias), clk (clock)."""
    from agents.spice import read_spice
    n = read_spice(CLOCKED, first_line_title=False)
    n.ports = ["vin", "out", "vb", "clk"]
    s = analyze(n)
    return n, s, MockEnv().route(n, place(n, s))


def test_l2_r14_wants_clocks_filled_and_the_shared_check_does_not(monkeypatch):
    from agents.ir import PortStyle
    from agents.rubric.checks import CHECKS
    monkeypatch.delenv(ENV, raising=False)
    n, s, layout = clocked_case()
    clk = next(p for p in layout.ports if p.net == "clk")
    assert clk.style is PortStyle.OPEN                          # initial placement (shared with L1) unchanged
    assert CHECKS["R14"](n, layout, s).score == 1               # rubric / L1: clocks open
    results, _ = l2_score_all(n, layout, s)
    assert results["R14"].score < 1 and "clk" in results["R14"].violations[0][0]
    clk.style = PortStyle.FILLED
    assert l2_score_all(n, layout, s)[0]["R14"].score == 1
    assert CHECKS["R14"](n, layout, s).score < 1


def test_l2_registry_leaves_checks_alone_and_counts_additions_only_when_listed(monkeypatch):
    from agents.rubric import l2_rules
    from agents.rubric.checks import CHECKS, _result
    monkeypatch.delenv(ENV, raising=False)
    before = dict(CHECKS)
    assert l2_rules.l2_checks()["R14"] is l2_rules.l2_r14_port_styles
    assert CHECKS == before and CHECKS["R14"] is not l2_rules.l2_r14_port_styles
    monkeypatch.setitem(l2_rules.L2_CHECK_ADDITIONS, "N9", lambda n, l, s=None: _result("N9", 0, 1, []))
    n, s, layout = reference_case()
    rules = load_l2_rules()
    plain = l2_score_all(n, layout, s, rules)
    assert "N9" not in plain[0]                                # not in the rule file: not scored
    with_n9 = l2_score_all(n, layout, s, rules + [{"id": "N9", "weight": 1.0}])
    assert with_n9[0]["N9"].score == 0 and with_n9[1] < plain[1]
    assert "N9" not in CHECKS


def test_r14_refiner_and_rule_loop_fill_the_clock_port(monkeypatch):
    from agents.ir import PortStyle
    from agents.rubric.checks import CHECKS
    monkeypatch.delenv(ENV, raising=False)
    n, s, layout = clocked_case()
    assert RuleRefiner().propose(Critique("R14", ["clk"], ""), n, layout, s) == \
        [[{"op": "SET_PORT_STYLE", "net": "clk", "style": "filled"}]]
    assert RuleRefiner().propose(Critique("R14", ["vb"], ""), n, layout, s)[0][0]["style"] == "filled"
    assert RuleRefiner().propose(Critique("R14", ["vin"], ""), n, layout, s)[0][0]["style"] == "open"
    r = run(n, layout, s, MockEnv(), RuleCritic(), RuleRefiner())
    assert next(p for p in r.layout.ports if p.net == "clk").style is PortStyle.FILLED
    assert r.verify.ok and l2_score_all(n, r.layout, s)[0]["R14"].score == 1
    assert l1_score(n, layout, s)[0] == score_all(n, layout, s)[1]   # L1 still scores with the shared rubric
