"""
A/B of the code-only L1 agent's settings on a subset (default proto20): the same placement, router and
gate, only the L1Config switches differ (agents/l1/loop.py):

    old        hints=False, shorts_first=False     the settings before 2026-12-02 evening
    hints      hints + shorts first                stage 4's hints, stage 6's shorts leading
    crowd      + crowding in the tie-break         congested tiles and detour ratio
    crowd_lim  + congested tiles never above the start's

    python scripts/pipeline/ab_l1_variants.py [--subset NAME] [--variants old hints ...]
Writes results/l1_variants_<subset>.json. 4 processes; no model calls.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

VARIANTS = {
    "old": {"hints": False, "shorts_first": False},
    "hints": {"hints": True, "shorts_first": True},
    "crowd": {"hints": True, "shorts_first": True, "crowding": True},
    "crowd_lim": {"hints": True, "shorts_first": True, "crowding": True, "crowding_limit": True},
}


def one(job):
    cid, sp, variant = job
    sys.path.insert(0, str(ROOT))
    from agents.l1.loop import L1Config, problems, run_l1
    from agents.l1.rule_agent import RuleL1Agent
    from agents.loop.evaluate import heuristics
    from agents.loop.mocks import MockEnv
    from agents.place import place
    from agents.rubric.structure_lite import analyze
    from agents.spice import read_spice
    n = read_spice(sp)
    s = analyze(n)
    env = MockEnv()
    lay = env.route(n, place(n, s))
    t0 = time.time()
    r = run_l1(n, lay, s, env, RuleL1Agent(), L1Config(**VARIANTS[variant]))
    m = env.metrics(n, r.layout)
    v = env.verify(n, r.layout)
    h = heuristics(n, r.layout, s)[0]
    m0 = env.metrics(n, lay)
    return {"circuit": cid, "variant": variant, "placed": problems(m0), "problems": problems(m),
            "crossings": m["crossings"], "length": m["wire_length"], "bends": m["bends"], "shorts": v.shorts,
            "exact": bool(v.exact), "rubric": r.state.score, "congested_tiles": h["congested_tiles"],
            "detour_ratio": h["detour_ratio"], "axis_offsets": h["axis_offsets"], "seconds": round(time.time() - t0, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="proto20")
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS))
    a = ap.parse_args()
    from agents.eval import subsets
    jobs = [(rec["id"], str(idx.parent / "spice" / f"{rec['id']}.sp"), v)
            for v in a.variants for idx, rec in subsets.circuits(a.subset)]
    with Pool(4) as p:
        rows = p.map(one, jobs, chunksize=1)
    totals = {}
    for v in a.variants:
        rs = [r for r in rows if r["variant"] == v]
        totals[v] = {"problems": sum(r["problems"] for r in rs), "clean": sum(r["problems"] == 0 for r in rs),
                     "crossings": sum(r["crossings"] for r in rs), "shorts": sum(r["shorts"] for r in rs),
                     "exact": sum(r["exact"] for r in rs), "congested_tiles": sum(r["congested_tiles"] for r in rs),
                     "detour_ratio_mean": round(sum(r["detour_ratio"] for r in rs) / len(rs), 3),
                     "length": sum(r["length"] for r in rs), "bends": sum(r["bends"] for r in rs),
                     "rubric": round(sum(r["rubric"] or 0 for r in rs) / len(rs), 4),
                     "seconds": round(sum(r["seconds"] for r in rs), 1)}
        print(v, totals[v], flush=True)
    out = ROOT / "results" / f"l1_variants_{a.subset}.json"
    out.write_text(json.dumps({"variants": VARIANTS, "totals": totals, "per_circuit": rows}, indent=1), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
