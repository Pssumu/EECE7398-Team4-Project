"""
The L1 layout optimisation loop (proposal stage 5):  recommendations -> agent -> apply -> route ->
verify -> evaluate -> L1 gate, until the targets are met or the iteration limit is reached.

    result = run_l1(netlist, layout, structure, env=MockEnv(), agent=RuleL1Agent(), log_path="results/runs/x.jsonl")

Each iteration, the evaluation step lists what hurts readability (agents/loop/recommend.py, the
stand-in for Yaohui's recommendations: overlapping parts, wires through symbols, wires touching,
crossings, names in the way, long wires). The agent gets the layout, the metrics, the structure and
these recommendations (the model agent also the picture), and proposes candidate edit batches. Each
candidate is applied, re-routed, verified and measured; of those the L1 gate accepts, the one with
the fewest problems (then the shortest drawing) becomes the current layout (`pick="first"`: the
first accepted), which is always the best so far. Refused candidates go back to the agent with
the reason in the next iteration (proposal stage 6: issues are returned to the active stage).

Stops: no recommendation left ("targets met"), the agent has nothing more to propose, `patience`
iterations without an accepted edit, or `max_iters`.

L1 gate (all must hold):
  1. connectivity holds: no net drawn in pieces, and no more nets shorted together than now (the
     netlist read back from the drawing, agents/verify);
  2. symmetry and grouping faults (SYM, GRP) not more than in the current layout: the circuit's
     organisation is kept, as in the L2 gate;
  3. Level 2 (the rubric score) at most `l2_tolerance` below the start, so readability is not
     bought by breaking the conventions the placement got right (the L2 stage polishes them);
  4. no soft metric (wire length, bends, area) more than `soft_limit` above the start;
  5. it improves Level 1: fewer problems (weighted: an overlap counts 4, a wire through a symbol or
     two nets touching 3, a name tag on a pin 2, a crossing or a name in the way 1), or as many
     problems and a shorter, simpler drawing (wire length, bends and area relative to the start,
     averaged, down by at least `min_soft_gain`).
Problems of different kinds may trade (one overlap removed for two crossings added is a gain). The
L2 stage then takes this layout as its start: from there no Level 1 metric may get worse.

Only geometric edits are L1 edits (agents.dsl.edits.GEOMETRIC); names, port styles and bodies are L2's.

Since 2026-12-02 the gate also keeps the drawing's grid and its edges (checked first, they are cheap):
  - devices that shared a row (y) or a column (channel line) at the start still do: only whole rows
    and columns move, never a part on its own off its line;
  - a port that sat outside all parts on its side (an edge port) still does.
Since 2026-12-02 (evening) stages 4 and 6 also drive the search (A/B on the 20 in scripts/pipeline/ab_l1_variants.py:
94 -> 90 weighted problems, shorts 1 -> 0, congested tiles 3 -> 2):
  - cfg.hints: stage 4's heuristic hints (congestion, detours, symmetry, grouping) join the
    recommendations, so the agent looks in more places;
  - cfg.shorts_first: stage 6's shorts lead the recommendations (with the verifier's hint), and a
    candidate with fewer shorts is a gain by itself, before the problem count;
  - cfg.crowding: congested tiles and the detour ratio join length, bends and area in the tie-break;
  - cfg.crowding_limit (off: 97 problems): congested tiles never above the start's.
And the objective can be the proposal's score instead of the weighted problems (cfg.objective):
  score = w1 crossings/(start+1) + w2 length/start + w3 bends/start - w4 symmetry - w5 grouping,
  symmetry the rubric's R4, grouping the mean of R5 and R7 (each 0 to 1), weights in the priority
  order the proposal gives (crossings, bends, symmetry, grouping, length): 5, 1, 4, 3, 2 for
  w1..w5. Parts overlapping, wires through parts, wires of two nets touching, name tags on a pin and
  names in the way stay hard: never more than now. Not calibrated yet.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from agents.dsl import apply
from agents.dsl.edits import GEOMETRIC, edit_to_dict
from agents.ir import Layout, Netlist, Structure
from agents.loop.gate import KIND, STRUCTURAL, Decision
from agents.loop.interfaces import Critique, VerifyResult
from agents.loop.mocks import SOFT
from agents.loop.recommend import recommend
from agents.rubric.checks import score_all
from agents.rubric.structural import faults as structural_faults

HARD_WEIGHT = {"device_overlaps": 4.0, "through_symbols": 3.0, "net_contacts": 3.0, "label_clashes": 2.0,
               "crossings": 1.0, "text_clashes": 1.0}


@dataclass
class L1Config:
    max_iters: int = 150
    patience: int | None = None            # iterations without an accepted edit before stopping (None: no limit)
    max_candidates: int = 80               # tried per iteration
    pick: str = "best"                     # best: the accepted candidate with the fewest problems | first
    l2_tolerance: float = 0.02
    soft_limit: float = 0.25
    min_soft_gain: float = 0.005
    keep_grid: bool = True                 # rows, columns and edge ports of the start are kept
    objective: str = "problems"            # problems: the weighted count | score: the proposal's score
    weights: tuple = (5.0, 1.0, 4.0, 3.0, 2.0)   # w1 crossings, w2 length, w3 bends, w4 symmetry, w5 grouping
    min_score_gain: float = 1e-6
    # stages 4 and 6 driving the search (2026-12-02)
    hints: bool = True                     # stage 4's heuristic hints join the recommendations (evaluate.py)
    shorts_first: bool = True              # stage 6's shorts lead the recommendations, and fewer shorts is a
                                           # gain before the problem count (a short misstates the circuit)
    crowding: bool = True                  # congested tiles and the detour ratio join the tie-break
    crowding_limit: bool = False           # congested tiles never above the start's


@dataclass
class L1View:
    """What the agent gets besides the netlist, layout and structure."""
    metrics: dict
    recommendations: list[Critique]
    refused: list[dict]                    # the previous iteration's refused candidates: {edits, why}
    iteration: int


@dataclass
class State:
    verify: VerifyResult
    metrics: dict
    score: float | None
    rules: dict
    faults: dict


@dataclass
class L1Result:
    layout: Layout
    state: State
    start: State
    accepted: list[dict]
    iterations: int
    stop: str
    attempts: int
    left: list[Critique] = field(default_factory=list)      # recommendations still open at the end


def problems(m: dict) -> float:
    """Weighted count of Level 1 problems."""
    return sum(w * m.get(k, 0) for k, w in HARD_WEIGHT.items())


def soft_cost(m: dict, start: dict) -> float:
    """Wire length, bends and area relative to the start, averaged (1.0 = as at the start); with the
    crowding measures in the metrics (cfg.crowding), congested tiles and the detour ratio too."""
    terms = [m.get(k, 0) / max(start.get(k, 0), 1) for k in SOFT]
    if "congested_tiles" in m and "congested_tiles" in start:
        terms.append((m["congested_tiles"] + 1) / (start["congested_tiles"] + 1))
        terms.append(m["detour_ratio"] / max(start["detour_ratio"], 1e-9))
    return sum(terms) / len(terms)


def crowding(n, layout: Layout) -> dict:
    """Stage 4's congestion and routing-complexity measures (agents/loop/evaluate.py)."""
    from agents.loop.evaluate import congestion, detours
    return {"congested_tiles": congestion(n, layout)[0]["congested_tiles"],
            "detour_ratio": detours(n, layout)[0]["detour_ratio"]}


def measure(env, n, layout: Layout, cfg: "L1Config") -> dict:
    m = env.metrics(n, layout)
    if cfg.crowding or cfg.crowding_limit:
        m = {**m, **crowding(n, layout)}
    return m


def short_recs(v: VerifyResult) -> list[Critique]:
    """Stage 6's shorts as the first recommendations: the devices and nets involved, the place, and
    the verifier's hint (which part to move, or which wire to re-route)."""
    out = []
    for m in v.mismatches:
        if m.kind != "short":
            continue
        devs = list(dict.fromkeys(p.split(".", 1)[0] for p in m.pins))
        out.append(Critique("L1.short", [*devs, *m.nets], m.text(), 10.0))
    return out


def recommendations(n, layout: Layout, s, v: VerifyResult, cfg: "L1Config", recommend_fn=None) -> list[Critique]:
    if recommend_fn is None:
        from agents.loop.evaluate import recommend_with_heuristics
        recommend_fn = recommend_with_heuristics if cfg.hints else recommend
    recs = recommend_fn(n, layout, s)
    return (short_recs(v) + recs) if cfg.shorts_first else recs


HARD = ("device_overlaps", "through_symbols", "net_contacts", "label_clashes", "text_clashes")


def _line(p, dtype) -> int:
    from agents.dsl.geometry import channel_x
    from agents.rubric.structure_lite import CHANNEL
    return channel_x(p, dtype) if dtype in CHANNEL and p.rotation % 180 == 0 else p.x


def grid_of(n, layout: Layout) -> dict:
    """The start's rows, columns and edge ports, which the gate keeps (cfg.keep_grid)."""
    from agents.ir import bbox
    types = {d.id: d.type for d in n.devices}
    pl = [p for p in layout.placements if p.device in types]
    rows, cols = {}, {}
    for p in pl:
        rows.setdefault(p.y, []).append(p.device)
        cols.setdefault(_line(p, types[p.device]), []).append(p.device)
    boxes = [bbox(p, types[p.device]) for p in pl]
    x0, x1 = min(b[0] for b in boxes), max(b[2] for b in boxes)
    edge = [(q.net, k, "left") for k, q in enumerate(layout.ports) if q.x < x0] + \
           [(q.net, k, "right") for k, q in enumerate(layout.ports) if q.x > x1]
    return {"rows": [g for g in rows.values() if len(g) > 1], "cols": [g for g in cols.values() if len(g) > 1],
            "edge": edge}


def grid_kept(n, layout: Layout, g: dict) -> str | None:
    """None if the candidate keeps the start's rows, columns and edge ports, else what it breaks."""
    from agents.ir import bbox
    types = {d.id: d.type for d in n.devices}
    pl = {p.device: p for p in layout.placements if p.device in types}
    for grp in g["rows"]:
        if len({pl[i].y for i in grp if i in pl}) > 1:
            return f"grid: {', '.join(grp)} no longer share a row"
    for grp in g["cols"]:
        if len({_line(pl[i], types[i]) for i in grp if i in pl}) > 1:
            return f"grid: {', '.join(grp)} no longer share a column"
    boxes = [bbox(p, types[i]) for i, p in pl.items()]
    x0, x1 = min(b[0] for b in boxes), max(b[2] for b in boxes)
    for net, k, side in g["edge"]:
        q = layout.ports[k] if k < len(layout.ports) else None
        if q is None or q.net != net:
            continue
        if (side == "left" and q.x >= x0) or (side == "right" and q.x <= x1):
            return f"edge: port {net} is no longer outside the parts on the {side}"
    return None


def objective_score(m: dict, rules: dict, start: dict, w: tuple) -> float:
    """The proposal's score (lower is better)."""
    sym = rules.get("R4")
    grp = [v for v in (rules.get("R5"), rules.get("R7")) if v is not None]
    return (w[0] * m["crossings"] / (start["crossings"] + 1) + w[1] * m["wire_length"] / max(start["wire_length"], 1)
            + w[2] * m["bends"] / max(start["bends"], 1)
            - w[3] * (sym if sym is not None else 1.0) - w[4] * (sum(grp) / len(grp) if grp else 1.0))


def l1_gate(n, s, env, cand: Layout, cur: State, start: State, cfg: L1Config,
            score_fn, faults_fn, grid=None) -> tuple[Decision, State | None]:
    """Cheap tests first: the grid, the metrics, then connectivity, structure and the rubric."""
    if grid is not None:
        broken = grid_kept(n, cand, grid)
        if broken:
            return Decision(False, broken), None
    m = measure(env, n, cand, cfg)
    if cfg.crowding_limit and m["congested_tiles"] > start.metrics.get("congested_tiles", 0):
        return Decision(False, f"Level 1: congested tiles {start.metrics.get('congested_tiles', 0):g} at the start "
                               f"-> {m['congested_tiles']:g}"), None
    p, p0 = problems(m), problems(cur.metrics)
    c, c0 = soft_cost(m, start.metrics), soft_cost(cur.metrics, start.metrics)
    v, fewer = None, False
    if cfg.shorts_first and cur.verify.shorts > 0:       # stage 6 first: removing a short is a gain by itself
        v = env.verify(n, cand)
        fewer = v.ok and v.shorts < cur.verify.shorts
    if cfg.objective == "score":
        worse = [k for k in HARD if m[k] > cur.metrics[k] + 1e-9]
        if worse:
            return Decision(False, f"Level 1: {worse[0]} {cur.metrics[worse[0]]:g} -> {m[worse[0]]:g}"), None
    elif not fewer and (p > p0 or (p == p0 and c > c0 - cfg.min_soft_gain)):
        return Decision(False, f"Level 1: no gain (problems {p0:g} -> {p:g}, length/bends/area {c0:.3f} -> {c:.3f})"), None
    for k in SOFT:
        if m[k] > start.metrics[k] * (1 + cfg.soft_limit) + 1e-9:
            return Decision(False, f"Level 1: {k} {start.metrics[k]:g} -> {m[k]:g} (over {cfg.soft_limit:.0%} above the start)"), None
    v = v or env.verify(n, cand)
    if not v.ok:
        return Decision(False, f"connectivity: {v.differences[0]}"), None
    if v.shorts > cur.verify.shorts:
        new = next((m.text() for m in v.mismatches if m.kind == "short"), "")
        return Decision(False, f"connectivity: shorts {cur.verify.shorts} -> {v.shorts} ({new})"), None
    f = faults_fn(n, cand, s)
    for k in STRUCTURAL:
        if f.get(k, 0) > cur.faults.get(k, 0):
            return Decision(False, f"{KIND[k]}: {k} faults {cur.faults.get(k, 0)} -> {f[k]}"), None
    sc, rules = score_fn(n, cand, s)
    if sc is not None and start.score is not None and sc < start.score - cfg.l2_tolerance - 1e-9:
        return Decision(False, f"Level 2: rubric {start.score:.4f} at the start -> {sc:.4f} (more than {cfg.l2_tolerance} lower)"), None
    if cfg.objective == "score":
        o, o0 = objective_score(m, rules, start.metrics, cfg.weights), objective_score(cur.metrics, cur.rules, start.metrics, cfg.weights)
        if o > o0 - cfg.min_score_gain:
            return Decision(False, f"score: no gain ({o0:.4f} -> {o:.4f})"), None
        return Decision(True, f"accepted: score {o0:.4f} -> {o:.4f}"), State(v, m, sc, rules, f)
    why = (f"accepted: shorts {cur.verify.shorts} -> {v.shorts} (problems {p0:g} -> {p:g})" if fewer else
           f"accepted: Level 1 problems {p0:g} -> {p:g}" if p < p0 else
           f"accepted: length/bends/area {c0:.3f} -> {c:.3f}")
    return Decision(True, why), State(v, m, sc, rules, f)


def _default_score(n, layout, s):
    results, total = score_all(n, layout, s)
    return total, {cid: r.score for cid, r in results.items()}


def run_l1(n: Netlist, layout: Layout, s: Structure | None, env, agent, cfg: L1Config = L1Config(),
           log_path: str | Path | None = None, recommend_fn=None, score_fn=None,
           faults_fn=structural_faults) -> L1Result:
    score_fn = score_fn or _default_score
    log = open(log_path, "w", encoding="utf-8") if log_path else None

    def write(rec: dict) -> None:
        if log:
            log.write(json.dumps(rec, default=str) + "\n")

    cur = env.route(n, layout)
    sc, rules = score_fn(n, cur, s)
    st = State(env.verify(n, cur), measure(env, n, cur, cfg), sc, rules, faults_fn(n, cur, s))
    start = st
    grid = grid_of(n, cur) if cfg.keep_grid else None
    write({"event": "start", "score": sc, "faults": st.faults, "metrics": st.metrics, "verify": asdict(st.verify)})
    accepted, refused, attempts, stale, it = [], [], 0, 0, 0
    stop, recs = f"max iterations ({cfg.max_iters})", []
    for it in range(1, cfg.max_iters + 1):
        recs = recommendations(n, cur, s, st.verify, cfg, recommend_fn)
        if not recs:
            stop = "targets met: no Level 1 problem left"
            break
        cands = agent.propose(n, cur, s, L1View(st.metrics, recs, refused, it))[:cfg.max_candidates]
        if not cands:
            stop = "the agent has nothing more to propose"
            break
        refused, hit, best = [], False, None
        for edits in cands:
            attempts += 1
            rec = {"event": "attempt", "iteration": it, "edits": edits}
            other = sorted({str(e.get("op")).upper() for e in edits} - set(GEOMETRIC))
            if other:
                why = f"not an L1 edit: {', '.join(other)} (names, port styles and bodies are the L2 stage's)"
                refused.append({"edits": edits, "why": why})
                write({**rec, "decision": why})
                continue
            res = apply(edits, n, cur, s)
            rejected = [why for _, why in res.rejected]
            if not res.applied:
                refused.append({"edits": edits, "why": "no edit applied: " + "; ".join(rejected)})
                write({**rec, "rejected": rejected, "decision": "no edit applied"})
                continue
            cand = env.route(n, res.layout)
            d, cst = l1_gate(n, s, env, cand, st, start, cfg, score_fn, faults_fn, grid)
            write({**rec, "rejected": rejected, "decision": d.reason,
                   **({"metrics": cst.metrics, "score": cst.score, "faults": cst.faults} if cst else {})})
            if d.accepted:
                key = ((objective_score(cst.metrics, cst.rules, start.metrics, cfg.weights),)
                       if cfg.objective == "score" else (cst.verify.shorts if cfg.shorts_first else 0,
                                                         problems(cst.metrics), soft_cost(cst.metrics, start.metrics)))
                if best is None or key < best[0]:
                    best = (key, cand, cst, res.applied)
                if cfg.pick == "first":
                    break
                continue
            refused.append({"edits": edits, "why": d.reason + (f" (skipped: {'; '.join(rejected)})" if rejected else "")})
        if best is not None:
            _, cur, st, applied = best
            hit = True
            accepted += [edit_to_dict(e) for e in applied]
            write({"event": "chosen", "iteration": it, "edits": [edit_to_dict(e) for e in applied],
                   "problems": problems(st.metrics)})
        write({"event": "iteration", "iteration": it, "accepted": hit, "problems": problems(st.metrics),
               "open": len(recs)})
        stale = 0 if hit else stale + 1
        if cfg.patience is not None and stale >= cfg.patience:
            stop = f"no accepted edit for {cfg.patience} iteration{'s' if cfg.patience > 1 else ''}"
            break
    left = recommendations(n, cur, s, st.verify, cfg, recommend_fn)
    if not left and not stop.startswith("targets"):
        stop = "targets met: no Level 1 problem left"
    write({"event": "stop", "reason": stop, "score": st.score, "faults": st.faults, "metrics": st.metrics,
           "accepted": accepted})
    if log:
        log.close()
    return L1Result(cur, st, start, accepted, it, stop, attempts, left)
