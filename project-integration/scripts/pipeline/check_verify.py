"""
Stage 6 check on a subset (default proto20): every circuit placed and routed, then verified two ways,
the read-back (union-find, located mismatches) and the typed, pin-aware graph match (VF2), which
must agree. Also each circuit's netlist with every name changed, which only the graph match can
recognise, and with one MOS's drain and source swapped, which it must refuse.

    python scripts/pipeline/check_verify.py [--subset NAME | --all]
Writes results/verify_check_<subset>.json. No model calls.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval import subsets  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402
from agents.verify import typed_match, verify  # noqa: E402


def renamed(n):
    nets = sorted({x for d in n.devices for x in d.pins.values()})
    rn = {x: f"n{k}" for k, x in enumerate(nets)}
    m = copy.deepcopy(n)
    m.supply_nets = [rn.get(x, x) for x in n.supply_nets]
    m.ground_nets = [rn.get(x, x) for x in n.ground_nets]
    for k, d in enumerate(m.devices):
        d.id = f"X{k}"
        d.pins = {p: rn[x] for p, x in d.pins.items()}
    return m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="proto20")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    name = "all" if a.all else a.subset
    env, rows = MockEnv(), []
    for index, rec in subsets.circuits(None if a.all else a.subset):
        n = read_spice(index.parent / "spice" / f"{rec['id']}.sp")
        lay = env.route(n, place(n, analyze(n)))
        t0 = time.time()
        v = verify(n, lay)
        dt = time.time() - t0
        t1 = time.time()
        rn = typed_match(n, renamed(n))
        dt_rn = time.time() - t1
        swap = renamed(n)
        mos = [d for d in swap.devices if d.type.value in ("nmos", "pmos") and d.pins["D"] != d.pins["S"]]
        swapped = None
        if mos:
            mos[0].pins["D"], mos[0].pins["S"] = mos[0].pins["S"], mos[0].pins["D"]
            swapped = typed_match(n, swap).same
        rows.append({"circuit": rec["id"], "devices": len(n.devices), "ok": v.ok, "exact": v.exact,
                     "shorts": v.shorts, "agree": v.match.same == (not v.mismatches), "reason": v.match.reason,
                     "feedback": v.feedback, "seconds": round(dt, 3), "renamed_matches": rn.same,
                     "renamed_seconds": round(dt_rn, 3), "swap_refused": None if swapped is None else not swapped})
        r = rows[-1]
        print(f"{r['circuit']:9} {r['devices']:3} exact={r['exact']!s:5} shorts={r['shorts']} agree={r['agree']} "
              f"renamed={r['renamed_matches']} swap_refused={r['swap_refused']} {r['seconds']:.3f}s/{r['renamed_seconds']:.3f}s")
    tot = {"circuits": len(rows), "exact": sum(r["exact"] for r in rows), "ok": sum(r["ok"] for r in rows),
           "agree": sum(r["agree"] for r in rows), "renamed_matches": sum(r["renamed_matches"] for r in rows),
           "swap_refused": sum(bool(r["swap_refused"]) for r in rows),
           "swap_cases": sum(r["swap_refused"] is not None for r in rows),
           "max_seconds": max(r["seconds"] for r in rows), "max_renamed_seconds": max(r["renamed_seconds"] for r in rows)}
    out = ROOT / "results" / f"verify_check_{name}.json"
    out.write_text(json.dumps({"totals": tot, "per_circuit": rows}, indent=1), encoding="utf-8")
    print(tot)
    print(out)


if __name__ == "__main__":
    main()
