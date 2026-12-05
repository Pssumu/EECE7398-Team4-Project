"""Tests for the initial-placement stand-in (agents/place), the recommendations stand-in
(agents/loop/recommend.py), the detour router and the L1 stage (agents/l1). They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_l1.py"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import jsonschema  # noqa: E402

from agents.dsl.edits import GEOMETRIC  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.ir import check_layout  # noqa: E402
from agents.l1.loop import L1Config, L1View, problems, run_l1  # noqa: E402
from agents.l1.model_agent import SCHEMA, ModelL1Agent, build_prompt  # noqa: E402
from agents.l1.rule_agent import RuleL1Agent  # noqa: E402
from agents.llm.claude_cli import LLMResult  # noqa: E402
from agents.loop.loop import run  # noqa: E402
from agents.loop.mocks import HARD, MockEnv  # noqa: E402
from agents.loop.recommend import METRIC, issues, recommend  # noqa: E402
from agents.loop.rule_agents import RuleCritic, RuleRefiner  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.checks import CHECKS  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def _netlists():
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            yield rec["id"], read_spice(index.parent / rec["spice"])


def _one(cid):
    return read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))


def test_placement_is_valid_for_every_netlist():
    count = 0
    for cid, n in _netlists():
        s = analyze(n)
        lay = place(n, s)
        assert not check_layout(n, lay, s), (cid, check_layout(n, lay, s))
        routed = ENV.route(n, lay)
        assert ENV.verify(n, routed).ok, cid
        m = ENV.metrics(n, routed)
        assert m["device_overlaps"] == 0, cid                    # one device per column and row
        count += 1
    print(f"  {count} netlists placed, routed and verified, no overlapping parts")


def test_placement_follows_the_conventions_it_claims():
    n, _, _ = five_t_ota()
    s = analyze(n)
    lay = ENV.route(n, place(n, s))
    for rule in ("R1", "R2", "R6", "R14", "R15"):
        assert CHECKS[rule](n, lay, s).score == 1, rule
    pl = {p.device: p for p in lay.placements}
    assert pl["M3"].y == pl["M4"].y < pl["M1"].y == pl["M2"].y < pl["M5"].y      # loads, pair, tail
    assert pl["M1"].x < pl["M5"].x < pl["M2"].x                                   # tail on the axis


def test_recommendations_add_up_to_the_metrics():
    for cid in ("ag-142", "ag-364", "ag-1006"):
        n = _one(cid)
        lay = ENV.route(n, place(n, analyze(n)))
        m = ENV.metrics(n, lay)
        got = Counter(kind for kind, _, _ in issues(n, lay))
        for kind, metric in METRIC.items():
            assert got[kind] == m[metric], (cid, kind, got[kind], m[metric])
        known = {d.id for d in n.devices} | set(n.nets())
        assert all(t in known for c in recommend(n, lay) for t in c.targets)


def test_fixed_text_keeps_the_old_router():
    assert MockEnv(text="fixed").router == "l" and MockEnv().router == "maze"
    try:
        MockEnv(text="fixed", router="detour")
        raise AssertionError("the old pictures need the old router")
    except ValueError:
        pass


def test_detour_router_avoids_running_on_another_net():
    n = _one("ag-1006")
    lay = place(n, analyze(n))
    old, new = MockEnv(router="l"), MockEnv()
    a, b = old.metrics(n, old.route(n, lay)), new.metrics(n, new.route(n, lay))
    assert b["net_contacts"] < a["net_contacts"] and b["through_symbols"] <= a["through_symbols"]
    assert new.verify(n, new.route(n, lay)).ok


def test_l1_loop_improves_and_keeps_correctness():
    n = _one("ag-142")
    s = analyze(n)
    r = run_l1(n, place(n, s), s, ENV, RuleL1Agent())
    assert r.state.verify.ok and problems(r.state.metrics) < problems(r.start.metrics)
    assert all(r.state.faults[k] <= r.start.faults[k] for k in r.start.faults)
    assert r.state.score >= r.start.score - L1Config().l2_tolerance - 1e-9
    assert all(e["op"] in GEOMETRIC for e in r.accepted)
    # L2 after L1: no Level 1 metric worse than the L1 output
    r2 = run(n, r.layout, s, ENV, RuleCritic(), RuleRefiner())
    assert all(r2.metrics[k] <= r.state.metrics[k] for k in HARD)


class _Agent:
    def __init__(self, batches):
        self.batches, self.views = batches, []

    def propose(self, n, layout, s, view):
        self.views.append(view)
        return self.batches


def test_l1_gate_refuses_and_reports_back():
    n = _one("ag-142")
    s = analyze(n)
    lay = place(n, s)
    agent = _Agent([[{"op": "NAME", "net": "net37"}],                        # not an L1 edit
                    [{"op": "MOVE", "items": ["M0"], "dx": 0, "dy": 20}]])   # makes it worse
    r = run_l1(n, lay, s, ENV, agent, L1Config(patience=2))
    assert not r.accepted and r.stop.startswith("no accepted edit")
    refused = agent.views[1].refused                                        # what the agent was told
    assert refused[0]["why"].startswith("not an L1 edit") and len(refused) == 2


class _FakeLLM:
    def __init__(self, output):
        self.output, self.prompts = output, []

    def ask(self, prompt, schema, system="", images=()):
        jsonschema.validate(self.output, schema)
        self.prompts.append(prompt)
        return LLMResult(self.output, False, "k")


def test_model_agent_prompt_and_parsing():
    n = _one("ag-142")
    s = analyze(n)
    lay = ENV.route(n, place(n, s))
    view = L1View(ENV.metrics(n, lay), recommend(n, lay), [{"edits": [{"op": "MOVE"}], "why": "Level 1: no gain"}], 2)
    p = build_prompt(n, lay, s, view)
    assert "picture1.png" in p and view.recommendations[0].message in p and "Level 1: no gain" in p
    assert "NAME(" not in p and "MOVE(" in p                              # only geometric operators
    ops = {v["properties"]["op"]["enum"][0] for v in SCHEMA["properties"]["candidates"]["items"]["properties"]["edits"]["items"]["anyOf"]}
    assert ops == set(GEOMETRIC)
    out = {"candidates": [{"why": "x", "edits": [{"op": "MOVE", "items": ["M0"], "dx": 1, "dy": 0}]},
                          {"why": "bad", "edits": [{"op": "MOVE", "items": ["M0"], "dx": 99, "dy": 0}]}]}
    agent = ModelL1Agent(render=lambda n_, l_: str(ROOT / "tests" / "fixtures" / "five_t_ota" / "layout.json"), llm=_FakeLLM(out))
    got = agent.propose(n, lay, s, view)
    assert got == [[{"op": "MOVE", "items": ["M0"], "dx": 1, "dy": 0}]] and len(agent.invalid) == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
