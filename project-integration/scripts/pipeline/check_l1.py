"""
The pipeline from the SPICE netlist, code only, on the 20-circuit prototyping set (default) or on all
189 dataset circuits: parse -> structure ->
initial placement (baseline B1) -> L1 stage with the code-only agent -> L2 stage with the code-only
critic and refiner (B3). For reference, the gallery drawings of the same circuits are routed and
measured by the same stand-in router (they are AI redraws, not ground truth).

Usage (from the project root):
    python scripts/pipeline/check_l1.py [--ids ag-142 ag-364 ...] [--no-l2]   # proto20, ~2 min (default)
    python scripts/pipeline/check_l1.py --subset NAME             # another subset of datasets/subsets/
    python scripts/pipeline/check_l1.py --all                     # all 189 circuits, ~30 min: only when asked
    python scripts/pipeline/check_l1.py --render-only [--force]   # draw the review cases of the report not drawn yet
A subset run writes results/l1_check_NAME.json and results/runs/l1_check_NAME/, every circuit of the subset
drawn, with its structure.json (subsets: datasets/subsets/, built by scripts/datasets/make_subset.py); --all writes
results/l1_check.json and
pictures of the review cases under results/runs/l1_check/. Our renderer, our own layouts; the gallery
drawings are only measured, never re-rendered. No model calls.

Review cases of the --all run (fixed rules, so a rerun picks the same ones):
  review         the REVIEW circuits whose weighted problems the L1 stage reduced most
  review_simple  among circuits of at most SIMPLE_DEVICES devices: the SIMPLE it reduced most, then
                 the SIMPLE_CLEAN it cleaned up completely (largest drop first)
With --subset, review is every circuit of the subset, in its order (easy to hard).
The pipeline is deterministic, so --render-only reruns just those circuits (only those not drawn
yet, unless --force), checks that their numbers match the report, and draws them.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval import subsets  # noqa: E402
from agents.eval.gallery_adapter import load_gallery  # noqa: E402
from agents.graph import write_structure  # noqa: E402
from agents.l1.loop import L1Config, problems  # noqa: E402
from agents.l1.rule_agent import RuleL1Agent  # noqa: E402
from agents.loop.evaluate import heuristics  # noqa: E402
from agents.loop.mocks import HARD, SOFT, MockEnv  # noqa: E402
from agents.loop.rule_agents import RuleCritic, RuleRefiner  # noqa: E402
from agents.pipeline import run_pipeline  # noqa: E402
from agents.rubric.checks import score_all  # noqa: E402
from agents.rubric.l2_rules import l2_score_all  # noqa: E402
from agents.rubric.structural import faults  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

REVIEW = 8
OBJECTIVE = ["problems"]     # L1's objective: problems (default) | score (the proposal's score)
OLD = [False]                # --old-settings: L1 as before 2026-12-02 evening (no hints, no shorts first, no crowding)
OLD_SETTINGS = {"hints": False, "shorts_first": False, "crowding": False}
DEFAULT_SUBSET = "proto20"     # prototyping runs on 20 circuits (Alessio, 2026-12-01); --all for 189
SIMPLE_DEVICES, SIMPLE, SIMPLE_CLEAN = 8, 5, 3


def paths(subset: str | None) -> tuple[Path, Path]:
    """(report, picture folder) of the full run or of a subset run."""
    tag = (f"_{subset}" if subset else "") + ("_score" if OBJECTIVE[0] == "score" else "") + ("_old" if OLD[0] else "")
    return ROOT / "results" / f"l1_check{tag}.json", ROOT / "results" / "runs" / f"l1_check{tag}"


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


def drop(r: dict) -> float:
    return r["placed"]["problems"] - r["l1"]["problems"]


def choose_review(rows: list[dict], subset: str | None = None) -> tuple[list[str], list[str]]:
    if subset:
        return [r["circuit"] for r in rows], []
    review = sorted(rows, key=lambda r: (-drop(r), r["circuit"]))[:REVIEW]
    small = [r for r in rows if r["devices"] <= SIMPLE_DEVICES and drop(r) > 0]
    most = sorted(small, key=lambda r: (-drop(r), r["devices"], r["circuit"]))[:SIMPLE]
    clean = sorted((r for r in small if r["l1"]["problems"] == 0 and r not in most),
                   key=lambda r: (-drop(r), r["devices"], r["circuit"]))[:SIMPLE_CLEAN]
    return [r["circuit"] for r in review], [r["circuit"] for r in most + clean]


def ordered(subset: str | None) -> list[tuple[Path, dict]]:
    """The circuits to run: the whole dataset, or the subset's circuits in the subset's order."""
    found = subsets.circuits(subset)
    if not subset:
        return found
    rank = {cid: k for k, cid in enumerate(subsets.ids(subset))}
    return sorted(found, key=lambda ir: rank[ir[1]["id"]])


def run_one(env, index: Path, rec: dict, no_l2: bool):
    t1 = time.time()
    n = read_spice(index.parent / rec["spice"])
    r = run_pipeline(n, env, RuleL1Agent(), None if no_l2 else (RuleCritic(), RuleRefiner()),
                     l1_cfg=L1Config(objective=OBJECTIVE[0], **(OLD_SETTINGS if OLD[0] else {})))
    s = r.structure
    gn, gl, _ = load_gallery(ROOT / "datasets" / rec["gallery_entry"])
    row = {"circuit": rec["id"], "name": rec["name"], "set": index.parent.name, "devices": len(n.devices),
           "tier": rec["tier"], "placed": measure(env, n, r.placed, s), "l1": measure(env, n, r.l1.layout, s),
           "l1_accepted": len(r.l1.accepted), "l1_attempts": r.l1.attempts, "l1_stop": r.l1.stop,
           "gallery": measure(env, gn, env.route(gn, gl), analyze(gn))}
    if r.l2 is not None:
        row |= {"l2": measure(env, n, r.l2.layout, s), "l2_accepted": len(r.l2.accepted), "l2_stop": r.l2.stop}
    row["seconds"] = round(time.time() - t1, 1)
    return row, n, r


def draw(env, pics: Path, cid: str, n, r) -> None:
    pics.mkdir(parents=True, exist_ok=True)
    write_structure(r.structure, pics / f"{cid}_structure.json")      # stage 2's output, as a file
    env.render(n, r.placed, str(pics / f"{cid}_placed.png"))
    env.render(n, r.l1.layout, str(pics / f"{cid}_l1.png"))
    if r.l2 is not None:
        env.render(n, r.l2.layout, str(pics / f"{cid}_l2.png"))


def render_only(env, subset: str | None = None, force: bool = False) -> None:
    out, pics = paths(subset)
    report = json.loads(out.read_text(encoding="utf-8"))
    old = {r["circuit"]: r for r in report["per_circuit"]}
    review, simple = choose_review(report["per_circuit"], subset)
    want = set(review) | set(simple)
    for index, rec in ordered(subset):
        if rec["id"] not in want:
            continue
        old[rec["id"]]["name"] = rec["name"]
        stages = ("placed", "l1") + (("l2",) if "l2" in old[rec["id"]] else ())
        if not force and all((pics / f"{rec['id']}_{k}.png").exists() for k in stages):
            continue                                       # already drawn
        row, n, r = run_one(env, index, rec, "l2" not in old[rec["id"]])
        for st in ("placed", "l1", "l2"):
            if st in row:
                assert row[st]["problems"] == old[rec["id"]][st]["problems"], (rec["id"], st)
        draw(env, pics, rec["id"], n, r)
        print(f"{rec['id']:8s} redrawn, same numbers as the report ({row['seconds']} s)", flush=True)
    keepers = {f"{c}_{k}.png" for c in want for k in ("placed", "l1", "l2")}
    for f in pics.glob("*.png"):
        if f.name not in keepers:
            f.unlink()
    report["review"], report["review_simple"] = review, simple
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--subset", default=DEFAULT_SUBSET,
                    help=f"run a named subset ({', '.join(subsets.names()) or 'none yet'}; default {DEFAULT_SUBSET})")
    ap.add_argument("--all", action="store_true", help="all 189 circuits (~30 min) instead of a subset")
    ap.add_argument("--no-l2", action="store_true")
    ap.add_argument("--objective", choices=("problems", "score"), default="problems",
                    help="L1's objective; score writes ..._score.json and its own pictures")
    ap.add_argument("--old-settings", action="store_true",
                    help="L1 without stage 4's hints, stage 6's shorts first and crowding; writes ..._old.json")
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--force", action="store_true", help="with --render-only: redraw pictures that already exist")
    args = ap.parse_args()
    if args.all:
        args.subset = None
    OBJECTIVE[0] = args.objective
    OLD[0] = args.old_settings
    env = MockEnv()
    if args.render_only:
        render_only(env, args.subset, args.force)
        return
    out, pics = paths(args.subset)
    rows, keep = [], {}
    t0 = time.time()
    for index, rec in ordered(args.subset):
        if args.ids and rec["id"] not in args.ids:
            continue
        row, n, r = run_one(env, index, rec, args.no_l2)
        rows.append(row)
        keep[rec["id"]] = (n, r)
        print(f"{rec['id']:8s} {len(n.devices):3d} dev  problems {row['placed']['problems']:5g} -> "
              f"{row['l1']['problems']:5g}" + (f" -> {row['l2']['problems']:5g}" if 'l2' in row else "") +
              f"  rubric {row['placed']['rubric']:.3f} -> {row['l1']['rubric']:.3f}" +
              (f" -> {row['l2']['rubric']:.3f}" if 'l2' in row else "") + f"  {row['seconds']} s", flush=True)

    stages = ["gallery", "placed", "l1"] + ([] if args.no_l2 else ["l2"])
    totals = {}
    for st in stages:
        c = Counter()
        for row in rows:
            for k in HARD + SOFT:
                c[k] += row[st]["metrics"][k]
            c["SYM"] += row[st]["faults"]["SYM"]
            c["GRP"] += row[st]["faults"]["GRP"]
        totals[st] = {"metrics": {k: round(v) for k, v in c.items()},
                      "problems": sum(row[st]["problems"] for row in rows),
                      "circuits_without_problems": sum(row[st]["problems"] == 0 for row in rows),
                      "rubric_mean": round(sum(row[st]["rubric"] or 0 for row in rows) / len(rows), 4),
                      "l2_rubric_mean": round(sum(row[st]["l2_rubric"] or 0 for row in rows) / len(rows), 4),
                      "verify_ok": sum(row[st]["verify"] for row in rows)}
    checks = {"l1_structure_not_worse": sum(all(r["l1"]["faults"][k] <= r["placed"]["faults"][k] for k in ("SYM", "GRP")) for r in rows),
              "l1_problems_not_more": sum(r["l1"]["problems"] <= r["placed"]["problems"] for r in rows),
              "l1_improved": sum(r["l1"]["problems"] < r["placed"]["problems"] for r in rows)}
    if not args.no_l2:
        checks["l2_level1_not_worse"] = sum(all(r["l2"]["metrics"][k] <= r["l1"]["metrics"][k] for k in HARD) for r in rows)
        checks["l2_rubric_not_lower"] = sum((r["l2"]["rubric"] or 0) >= (r["l1"]["rubric"] or 0) - 1e-9 for r in rows)
        # the same on the score the L2 gate uses (L2 rules; differs from `rubric` once L2 overrides a check)
        checks["l2_l2rubric_not_lower"] = sum((r["l2"]["l2_rubric"] or 0) >= (r["l1"]["l2_rubric"] or 0) - 1e-9 for r in rows)

    review, simple = choose_review(rows, args.subset)
    if not args.ids:
        pics.mkdir(parents=True, exist_ok=True)
        for old in pics.glob("*.png"):
            old.unlink()
    for cid in dict.fromkeys(review + simple):
        draw(env, pics, cid, *keep[cid])
    report = {"circuits": len(rows), "subset": args.subset, "objective": args.objective, "seconds": round(time.time() - t0),
              "router": env.router, "text": env.text, "totals": totals, "checks": checks,
              "review": review, "review_simple": simple, "per_circuit": rows}
    if not args.ids:
        out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("circuits", "subset", "seconds", "totals", "checks")}, indent=1))


if __name__ == "__main__":
    main()
