"""
The run-to-run spread of Claude as the L1 agent (ISSUES_CN I-10). The same input gives different results each
run (sampling; L1 keeps edits greedily, so the first choices decide the end), so one run is not a result:
report the mean and the range over several runs of the same setting, and the best of N per circuit.

    python scripts/reports/l1_claude_spread.py [RESULT.json ...] [--out FILE]

Each RESULT.json is one run's output of scripts/pipeline/check_l1_claude.py (l1_claude_proto20.json). With no
arguments it reads the three proto20 runs of 2026-12-04. Prints a table and writes the numbers as JSON
(default results/l1_claude_spread.json). No model calls.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = [ROOT / "results" / "l1_claude_proto20.json",
        ROOT / "results" / "runs" / "repro_2026-12-04_l1_claude_proto20" / "l1_claude_proto20.json",
        ROOT / "results" / "runs" / "repro_2026-12-04_l1_claude_proto20_run2" / "l1_claude_proto20.json"]


def spread(values: list[float]) -> dict:
    return {"runs": values, "mean": round(st.mean(values), 3), "min": min(values), "max": max(values),
            "sd": round(st.stdev(values), 3) if len(values) > 1 else 0.0}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="*", type=Path, help="check_l1_claude.py result files (default: the 3 proto20 runs)")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "l1_claude_spread.json")
    a = ap.parse_args(argv)
    paths = [p.resolve() for p in a.runs] or RUNS
    if len(paths) < 2:
        ap.error("give at least two runs of the same setting")
    runs = [{r["circuit"]: r for r in json.loads(p.read_text(encoding="utf-8"))["per_circuit"]} for p in paths]
    circuits = [c for c in runs[0] if all(c in r for r in runs[1:])]
    rows = []
    for c in circuits:
        first = runs[0][c]
        rows.append({"circuit": c, "tier": first.get("tier"), "placed": first["placed"]["problems"],
                     "code_only_l1": first["code_only_l1"]["problems"],
                     "claude_problems": spread([r[c]["claude"]["problems"] for r in runs]),
                     "claude_rubric": spread([round(r[c]["claude"]["rubric"], 4) for r in runs])})
    totals = [sum(r[c]["claude"]["problems"] for c in circuits) for r in runs]
    best_of_n = sum(row["claude_problems"]["min"] for row in rows)
    report = {"about": "Claude L1 on the same circuits, run several times: problems (Level 1 hard counts) per run, "
                       "mean, range and standard deviation; best_of_n keeps each circuit's best run.",
              "runs": [str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p) for p in paths],
              "circuits": len(circuits),
              "totals": {"placed": sum(row["placed"] for row in rows),
                         "code_only_l1": sum(row["code_only_l1"] for row in rows),
                         "claude": spread(totals), "claude_best_of_n": best_of_n},
              "per_circuit": rows}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"{'circuit':9s} {'tier':7s} {'placed':>6s} {'code':>5s}  claude per run        mean   range")
    for row in rows:
        p = row["claude_problems"]
        if p["max"] == 0 and row["placed"] == 0:
            continue
        print(f"{row['circuit']:9s} {row['tier'] or '':7s} {row['placed']:6.0f} {row['code_only_l1']:5.0f}  "
              f"{' / '.join(f'{v:.0f}' for v in p['runs']):20s} {p['mean']:5.1f}   {p['min']:.0f}-{p['max']:.0f}")
    t = report["totals"]
    print(f"\n{len(paths)} runs, {len(circuits)} circuits. Problems: placed {t['placed']:.0f}, code-only L1 "
          f"{t['code_only_l1']:.0f}, Claude {t['claude']['mean']:.1f} (range {t['claude']['min']:.0f}-"
          f"{t['claude']['max']:.0f}, sd {t['claude']['sd']:.1f}), Claude best of {len(paths)} {best_of_n:.0f}")
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
