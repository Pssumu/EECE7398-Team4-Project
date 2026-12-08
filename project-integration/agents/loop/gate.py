"""
The acceptance gate (contribution C3). A candidate layout replaces the current one only if it meets
every constraint, in this order:
  1. connectivity holds        (Env.verify ok)
  2. symmetry and grouping do not get worse than in the current layout: the number of violated
     SYM items (matched pairs on one row, half circuits not crossed, differential pair mirrored) and
     of violated GRP items (no device inside another stage's region) may not grow
     (agents/rubric/structural.py). They are part of the drawing's correctness, not its looks: they
     show which devices are matched and which form a stage, so no gain elsewhere may pay for
     breaking them. They are not required to be zero, because the textbooks break them too
     (Allen & Holberg stagger differential pairs); "never worse" never calls a textbook figure wrong.
  3. Level 1 does not get worse than in the reference layout (the loop passes its starting layout,
     the Level 1 output): no hard metric goes up (net contacts, crossings, wires through symbols,
     device overlaps, label clashes, names touching the drawing); soft metrics (wire length, bends, area) may grow by at most
     `soft_tolerance` (10 %) - the proposal's "no Level 1 metric worse by more than epsilon"
and it improves something, correctness first:
  4. fewer symmetry/grouping faults (accepted even if the rubric score drops), else
  5. the rubric score (Level 2) goes up by more than `min_gain`, else
  6. only when the loop is given a judge (off by default): the rubric score is not lower and the
     pairwise vision judge (agents/judge/pairwise.py) prefers the candidate over the current layout
     in both picture orders. This lets in fixes the code rubric cannot see (crossings, feedback
     paths, the overall textbook look); every constraint above still binds. `prefer` is called
     only here, so the judge's two model calls are spent only on candidates that passed the rest.
The loop keeps the best layout so far, so a rejected candidate never costs anything.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from agents.loop.interfaces import VerifyResult
from agents.loop.mocks import HARD, SOFT


STRUCTURAL = ("SYM", "GRP")
KIND = {"SYM": "symmetry", "GRP": "grouping"}


@dataclass
class GateConfig:
    soft_tolerance: float = 0.10
    min_gain: float = 1e-6
    structural: tuple[str, ...] = STRUCTURAL


@dataclass
class Decision:
    accepted: bool
    reason: str


def gate(verify: VerifyResult, metrics: dict, score: float | None,
         cur_metrics: dict, cur_score: float | None, cfg: GateConfig = GateConfig(),
         faults: dict | None = None, cur_faults: dict | None = None,
         prefer: Callable[[], bool] | None = None, cur_verify: VerifyResult | None = None,
         soft_ref: dict | None = None) -> Decision:
    """metrics / cur_metrics: Level 1 of the candidate and of the reference (starting) layout.
    faults / cur_faults: violated structural items ({"SYM": k, "GRP": m}) of the candidate and of
    the current layout. prefer: asks the judge whether it prefers the candidate (None: no judge).
    soft_ref: the reference for the soft metrics only (default cur_metrics); the loop raises it after
    accepting a learned-rule edit (docs/L2_AUTO_RULES.md), hard metrics always compare with cur_metrics."""
    soft_ref = cur_metrics if soft_ref is None else soft_ref
    faults, cur_faults = faults or {}, cur_faults or {}
    if not verify.ok:
        return Decision(False, f"connectivity: {verify.differences[0]}")
    if cur_verify is not None and verify.shorts > cur_verify.shorts:
        return Decision(False, f"connectivity: shorts {cur_verify.shorts} -> {verify.shorts}")
    for k in cfg.structural:
        before, after = cur_faults.get(k, 0), faults.get(k, 0)
        if after > before:
            return Decision(False, f"{KIND.get(k, k)}: {k} faults {before} -> {after}")
    for k in HARD:
        if metrics.get(k, 0) > cur_metrics.get(k, 0):
            return Decision(False, f"Level 1: {k} {cur_metrics.get(k, 0):g} -> {metrics[k]:g}")
    for k in SOFT:
        before, after = soft_ref.get(k, 0), metrics.get(k, 0)
        if after > before * (1 + cfg.soft_tolerance) + 1e-9:
            return Decision(False, f"Level 1: {k} {before:g} -> {after:g} (over {cfg.soft_tolerance:.0%})")
    before = sum(cur_faults.get(k, 0) for k in cfg.structural)
    after = sum(faults.get(k, 0) for k in cfg.structural)
    if after < before:
        return Decision(True, f"accepted: symmetry/grouping faults {before} -> {after}")
    if score is not None and cur_score is not None and score > cur_score + cfg.min_gain:
        return Decision(True, f"accepted: rubric {cur_score:.4f} -> {score:.4f}")
    lower = score is not None and cur_score is not None and score < cur_score - cfg.min_gain
    if prefer is None or lower:
        return Decision(False, f"Level 2: rubric {cur_score} -> {score}, no gain")
    if prefer():
        return Decision(True, f"accepted: judge prefers it in both orders (rubric {cur_score} -> {score})")
    return Decision(False, f"Level 2: rubric {cur_score} -> {score}, no gain; judge does not prefer it")
