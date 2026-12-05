"""Tests for the agent loop (agents/loop).  Run:  python -m pytest tests   (or)   python tests/test_loop.py"""
import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.eval.gallery_adapter import load_gallery  # noqa: E402
from agents.eval.perturb import BREAKS  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.ir import Layout, Placement, Wire  # noqa: E402
from agents.loop.gate import gate  # noqa: E402
from agents.loop.interfaces import Critique, VerifyResult  # noqa: E402
from agents.loop.loop import ground, run  # noqa: E402
from agents.loop.mocks import HARD, MockEnv  # noqa: E402
from agents.loop.rule_agents import RuleCritic, RuleRefiner  # noqa: E402
from agents.rubric.structural import ALL_CHECKS as CHECKS  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def test_mock_router_connects_every_gallery_layout():
    # datasets/gallery_known_issues.json: gallery drawings that disagree with their original netlist
    # (2026-12-03, SHARED_WORK item 1 update point 7). Each must fail, and for the reason listed.
    known = json.loads((ROOT / "datasets" / "gallery_known_issues.json").read_text(encoding="utf-8"))["issues"]
    count = failed = 0
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            n, l, _ = load_gallery(ROOT / "datasets" / rec["gallery_entry"])
            v = ENV.verify(n, ENV.route(n, l))
            if rec["id"] in known:
                assert not v.ok and any(known[rec["id"]]["expect"] in d for d in v.differences), (rec["id"], v.differences)
                failed += 1
            else:
                assert v.ok, (rec["id"], v.differences)
            count += 1
    assert failed == len(known)
    print(f"  {count} gallery layouts routed and verified ({failed} known gallery issues)")


def test_verify_and_metrics():
    n, _, l = five_t_ota()
    routed = ENV.route(n, l)
    assert ENV.verify(n, routed).ok
    cut = copy.deepcopy(routed)
    cut.wires = [w for w in cut.wires if w.net != "N1"]
    assert not ENV.verify(n, cut).ok and "net N1" in ENV.verify(n, cut).differences[0]
    n2 = read_spice("R1 a b\nR2 c d", first_line_title=False)
    lay = Layout("m", [Placement("R1", 0, 0), Placement("R2", 0, 1)],
                 wires=[Wire("a", [(-3, 0), (3, 0)]), Wire("c", [(0, -3), (0, 3)]), Wire("b", [(-3, 0), (-1, 0)])])
    m = ENV.metrics(n2, lay)
    assert m["crossings"] == 1                        # a and c cross at (0, 0)
    assert m["net_contacts"] >= 1                     # b lies on a
    assert m["device_overlaps"] == 1                  # R1 and R2 overlap
    assert m["through_symbols"] >= 1


def test_gate_order():
    ok, bad = VerifyResult(True), VerifyResult(False, ["net X: M1.D not connected"])
    base = dict.fromkeys(HARD, 0.0) | {"wire_length": 100.0, "bends": 10.0, "area": 400.0}
    assert gate(bad, base, 0.9, base, 0.5).reason.startswith("connectivity")
    assert gate(ok, base | {"crossings": 1.0}, 0.9, base, 0.5).reason.startswith("Level 1: crossings")
    assert gate(ok, base | {"wire_length": 109.0}, 0.9, base, 0.5).accepted          # within 10 %
    assert gate(ok, base | {"wire_length": 115.0}, 0.9, base, 0.5).reason.startswith("Level 1: wire_length")
    assert gate(ok, base, 0.5, base, 0.5).reason.startswith("Level 2")
    assert gate(ok, base, 0.6, base, 0.5).accepted
    # symmetry and grouping are correctness: no gain elsewhere may pay for breaking them
    f0, f1 = {"SYM": 0, "GRP": 0}, {"SYM": 1, "GRP": 0}
    assert gate(ok, base, 0.9, base, 0.5, faults=f1, cur_faults=f0).reason.startswith("symmetry: SYM faults 0 -> 1")
    assert gate(ok, base, 0.9, base, 0.5, faults={"SYM": 0, "GRP": 2}, cur_faults={"SYM": 1, "GRP": 1}).reason.startswith("grouping")
    # removing a fault is accepted even when the style score drops; Level 1 still binds
    assert gate(ok, base, 0.4, base, 0.5, faults=f0, cur_faults=f1).accepted
    assert gate(ok, base | {"crossings": 1.0}, 0.9, base, 0.5, faults=f0, cur_faults=f1).reason.startswith("Level 1")
    assert gate(bad, base, 0.9, base, 0.5, faults=f0, cur_faults=f1).reason.startswith("connectivity")


def test_grounding_filter():
    n, _, _ = five_t_ota()
    kept, dropped = ground([Critique("R2", ["M1"], "ok"), Critique("R2", ["M9"], "hallucinated device"),
                            Critique("R13", [], "global")], n)
    assert [c.targets for c in kept] == [["M1"], []] and dropped[0].targets == ["M9"]


def test_loop_repairs_broken_copies():
    for cid, rule in (("ag-84", "R2"), ("ag-364", "R4"), ("ag-383", "R11"), ("ag-344", "R14"),
                      ("ag-364", "SYM")):
        n, l, _ = load_gallery(ROOT / f"datasets/gallery-download/entries/{cid}.json")
        s = analyze(n)
        broken = BREAKS[rule](n, l, s)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "run.jsonl"
            r = run(n, broken, s, ENV, RuleCritic(), RuleRefiner(), log_path=log)
            events = [json.loads(x)["event"] for x in log.read_text(encoding="utf-8").splitlines()]
        assert CHECKS[rule](n, r.layout, s).score == 1, (cid, rule)
        assert r.verify.ok and (r.score > r.start_score or sum(r.faults.values()) < sum(r.start_faults.values()))
        assert all(r.metrics[k] <= r.start_metrics[k] for k in HARD)               # Level 1 never worse
        assert all(r.faults[k] <= r.start_faults[k] for k in r.start_faults)       # symmetry/grouping never worse
        assert events[0] == "start" and events[-1] == "stop" and "attempt" in events


def test_loop_on_a_good_layout_and_render():
    n, _, l = five_t_ota()
    r = run(n, l, analyze(n), ENV, RuleCritic(), RuleRefiner())
    assert r.verify.ok and r.score >= r.start_score and r.rounds <= 6
    with tempfile.TemporaryDirectory() as tmp:
        out = ENV.render(n, r.layout, str(Path(tmp) / "ota.png"))
        assert Path(out).stat().st_size > 1000


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
