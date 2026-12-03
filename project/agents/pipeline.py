"""
The whole pipeline on one SPICE netlist (the proposal's eight stages), with a stand-in wherever a
teammate's module does not exist yet:

  1 parsing          agents/spice.py                read_spice     (Zhaoting's parser later)
  2 graph analysis   agents/rubric/structure_lite   analyze        (Qian's structure.json later)
  3 placement        agents/place/initial.py        place          (Qian's placement later)
  4 route + evaluate agents/loop/mocks.py MockEnv, agents/loop/recommend.py   (Yaohui's later)
  5 L1 agent         agents/l1/                     run_l1         (rule-based or model agent)
  6 verification     agents/verify: inside both gates (MockEnv.verify), and on each stage's output with
                     the fallback policy (verifier.py)          (Zhaoting's verifier later)
  7 L2 critic + refiner  agents/loop/loop.py        run            (rule-based or model agents)
  8 final rendering  MockEnv.render                                 (Yaohui's Schemdraw later)

    r = run_pipeline(read_spice("data/verified93/spice/ag-142.sp"), env=MockEnv(),
                     l1_agent=RuleL1Agent(), l2=(RuleCritic(), RuleRefiner()), picture="out.png")

Each stage starts from the previous one's layout: the L1 gate keeps the structure and the
conventions the placement got right; the L2 gate keeps every Level 1 metric at least as good as the
L1 output. `l1_agent=None` or `l2=None` skips that stage.

Stage 6 also checks each agent stage's output (agents/verify/verifier.py): if it breaks connectivity
or shorts more nets than its input, the stage's input is kept instead, and after Fallback.limit
failures in a row the baseline (the placed drawing). The gates refuse such candidates already, so
allback.fallbacks stays 0 unless a stage bypasses its gate.
"""
from __future__ import annotations

from dataclasses import dataclass

from agents.ir import Layout, Netlist, Structure
from agents.l1.loop import L1Config, L1Result, run_l1
from agents.loop.loop import LoopConfig, LoopResult, run
from agents.place import place
from agents.rubric.structure_lite import analyze
from agents.verify.verifier import Fallback, Verification, verify


@dataclass
class PipelineResult:
    structure: Structure
    placed: Layout                 # stage 3, routed
    l1: L1Result | None            # stage 5
    l2: LoopResult | None          # stage 7
    layout: Layout                 # the final layout (routed)
    picture: str | None = None     # stage 8
    verification: dict[str, Verification] | None = None    # stage 6 on each stage's output
    fallback: Fallback | None = None


def run_pipeline(n: Netlist, env, l1_agent=None, l2=None, l1_cfg: L1Config = L1Config(),
                 l2_cfg: LoopConfig = LoopConfig(), picture: str | None = None,
                 l1_log=None, l2_log=None, l1_recommend=None) -> PipelineResult:
    s = analyze(n)
    placed = env.route(n, place(n, s))
    cur = placed
    checks = {"placed": verify(n, placed)}
    fb = Fallback()
    r1 = r2 = None
    if l1_agent is not None:
        kw = {"recommend_fn": l1_recommend} if l1_recommend is not None else {}
        r1 = run_l1(n, cur, s, env, l1_agent, l1_cfg, log_path=l1_log, **kw)
        checks["l1"] = verify(n, r1.layout)
        cur_v = checks["placed"]
        cur = fb.choose("L1", r1.layout, checks["l1"], cur, cur_v, placed)
    if l2 is not None:
        critic, refiner = l2
        start, start_v = cur, verify(n, cur)
        r2 = run(n, cur, s, env, critic, refiner, l2_cfg, log_path=l2_log)
        checks["l2"] = verify(n, r2.layout)
        cur = fb.choose("L2", r2.layout, checks["l2"], start, start_v, placed)
    if picture:
        env.render(n, cur, picture)
    return PipelineResult(s, placed, r1, r2, cur, picture, checks, fb)
