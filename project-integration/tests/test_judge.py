"""Tests for the pairwise judge (agents/judge) and its gate option. They never call Claude.
Run:  python tests/test_judge.py"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import jsonschema  # noqa: E402

from agents.eval.judge_calibration import known_answer_pairs, summarize  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.judge.pairwise import JUDGE_SCHEMA, PairwiseJudge, build_prompt, combine, vote  # noqa: E402
from agents.llm.claude_cli import LLMResult  # noqa: E402
from agents.loop.gate import gate  # noqa: E402
from agents.loop.interfaces import VerifyResult  # noqa: E402
from agents.loop.mocks import HARD, MockEnv  # noqa: E402
from agents.rubric.l2_rules import l2_checks  # noqa: E402
from agents.rubric.structural import ALL_CHECKS  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402


def answer(winner):
    return {"differences": [], "winner": winner, "confidence": "high", "reason": "r"}


class Stub:
    """Prefers the picture whose file name contains `good`, or always answers `fixed`."""
    def __init__(self, good=None, fixed=None):
        self.good, self.fixed, self.calls = good, fixed, []

    def ask(self, prompt, schema, system="", images=()):
        assert "picture2.png" in prompt and "textbook" in system and len(images) == 2
        self.calls.append([Path(i).name for i in images])
        if self.fixed:
            return LLMResult(answer(self.fixed), False, f"k{len(self.calls)}")
        w = "picture1" if self.good in Path(images[0]).name else "picture2"
        return LLMResult(answer(w), False, f"k{len(self.calls)}")


def test_votes_cancel_position():
    assert vote("picture1", "A") == "A" and vote("picture1", "B") == "B" and vote("picture2", "B") == "A"
    assert vote("no_difference", "A") == "tie"
    assert combine(["A", "A"]) == "A" and combine(["A", "tie"]) == "A" and combine(["A", "B"]) == "tie"
    jsonschema.Draft202012Validator.check_schema(JUDGE_SCHEMA)
    jsonschema.validate(answer("picture1"), JUDGE_SCHEMA)


def test_judge_asks_both_orders():
    n, _, _ = five_t_ota()
    s = analyze(n)
    p = build_prompt(n, s)
    assert all(d.id in p for d in n.devices) and "SYM" in p and "R10" in p
    st = Stub(good="good")
    v = PairwiseJudge(llm=st).compare_pictures(n, s, "good.png", "bad.png")
    assert st.calls == [["good.png", "bad.png"], ["bad.png", "good.png"]]
    assert v.winner == "A" and v.strong and v.votes == ["A", "A"]
    v = PairwiseJudge(llm=Stub(good="good")).compare_pictures(n, s, "bad.png", "good.png")
    assert v.winner == "B" and v.strong
    v = PairwiseJudge(llm=Stub(fixed="picture1")).compare_pictures(n, s, "x.png", "y.png")   # always first
    assert v.winner == "tie" and not v.consistent and not v.strong


def test_compare_renders_both_layouts():
    n, _, l = five_t_ota()
    env = MockEnv()
    l = env.route(n, l)
    st = Stub(fixed="no_difference")
    v = PairwiseJudge(llm=st, render=env.render).compare(n, analyze(n), l, l)
    assert v.votes == ["tie", "tie"] and st.calls == [["a.png", "b.png"], ["b.png", "a.png"]]


def test_gate_asks_the_judge_last_and_only_when_needed():
    ok = VerifyResult(True)
    base = dict.fromkeys(HARD, 0.0) | {"wire_length": 100.0, "bends": 10.0, "area": 400.0}

    def never():
        raise AssertionError("judge must not be asked")
    assert gate(ok, base, 0.5, base, 0.5).reason.startswith("Level 2")               # no judge: as before
    assert gate(ok, base, 0.5, base, 0.5, prefer=lambda: True).accepted              # rubric equal, judge yes
    d = gate(ok, base, 0.5, base, 0.5, prefer=lambda: False)
    assert not d.accepted and "judge does not prefer" in d.reason
    assert not gate(ok, base, 0.4, base, 0.5, prefer=never).accepted                  # rubric lower: no
    assert gate(ok, base, 0.6, base, 0.5, prefer=never).accepted                      # rubric gain: no need
    assert not gate(ok, base | {"crossings": 1.0}, 0.5, base, 0.5, prefer=never).accepted
    assert not gate(ok, base, 0.5, base, 0.5, faults={"SYM": 1}, cur_faults={"SYM": 0}, prefer=never).accepted
    assert not gate(VerifyResult(False, ["x"]), base, 0.5, base, 0.5, prefer=never).accepted


def test_loop_accepts_what_only_the_judge_sees():
    from agents.loop.interfaces import Critique
    from agents.loop.loop import LoopConfig, run
    n, _, l = five_t_ota()
    s = analyze(n)

    class OneCritic:
        def critique(self, n_, l_, s_):
            return [Critique("R10", ["BIAS"], "bias port too far from M5")]

    class MovePort:
        def propose(self, c, n_, l_, s_):
            return [[{"op": "MOVE", "items": ["port:BIAS"], "dx": 1, "dy": 0}]]

    class Judge:
        last, asked = None, 0

        def prefers(self, n_, s_, cand, cur):
            self.asked += 1
            self.last = type("V", (), {"summary": lambda self_: {"winner": "A"}})()
            return True
    flat = lambda n_, l_, s_: (0.5, {})   # noqa: E731  the rubric cannot see the change
    cfg = LoopConfig(max_rounds=1, patience=1)
    r = run(n, l, s, MockEnv(), OneCritic(), MovePort(), cfg, score_fn=flat)
    assert not r.accepted                                                   # no judge: rejected as before
    j = Judge()
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "log.jsonl"
        r = run(n, l, s, MockEnv(), OneCritic(), MovePort(), cfg, log_path=log, score_fn=flat, judge=j)
        assert r.accepted and j.asked == 1 and '"judge": {"winner": "A"}' in log.read_text(encoding="utf-8")


def test_delivery_judge_budget_and_failures():
    """The delivery's judge (decision D4): at most max_comparisons, then the loop stops asking; a failed
    request counts as no preference instead of dropping the L2 result."""
    from agents.formal_support import DeliveryJudge, ModelUnavailable
    from agents.loop.interfaces import Critique
    from agents.loop.loop import LoopConfig, run
    n, _, l = five_t_ota()
    s = analyze(n)

    class Inner:
        last, asked, fail = None, 0, False

        def prefers(self, n_, s_, cand, cur):
            self.asked += 1
            if self.fail:
                raise ModelUnavailable("model failed after 3 attempts")
            self.last = type("V", (), {"summary": lambda self_: {"winner": "A"}})()
            return True
    inner = Inner()
    j = DeliveryJudge(inner, max_comparisons=1)
    assert j.prefers(n, s, l, l) and j.exhausted and j.stats()["preferred"] == 1
    assert not j.prefers(n, s, l, l) and inner.asked == 1 and j.last is None      # spent: not asked

    class OneCritic:
        def critique(self, n_, l_, s_):
            return [Critique("R10", ["BIAS"], "bias port too far from M5")]

    class MovePort:
        def propose(self, c, n_, l_, s_):
            return [[{"op": "MOVE", "items": ["port:BIAS"], "dx": 1, "dy": 0}]]
    flat = lambda n_, l_, s_: (0.5, {})   # noqa: E731
    cfg = LoopConfig(max_rounds=1, patience=1)
    j.last = "stale"
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "log.jsonl"
        r = run(n, l, s, MockEnv(), OneCritic(), MovePort(), cfg, log_path=log, score_fn=flat, judge=j)
        assert '"judge"' not in log.read_text(encoding="utf-8")                     # no stale verdict logged
    assert not r.accepted and inner.asked == 1                                      # budget spent before the loop
    inner2 = Inner()
    inner2.fail = True
    j2 = DeliveryJudge(inner2, max_comparisons=5)
    r = run(n, l, s, MockEnv(), OneCritic(), MovePort(), cfg, score_fn=flat, judge=j2)
    assert not r.accepted and j2.stats() == {"comparisons": 1, "max_comparisons": 5, "preferred": 0, "failures": 1}


def test_l2_r14_break_uses_the_l2_target():
    """Level 2 draws clocks filled: its R14 break turns a filled clock open, the rubric's does the reverse."""
    from agents.eval.perturb import BREAKS, L2_BREAKS
    from agents.ir import PortStyle
    from agents.spice import read_spice
    from agents.place.initial import place
    n = read_spice("* t\n.subckt t VDD VSS VIN VCLK VOUT\nM0 VOUT VIN X VSS nmos\nM1 X VCLK VSS VSS nmos\n"
                   "R0 VDD VOUT\n.ends t\n.end\n")
    s = analyze(n)
    l = place(n, s)
    for p in l.ports:
        p.style = PortStyle.FILLED if p.net == "VCLK" else PortStyle.OPEN
    l2 = L2_BREAKS["R14"](n, l, s)
    assert l2 is not None and l2_checks()["R14"](n, l, s).score == 1 > l2_checks()["R14"](n, l2, s).score
    l1 = BREAKS["R14"](n, l, s)
    assert l1 is None or ALL_CHECKS["R14"](n, l1, s).score < 1 or ALL_CHECKS["R14"](n, l, s).score < 1


def test_known_answer_pairs_are_real_breaks():
    pairs = known_answer_pairs(per_rule=1, ids=["ag-84", "ag-364"])
    assert pairs and {"R2", "SYM"} <= {p["rule"] for p in pairs}
    env = MockEnv()
    for p in pairs:
        n, s = p["netlist"], p["structure"]
        assert env.verify(n, p["original"]).ok and env.verify(n, p["broken"]).ok
        checks = {**ALL_CHECKS, **l2_checks()}
        assert checks[p["rule"]](n, p["original"], s).score == 1 > checks[p["rule"]](n, p["broken"], s).score


def test_summary_counts():
    recs = [{"kind": "known_answer", "rule": "R2", "winner": "A", "votes": ["A", "A"], "strong": True,
             "names_rule": True, "answers": [answer("picture1"), answer("picture2")]},
            {"kind": "known_answer", "rule": "R2", "winner": "tie", "votes": ["A", "B"], "strong": False,
             "names_rule": False, "answers": [answer("picture1"), answer("picture1")]},
            {"kind": "control", "rule": None, "winner": "tie", "votes": ["tie", "tie"], "strong": False,
             "names_rule": False, "answers": [answer("no_difference")] * 2}]
    s = summarize(recs)
    assert s["known_answer"] == {"pairs": 2, "original": 1, "original_both_orders": 1, "broken": 0, "tie": 1,
                                 "order_consistent": 1, "names_the_broken_rule": 1}
    assert s["position"]["picture1"] == 3 and s["controls"]["no_difference_both_orders"] == 1


def test_critic_alone_hides_code_findings_and_scores_found():
    from agents.critic.vision_critic import VisionCritic, build_prompt as critic_prompt
    from agents.eval.critic_calibration import found, judge_pair, summarize as critic_summary
    n, _, l = five_t_ota()
    s = analyze(n)
    assert "picture alone" in critic_prompt(n, s, None) and "picture alone" not in critic_prompt(n, s, [])

    class NoBase:
        def critique(self, *a):
            raise AssertionError("code findings must not be computed")

    class Stub:
        def ask(self, prompt, schema, system="", images=()):
            assert "picture alone" in prompt
            return LLMResult({"critiques": [], "rejected_code_findings": []}, False, "k")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        png = f.name
    try:
        assert VisionCritic(llm=Stub(), picture=lambda *_: png, base=NoBase(), code_findings=False).critique(n, l, s) == []
    finally:
        Path(png).unlink()
    c = {"rule": "SYM", "targets": ["MN3", "MN2"]}
    assert found([c], "R4", {"MN3"}, False) == {"strict": False, "loose": True}
    assert found([c], "R3", {"MN3"}, True) == {"strict": False, "loose": False}
    assert found([{"rule": "R4", "targets": []}], "R4", set(), False)["strict"]
    pair = known_answer_pairs(per_rule=1, ids=["ag-84"], rules=["R2"])[0]
    moved = next(iter(judge_pair(pair, [], [])["changed"]))
    r = judge_pair(pair, [{"rule": "R2", "targets": [moved]}], [])
    rec = {"rule": "R2", **r, "broken_critiques": [1], "original_critiques": [], "unknown_names": 0}
    assert critic_summary([rec])["all"]["tells_apart_strict"] == 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory():
        for name, fn in list(globals().items()):
            if name.startswith("test_"):
                fn()
                print("ok", name)
