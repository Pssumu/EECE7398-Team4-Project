"""
Compare the two L2 experiments (docs/L2_AUTO_RULES.md) on the same circuits:

  baseline   the hand-made L2 rules alone (the default; TEAM4_L2_AUTO_RULES unset)
  auto       the baseline plus a learned rule file (TEAM4_L2_AUTO_RULES=<file>)

    python scripts/pipeline/compare_l2_experiments.py --out OUT --ids <x.sp ...> [--auto-rules FILE] [--mode rule]
    python scripts/pipeline/compare_l2_experiments.py --out OUT --skip-run      # rescore OUT/baseline, OUT/auto

Both groups are delivered by final_eval.py run with this project's code, then scored by final_eval.py
score twice with the same structure analysis: once with the baseline rules (comparable with every
earlier baseline result) and once with the baseline + the learned rules. Each score says which rules
it used. Output: OUT/report_baseline_rules.json, OUT/report_with_learned_rules.json and
OUT/comparison.json (summary per group and scoring, plus the circuits whose results differ).
Never on the test set: --ids takes development or rule-pool SPICE files (the test set needs a freeze,
see final_eval.py).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
FINAL_EVAL = PROJECT / "scripts" / "pipeline" / "final_eval.py"
SUMMARY = ("delivered", "ordinary", "label_recovery", "l2_rubric_mean", "rubric_mean", "SYM", "GRP")


def _py(args: list[str], auto: str | None = None) -> None:
    env = {k: v for k, v in os.environ.items() if k != "TEAM4_L2_AUTO_RULES"}
    env["PYTHONHASHSEED"] = "0"
    if auto is not None:
        env["TEAM4_L2_AUTO_RULES"] = auto
    subprocess.run([sys.executable, str(FINAL_EVAL), *args], cwd=PROJECT, env=env, check=True)


def compare(out: Path, ids: list[str], auto_rules: Path, mode: str, jobs: int, skip_run: bool) -> dict:
    base, auto = out / "baseline", out / "auto"
    if not skip_run:
        if not ids:
            raise SystemExit("--ids: the SPICE files to deliver (development or rule-pool circuits)")
        common = ["--code", str(PROJECT), "--mode", mode, "--jobs", str(jobs), "--ids", *ids]
        _py(["run", "--out", str(base), *common])
        _py(["run", "--out", str(auto), "--auto-rules", str(auto_rules), *common])
    rb, rl = out / "report_baseline_rules.json", out / "report_with_learned_rules.json"
    _py(["score", str(base), str(auto), "--report", str(rb)])
    _py(["score", str(base), str(auto), "--report", str(rl), "--auto-rules", str(auto_rules)])
    result: dict = {"auto_rules": str(auto_rules), "mode": mode, "scores": {}, "differs": {}}
    for label, path in (("baseline_rules", rb), ("baseline_plus_learned_rules", rl)):
        rep = json.loads(path.read_text(encoding="utf-8"))
        result["scores"][label] = {g: {k: rep[g][k] for k in SUMMARY} for g in ("baseline", "auto")}
        rows = {g: {r["id"]: r for r in rep[g]["rows"]} for g in ("baseline", "auto")}
        result["differs"][label] = [
            {"id": c, **{g: {k: rows[g][c].get(k) for k in ("delivered_from", "l2_rubric", "faults")}
                        for g in ("baseline", "auto")}}
            for c in sorted(rows["baseline"]) if c in rows["auto"]
            and any(rows["baseline"][c].get(k) != rows["auto"][c].get(k) for k in ("delivered_from", "l2_rubric", "faults"))]
    (out / "comparison.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for label, groups in result["scores"].items():
        print(f"scored with {label}:")
        for g, v in groups.items():
            print(f"  {g:9s}", " ".join(f"{k}={v[k]}" for k in SUMMARY))
        print(f"  circuits that differ: {len(result['differs'][label])}")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--ids", nargs="*", default=[], help="SPICE files (development or rule-pool circuits)")
    ap.add_argument("--auto-rules", type=Path, default=PROJECT / "agents" / "rubric" / "l2_auto_rules.yaml")
    ap.add_argument("--mode", choices=("rule", "model"), default="rule")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--skip-run", action="store_true", help="only rescore OUT/baseline and OUT/auto")
    a = ap.parse_args(argv)
    compare(a.out.resolve(), a.ids, a.auto_rules.resolve(), a.mode, a.jobs, a.skip_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
