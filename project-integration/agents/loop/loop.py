"""
The agent loop (plan step 4):  critic -> grounding filter -> refiner -> apply -> route -> verify -> gate

    result = run(netlist, layout, structure, env=MockEnv(), critic=RuleCritic(), refiner=RuleRefiner(),
                 log_path="results/runs/x.jsonl")

Each round the critic lists what breaks the conventions; critiques naming devices or nets the netlist
does not have are dropped (contribution C2). For each critique, the refiner's candidate edit batches
are tried in order on the current layout; a candidate is routed, verified and measured, and the gate
(gate.py, contribution C3) accepts it only if connectivity holds, the symmetry and grouping faults
(agents/rubric/structural.py: SYM, GRP) are not more than in the current layout, Level 1 is not
worse than in the starting layout (the Level 1 output this stage receives; comparing with the latest
layout instead would make acceptance depend on the order of edits), and either a symmetry/grouping
fault is removed or the rubric improves. With `judge` (agents/judge/pairwise.py; None by default) a
candidate with no rubric gain, but none lost, is also accepted when the vision judge prefers it over
the current layout in both picture orders; a judge with an `exhausted` flag (a spent budget) is no
longer asked. For each critique, compare the allowed candidates and select
the best accepted one; `pick="first"` retains the earlier first-accepted behaviour. After an acceptance
the critiques are recomputed; a critique already tried is not tried again.
Rejected edit batches and gate decisions can be fed back to refiners that support
`propose_with_feedback`; other refiners keep the original interface. Critique selection rotates
between unsuccessful rounds, so a fixed limit does not permanently hide later critiques.

Stops: no critiques left, `patience` rounds without improvement, or `max_rounds`.
Every attempt is one JSON line in the log.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from agents.dsl import apply
from agents.dsl.edits import edit_to_dict
from agents.ir import Layout, Netlist, Structure
from agents.loop.gate import GateConfig, gate
from agents.loop.interfaces import Critic, Critique, Env, Refiner, VerifyResult
from agents.rubric.l2_rules import l2_score_all
from agents.rubric.structural import faults as structural_faults


@dataclass
class LoopConfig:
    max_rounds: int = 6
    patience: int = 2
    max_candidates: int = 4                # per critique
    max_critiques: int | None = None       # critiques tried per pass (each try is a model call with a model refiner)
    gate: GateConfig = field(default_factory=GateConfig)
    pick: str = "best"                    # best accepted candidate per critique, or first


@dataclass
class LoopResult:
    layout: Layout
    score: float | None
    metrics: dict
    verify: VerifyResult
    start_score: float | None
    start_metrics: dict
    faults: dict                           # violated SYM / GRP items at the end
    start_faults: dict
    accepted: list[dict]
    rounds: int
    stop: str
    attempts: int


def ground(critiques: list[Critique], n: Netlist) -> tuple[list[Critique], list[Critique]]:
    """Keep critiques whose targets all exist in the netlist (device ids or net names)."""
    known = {d.id for d in n.devices} | set(n.nets()) | set(n.ports)
    kept = [c for c in critiques if all(t in known for t in c.targets)]
    return kept, [c for c in critiques if c not in kept]


def run(n: Netlist, layout: Layout, s: Structure | None, env: Env, critic: Critic, refiner: Refiner,
        cfg: LoopConfig = LoopConfig(), log_path: str | Path | None = None, score_fn=None,
        faults_fn=structural_faults, judge=None) -> LoopResult:
    if cfg.pick not in ('best', 'first'):
        raise ValueError("L2 pick must be 'best' or 'first'")

    def default_score(n_, l_, s_):
        results, total = l2_score_all(n_, l_, s_)          # L2 rule weights (agents/rubric/l2_rules.yaml)
        return total, {cid: r.score for cid, r in results.items()}
    score_fn = score_fn or default_score              # -> (overall score, per-rule scores)
    log = open(log_path, "w", encoding="utf-8") if log_path else None

    def write(rec: dict) -> None:
        if log:
            log.write(json.dumps(rec, default=str) + "\n")

    cur = env.route(n, layout)
    v, m, (sc, rules), f = env.verify(n, cur), env.metrics(n, cur), score_fn(n, cur, s), faults_fn(n, cur, s)
    start_m, start_sc, start_f, start_v = dict(m), sc, dict(f), v
    write({"event": "start", "score": sc, "rules": rules, "faults": f, "metrics": m, "verify": asdict(v)})
    accepted, attempts, stale, stop, rnd = [], 0, 0, f"max rounds ({cfg.max_rounds})", 0
    # learned rules (docs/L2_AUTO_RULES.md): the edits proposed for a learned rule that is switched on
    # may grow the soft Level 1 metrics by up to AUTO_SOFT_TOLERANCE (the L1 gate's 25 %) over the
    # start instead of 10 %. After one is accepted, later edits keep their 10 % over what it reached,
    # but no edit ever goes past the 25 % budget over the start. Learned rules off: unchanged.
    from agents.rubric.l2_auto_rules import AUTO_SOFT_TOLERANCE, active_auto_ids
    auto_ids = active_auto_ids()
    soft_ref = dict(start_m)
    auto_gate = replace(cfg.gate, soft_tolerance=max(cfg.gate.soft_tolerance, AUTO_SOFT_TOLERANCE))

    def base_soft_ref() -> dict:
        """Reference for a base edit: 10 % over soft_ref, capped at the learned-rule budget."""
        t = cfg.gate.soft_tolerance
        return {k: min(soft_ref.get(k, 0) * (1 + t), start_m.get(k, 0) * (1 + auto_gate.soft_tolerance)) / (1 + t)
                for k in set(soft_ref) | set(start_m)}
    feedback: dict[tuple, list[dict]] = {}
    cursor = 0
    for rnd in range(1, cfg.max_rounds + 1):
        tried: set[tuple] = set()
        improved = False
        while True:
            critiques, dropped = ground(critic.critique(n, cur, s), n)
            for c in dropped:
                write({"event": "dropped", "round": rnd, "critique": asdict(c), "why": "unknown target"})
            todo = [c for c in critiques if (c.rule, tuple(c.targets), c.message) not in tried]
            if todo and cfg.max_critiques and not tried:
                start_at = cursor % len(todo)
                todo = todo[start_at:] + todo[:start_at]
            todo = todo[:cfg.max_critiques] if cfg.max_critiques else todo
            if not critiques:
                stop = "no open violations"
                break
            if not todo:
                break
            hit = False
            for c in todo:
                key = (c.rule, tuple(c.targets), c.message)
                tried.add(key)
                propose_feedback = getattr(refiner, 'propose_with_feedback', None)
                candidates = (propose_feedback(c, n, cur, s, list(feedback.get(key, [])))
                              if callable(propose_feedback) else refiner.propose(c, n, cur, s))
                best = None
                for edits in candidates[:cfg.max_candidates]:
                    attempts += 1
                    res = apply(edits, n, cur, s, atomic=True)
                    rec = {"event": "attempt", "round": rnd, "critique": asdict(c), "edits": edits,
                           "rejected": [why for _, why in res.rejected]}
                    if not res.applied:
                        reason = ('edit batch rejected: ' + '; '.join(rec['rejected'])
                                  if rec['rejected'] else 'no edit applied')
                        feedback.setdefault(key, []).append({'edits': edits, 'reason': reason})
                        write({**rec, "decision": reason})
                        continue
                    cand = env.route(n, res.layout)
                    cv, cm, (cs, crules) = env.verify(n, cand), env.metrics(n, cand), score_fn(n, cand, s)
                    cf = faults_fn(n, cand, s)
                    # Level 1 vs the starting layout; symmetry and grouping vs the current one
                    prefer = None
                    if judge is not None:
                        judge.last = None                 # so a verdict is logged only for this candidate
                    if judge is not None and not getattr(judge, "exhausted", False):
                        prefer = lambda: judge.prefers(n, s, cand, cur)   # noqa: E731 (called at most once, here)
                    auto = c.rule in auto_ids
                    d = gate(cv, cm, cs, start_m, sc, auto_gate if auto else cfg.gate, cf, f, prefer,
                             cur_verify=start_v,
                             soft_ref=start_m if auto else (base_soft_ref() if auto_ids else None))   # shorts: vs the start
                    if judge is not None and judge.last is not None:
                        rec["judge"] = judge.last.summary()
                    write({**rec, "score": cs, "faults": cf, "metrics": cm, "decision": d.reason})
                    if d.accepted:
                        rank = (-sum(cf.get(k, 0) for k in ('SYM', 'GRP')),
                                cs if cs is not None else float('-inf'),
                                -cm.get('crossings', 0), -cm.get('wire_length', 0),
                                -cm.get('bends', 0), -cm.get('area', 0))
                        if best is None or rank > best[0]:
                            best = (rank, cand, cv, cm, cs, crules, cf, res.applied, d.reason)
                        if cfg.pick == 'first':
                            break
                        continue
                    feedback.setdefault(key, []).append({'edits': edits, 'reason': d.reason})
                if best is not None:
                    _, cur, v, m, sc, rules, f, applied, reason = best
                    if c.rule in auto_ids:
                        soft_ref = {k: max(soft_ref.get(k, 0), m.get(k, 0)) for k in set(soft_ref) | set(m)}
                    chosen = [edit_to_dict(e) for e in applied]
                    accepted += chosen
                    write({'event': 'chosen', 'round': rnd, 'critique': asdict(c),
                           'edits': chosen, 'decision': reason, 'score': sc, 'metrics': m})
                    feedback.clear()            # previous rejection reasons belong to the old layout
                    cursor = 0
                    hit = improved = True
                if hit:
                    break                          # recompute the critiques on the new layout
            if not hit:
                if cfg.max_critiques and critiques:
                    cursor = (cursor + len(todo)) % len(critiques)
                break
        if stop == "no open violations":
            break
        stale = 0 if improved else stale + 1
        write({"event": "round", "round": rnd, "score": sc, "improved": improved})
        if stale >= cfg.patience:
            stop = f"no improvement for {cfg.patience} rounds"
            break
    write({"event": "stop", "reason": stop, "score": sc, "faults": f, "metrics": m, "accepted": accepted})
    if log:
        log.close()
    return LoopResult(cur, sc, m, v, start_sc, start_m, f, start_f, accepted, rnd, stop, attempts)
