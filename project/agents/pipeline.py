"""
The whole pipeline on one SPICE netlist (the proposal's eight stages), with a stand-in wherever a
teammate's module does not exist yet:

  1 parsing          netlist_ir (0.2 truth) + netlist_ir.adapter  (run_from_spice; agents/spice.py only
                     for the dataset scripts)
  2 graph analysis   agents/rubric/structure_lite   analyze        (Qian's structure.json later)
  3 placement        agents/place/initial.py        place          (Qian's placement later)
  4 route + evaluate agents/loop/mocks.py MockEnv, agents/loop/recommend.py   (Yaohui's later)
  5 L1 agent         agents/l1/                     run_l1         (rule-based or model agent)
  6 verification     agents/verify: inside both gates (MockEnv.verify), and on each stage's output with
                     the fallback policy (verifier.py); the final acceptance of the result is
                     acceptance.convert.verify_layout against the 0.2 truth (run_from_spice)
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


@dataclass
class FormalResult:
    """run_from_spice: the 0.2 truth, what the stages made of it, and the final acceptance report."""
    truth: dict                    # netlist.json, ir_version 0.2 (the connectivity truth)
    netlist: Netlist               # the adapter's agents.ir.Netlist (what the stages read)
    pipeline: PipelineResult
    exported: Layout               # pipeline.layout after the export step (agents/export.py)
    overlaps_merged: int           # same-net collinear overlaps the export step merged
    acceptance: dict               # report_version 0.2: `exported` against `truth`


def run_from_spice(path, env, top: str | None = None, svg: str | None = None, **kw) -> FormalResult:
    """The formal flow (members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1, update point 1):
    SPICE -> Zhaoting's 0.2 parser -> adapter -> the stages above -> final acceptance against the
    ORIGINAL 0.2 document (never against the adapter's conversion, decision 4), after the export
    step (agents/export.py). agents/spice.py's
    flattening is not used. Raises netlist_ir.ParseError / netlist_ir.adapter.AdapterError when the
    netlist cannot be read or v1 cannot draw it. kw goes to run_pipeline (l1_agent, l2, picture...)."""
    from acceptance.convert import verify_layout
    from netlist_ir import parse_file
    from netlist_ir.adapter import to_netlist
    truth = parse_file(path, top=top)
    n = to_netlist(truth)
    picture = kw.pop("picture", None)
    result = run_pipeline(n, env, **kw)
    # export: a net's overlapping collinear pieces drawn once (item 3 decision 8 allows the router
    # to do this before export; the stand-in router leaves them)
    from agents.export import merge_overlaps
    exported, merged = merge_overlaps(result.layout)
    # the picture is drawn from the exported layout, the one that is accepted (Codex review
    # 2026-12-03, finding 12); `svg` is a drawing given from outside and is checked as given
    if picture:
        env.render(n, exported, picture)
        result.picture = picture
        # If this entry point produced an SVG, acceptance must inspect that
        # exact output unless the caller explicitly supplied another SVG.
        if svg is None and str(picture).lower().endswith('.svg'):
            from pathlib import Path
            svg = Path(picture).read_text(encoding='utf-8')
    return FormalResult(truth, n, result, exported, merged, verify_layout(truth, exported, svg=svg, n=n))
