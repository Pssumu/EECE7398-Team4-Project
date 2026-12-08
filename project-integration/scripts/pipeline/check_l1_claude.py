"""
L1 with Claude as the agent (agents/l1/claude_agent.py) on the 20-circuit set, against the code-only
agent's run (results/l1_check_proto20.json, which must exist: python scripts/pipeline/check_l1.py).

    python scripts/pipeline/check_l1_claude.py                  # all 20, 4 sessions at a time
    python scripts/pipeline/check_l1_claude.py --ids ag-749     # some circuits
    python scripts/pipeline/check_l1_claude.py --offline        # cached sessions only (no Claude calls)

Writes results/l1_claude_proto20.json and results/runs/l1_claude_proto20/ (each circuit's session with every
tool call, the pictures Claude asked for, and the final picture <id>_claude.png). One Claude session
per circuit on the user's own account; finished sessions are cached and replayed for free.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

from agents.eval import subsets  # noqa: E402
from agents.l1.claude_agent import ClaudeL1  # noqa: E402
from agents.l1.loop import grid_kept, grid_of, problems  # noqa: E402
from agents.l1.workbench import replay  # noqa: E402
from agents.loop.evaluate import heuristics  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.checks import score_all  # noqa: E402
from agents.rubric.l2_rules import l2_score_all  # noqa: E402
from agents.rubric.structural import faults  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

OUT = ROOT / "results" / "l1_claude_proto20.json"
PICS = ROOT / "results" / "runs" / "l1_claude_proto20"
CODE_ONLY = ROOT / "results" / "l1_check_proto20.json"


def measure(env, n, layout, s) -> dict:
    m = env.metrics(n, layout)
    return {"metrics": m, "problems": problems(m), "rubric": score_all(n, layout, s)[1],
            "l2_rubric": l2_score_all(n, layout, s)[1],
            "faults": faults(n, layout, s), "verify": (v := env.verify(n, layout)).ok,
            "shorts": v.shorts, "netlist_matches": not v.mismatches,
            "mismatches": [x.text() for x in v.mismatches],
            "exact": v.exact,                                      # stage 6: typed, pin-aware graph match
            "evaluation": evaluation(n, layout, s)}                # stage 4: the IC/PCB heuristics


def evaluation(n, layout, s) -> dict:
    """Stage 4's measures (agents/loop/evaluate.py) and how many hints of each kind it gives."""
    m, recs = heuristics(n, layout, s)
    return {**m, "hints": dict(Counter(c.rule.split(".", 1)[1] for c in recs))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--max-tries", type=int, default=60)
    args = ap.parse_args()
    agent = ClaudeL1(effort=args.effort, max_tries=args.max_tries, offline=args.offline)
    code = {r["circuit"]: r for r in json.loads(CODE_ONLY.read_text(encoding="utf-8"))["per_circuit"]}
    recs = [(i, r) for i, r in subsets.circuits("proto20") if not args.ids or r["id"] in args.ids]
    tiers = {c: t for t, ids in subsets.load("proto20")["tiers"].items() for c in ids} \
        if "tiers" in subsets.load("proto20") else {}
    PICS.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    sessions, errors = {}, {}
    env = MockEnv()
    starts = {}
    for i, r in recs:                                   # the placement each session starts from
        n = read_spice(i.parent / r["spice"])
        s = analyze(n)
        starts[r["id"]] = env.metrics(n, env.route(n, place(n, s)))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futs = {pool.submit(agent.run, r["id"], i.parent / r["spice"], PICS, starts[r["id"]]): r["id"] for i, r in recs}
        for f in as_completed(futs):
            cid = futs[f]
            try:
                sessions[cid] = f.result()
                m = sessions[cid]["meta"]
                print(f"{cid:8s} {'cached' if sessions[cid]['cached'] else 'live'}  {len(sessions[cid]['chain'])} kept, "
                      f"turns {m.get('turns')}, {m.get('wall_s')} s, ~${m.get('cost_estimate_usd')}", flush=True)
            except Exception as err:
                errors[cid] = str(err)
                print(f"{cid:8s} ERROR {err}", flush=True)
    env = MockEnv()
    old = json.loads(OUT.read_text(encoding="utf-8"))["per_circuit"] if OUT.exists() else []
    rows = {r["circuit"]: r for r in old}
    for index, rec in recs:
        cid = rec["id"]
        if cid not in sessions:
            continue
        n = read_spice(index.parent / rec["spice"])
        s = analyze(n)
        placed = place(n, s)
        start = env.route(n, placed)
        final = replay(n, placed, s, env, sessions[cid]["chain"])
        env.render(n, final, str(PICS / f"{cid}_claude.png"))
        sess = json.loads((PICS / f"{cid}_session.json").read_text(encoding="utf-8"))
        calls = {}
        for e in sess["events"]:
            calls[e["tool"]] = calls.get(e["tool"], 0) + 1
        row = {"circuit": cid, "name": rec["name"], "devices": len(n.devices),
               "tier": code.get(cid, {}).get("tier") or tiers.get(cid),
               "placed": measure(env, n, start, s), "claude": measure(env, n, final, s),
               "code_only_l1": {k: code[cid]["l1"][k] for k in ("problems", "rubric", "faults")} if cid in code else None,
               "grid_kept": grid_kept(n, final, grid_of(n, start)) is None,
               "kept_steps": len(sessions[cid]["chain"]), "calls": calls, "finished": sessions[cid]["finished"],
               "replay_matches": abs(problems(env.metrics(n, final)) - sess["current"]["problems"]) < 1e-9,
               "meta": sessions[cid]["meta"], "cached": sessions[cid]["cached"]}
        rows[cid] = row
    order = [r["id"] for _, r in subsets.circuits("proto20")]
    per = [rows[c] for c in order if c in rows]
    totals = {"circuits": len(per),
              "placed": sum(r["placed"]["problems"] for r in per),
              "claude": sum(r["claude"]["problems"] for r in per),
              "code_only_l1": sum(r["code_only_l1"]["problems"] for r in per if r["code_only_l1"]),
              "claude_clean": sum(r["claude"]["problems"] == 0 for r in per),
              "rubric_claude": round(sum(r["claude"]["rubric"] or 0 for r in per) / max(len(per), 1), 4),
              "rubric_code_only": round(sum((r["code_only_l1"] or {}).get("rubric") or 0 for r in per) / max(len(per), 1), 4),
              "grid_kept": sum(r["grid_kept"] for r in per),
              "verify_ok": sum(r["claude"]["verify"] for r in per),
              "cost_estimate_usd": round(sum(r["meta"].get("cost_estimate_usd") or 0 for r in per), 2)}
    OUT.write_text(json.dumps({"about": "L1 with Claude as the agent vs the code-only agent, proto20",
                               "seconds": round(time.time() - t0), "totals": totals, "errors": errors,
                               "per_circuit": per}, indent=1, default=str), encoding="utf-8")
    print(json.dumps(totals, indent=1))
    if errors:
        print("errors:", json.dumps(errors, indent=1))


if __name__ == "__main__":
    main()
