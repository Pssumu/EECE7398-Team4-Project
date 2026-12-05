"""Tests for stage 4's evaluation stand-in (agents/loop/evaluate.py) and the SVG output.
They never call Claude.  Run:  python -m pytest tests   (or)   python tests/test_evaluate.py"""
import copy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.ir import Wire  # noqa: E402
from agents.loop.evaluate import CELL, CONGESTED, congestion, detours, evaluate, heuristics  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.loop.recommend import recommend  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def _routed(cid):
    n = read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))
    s = analyze(n)
    return n, s, ENV.route(n, place(n, s))


def test_metrics_and_recommendations_extend_level_1():
    n, s, lay = _routed("ag-142")
    e = evaluate(n, lay, s, ENV)
    base = ENV.metrics(n, lay)
    assert all(e.metrics[k] == v for k, v in base.items())          # Level 1 metrics unchanged
    for k in ("congestion_max", "congested_tiles", "hpwl", "detour_ratio", "symmetry_score", "axis_offsets",
              "grouping_score", "stage_overlaps"):
        assert k in e.metrics
    assert e.metrics["detour_ratio"] >= 1.0                            # wire length never beats the bound
    assert [c.rule for c in e.recommendations[:len(recommend(n, lay, s))]] == [c.rule for c in recommend(n, lay, s)]


def test_congestion_detour_symmetry_and_grouping_findings():
    n, s, lay = _routed("ag-142")
    # congestion: CONGESTED nets packed through one tile
    busy = copy.deepcopy(lay)
    x = 1000 * CELL + 1
    for k in range(CONGESTED):
        busy.wires.append(Wire(f"Z{k}", [(x, 4000 + k), (x + 2, 4000 + k)]))
    m, hot = congestion(n, busy)
    assert m["congested_tiles"] >= 1 and len(hot[0][1]) >= CONGESTED
    # a detour: a two-point wire three times as long as its ends are apart, with extra bends
    sig = next(w.net for w in lay.wires if w.net not in n.supply_nets + n.ground_nets)
    long = copy.deepcopy(lay)
    long.wires.append(Wire(sig, [(0, 0), (0, 10), (6, 10), (6, 0)]))
    _, slow = detours(n, long)
    assert sig in [net for net, *_ in slow]
    # symmetry: one half of a matched pair pushed off the axis
    grp = next(g for g in s.symmetry if len(g.pairs) >= 2)
    a, b = grp.pairs[1]
    off = copy.deepcopy(lay)
    for p in off.placements:
        if p.device in (a, b):
            p.x += 6
    _, recs = heuristics(n, ENV.route(n, off), s)
    assert any(c.rule == "L1.symmetry" and a in c.targets for c in recs)


def test_the_code_only_agent_answers_every_hint_kind():
    from agents.l1.loop import L1View
    from agents.l1.rule_agent import RuleL1Agent
    from agents.loop.interfaces import Critique
    n, s, lay = _routed("ag-142")
    grp = next(g for g in s.symmetry if len(g.pairs) >= 2)
    a, b = grp.pairs[1]
    sig = next(w.net for w in lay.wires if w.net not in n.supply_nets + n.ground_nets)
    stage_dev = next(i for st in s.stages for i in st.devices)
    for c in (Critique("L1.congestion", [a, sig], "busy"), Critique("L1.detour", [sig], "long way"),
              Critique("L1.symmetry", [a, b], "off axis"), Critique("L1.grouping", [stage_dev], "inside")):
        agent = RuleL1Agent()
        agent._tried.add("reorder")                     # skip the first pass's REORDER batches
        batches = agent.propose(n, lay, s, L1View({}, [c], [], 1))
        assert batches, c.rule


def test_svg_output():
    n, s, lay = _routed("ag-142")
    with tempfile.TemporaryDirectory() as tmp:
        out = ENV.render(n, lay, str(Path(tmp) / "ag-142.svg"))
        text = Path(out).read_text(encoding="utf-8")
        assert text.lstrip().startswith("<?xml") and "<svg" in text


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
