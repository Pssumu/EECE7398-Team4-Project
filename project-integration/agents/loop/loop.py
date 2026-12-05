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
the current layout in both picture orders. The first accepted candidate becomes the current layout,
which is always the best so far. After an acceptance the critiques are recomputed; a critique already tried is not tried again.

Stops: no critiques left, `patience` rounds without improvement, or `max_rounds`.
Every attempt is one JSON line in the log.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from agents.dsl import apply
from agents.dsl.edits import edit_to_dict
from agents.ir import Layout, Netlist, Structure
from agents.loop.gate import GateConfig, gate
from agents.loop.interfaces import Critic, Critique, Env, Refiner, VerifyResult
from agents.rubric.checks import score_all
from agents.rubric.structural import faults as structural_faults


@dataclass
class LoopConfig:
    max_rounds: int = 6
    patience: int = 2
    max_candidates: int = 4                # per critique
    max_critiques: int | None = None       # critiques tried per pass (each try is a model call with a model refiner)
    gate: GateConfig = field(default_factory=GateConfig)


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
    def default_score(n_, l_, s_):
        results, total = score_all(n_, l_, s_)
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
    for rnd in range(1, cfg.max_rounds + 1):
        tried: set[tuple] = set()
        improved = False
        while True:
            critiques, dropped = ground(critic.critique(n, cur, s), n)
            for c in dropped:
                write({"event": "dropped", "round": rnd, "critique": asdict(c), "why": "unknown target"})
            todo = [c for c in critiques if (c.rule, tuple(c.targets), c.message) not in tried]
            todo = todo[:cfg.max_critiques] if cfg.max_critiques else todo
            if not critiques:
                stop = "no open violations"
                break
            if not todo:
                break
            hit = False
            for c in todo:
                tried.add((c.rule, tuple(c.targets), c.message))
                for edits in refiner.propose(c, n, cur, s)[:cfg.max_candidates]:
                    attempts += 1
                    res = apply(edits, n, cur, s)
                    rec = {"event": "attempt", "round": rnd, "critique": asdict(c), "edits": edits,
                           "rejected": [why for _, why in res.rejected]}
                    if not res.applied:
                        write({**rec, "decision": "no edit applied"})
                        continue
                    cand = env.route(n, res.layout)
                    cv, cm, (cs, crules) = env.verify(n, cand), env.metrics(n, cand), score_fn(n, cand, s)
                    cf = faults_fn(n, cand, s)
                    # Level 1 vs the starting layout; symmetry and grouping vs the current one
                    prefer = None
                    if judge is not None:
                        judge.last = None
                        prefer = lambda: judge.prefers(n, s, cand, cur)   # noqa: E731 (called at most once, here)
                    d = gate(cv, cm, cs, start_m, sc, cfg.gate, cf, f, prefer, cur_verify=start_v)   # shorts: vs the start
                    if judge is not None and judge.last is not None:
                        rec["judge"] = judge.last.summary()
                    write({**rec, "score": cs, "faults": cf, "metrics": cm, "decision": d.reason})
                    if d.accepted:
                        cur, v, m, sc, rules, f = cand, cv, cm, cs, crules, cf
                        accepted += [edit_to_dict(e) for e in res.applied]
                        hit = improved = True
                        break
                if hit:
                    break                          # recompute the critiques on the new layout
            if not hit:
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
