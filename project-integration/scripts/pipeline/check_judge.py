"""Known-answer calibration of the pairwise judge before the formal delivery uses it
(docs/L2_RULES_DISCUSSION_CN.md 10.9, decision D3).

For each break in agents/eval/perturb.py (Level 2's targets: R14 with clocks filled), `--per-rule`
development circuits whose original passes the rule's check and whose broken copy fails it
(agents/eval/judge_calibration.py). Both copies are routed and drawn by the formal renderer, the
pictures the delivery's judge sees (agents/formal_support.model_image); a pair the formal renderer
cannot draw is skipped before the judge is asked and listed as unrenderable. Plus `--controls` pairs of
the same picture twice, where the right answer is no difference. Only development circuits
(default: proto20); the prompt guard refuses test ids.

    python scripts/pipeline/check_judge.py --out results/runs/judge_calibration_2026-12-07
    python scripts/pipeline/check_judge.py --out ... --offline     # replay the cache, no model calls

Writes records.jsonl, summary.json and the pictures under --out. The judge is wired into delivery
only if `passes(summary)` holds (thresholds in agents/eval/judge_calibration.py).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))

from agents.eval import subsets  # noqa: E402
from agents.eval.judge_calibration import JUDGE_BREAKS, known_answer_pairs, names_rule, passes, summarize  # noqa: E402
from agents.formal_support import ModelUnavailable, model_image  # noqa: E402
from agents.judge.pairwise import PairwiseJudge  # noqa: E402
from agents.llm.claude_cli import ClaudeCLI  # noqa: E402
from agents.ye_render import SchemdrawEnv  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--subset", default="proto20")
    ap.add_argument("--per-rule", type=int, default=2)
    ap.add_argument("--controls", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--offline", action="store_true", help="only replay cached answers")
    ap.add_argument("--model-timeout", type=int, default=120)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    env = SchemdrawEnv(formal_svg=True)
    pairs = known_answer_pairs(per_rule=a.per_rule, seed=a.seed, ids=subsets.ids(a.subset), env=env)
    judge = PairwiseJudge(llm=ClaudeCLI(offline=a.offline, timeout_s=a.model_timeout))
    pics = a.out / "pictures"
    pics.mkdir(exist_ok=True)
    records = []
    for k, p in enumerate(pairs):
        n, s = p["netlist"], p["structure"]
        stem = f"{k:02d}_{p['circuit']}_{p['rule']}"
        rec = {"kind": "known_answer", "circuit": p["circuit"], "rule": p["rule"]}
        try:
            a_png = model_image(env, n, p["original"], pics, f"{stem}_original")
            b_png = model_image(env, n, p["broken"], pics, f"{stem}_broken")
        except ModelUnavailable as exc:   # the formal renderer cannot draw this pair: not a judge answer
            rec.update(kind="unrenderable", skipped=str(exc))
            records.append(rec)
            print(stem, "skipped:", rec["skipped"], flush=True)
            continue
        except Exception as exc:          # noqa: BLE001  anything else is a script error (fails the run)
            rec["error"] = f"{type(exc).__name__}: {exc}"
            records.append(rec)
            continue
        try:
            v = judge.compare_pictures(n, s, a_png, b_png)
            rec.update(v.summary(), answers=v.answers, names_rule=names_rule(p["rule"], v.answers))
        except Exception as exc:          # noqa: BLE001  one failed pair is recorded, not fatal
            rec["error"] = f"{type(exc).__name__}: {exc}"
        records.append(rec)
        print(stem, rec.get("winner"), rec.get("votes"), rec.get("error", ""), flush=True)
    for k, p in enumerate(pairs[:a.controls]):
        n, s = p["netlist"], p["structure"]
        stem = f"control{k}_{p['circuit']}"
        rec = {"kind": "control", "circuit": p["circuit"], "rule": None}
        try:
            one = model_image(env, n, p["original"], pics, f"{stem}_a")
            two = pics / f"{stem}_b.png"
            shutil.copyfile(one, two)
            v = judge.compare_pictures(n, s, one, two)
            rec.update(v.summary(), answers=v.answers)
        except Exception as exc:          # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {exc}"
        records.append(rec)
        print(stem, rec.get("votes"), rec.get("error", ""), flush=True)
    with open(a.out / "records.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, default=str) + "\n")
    summary = summarize(records)
    summary.update(scored=f"{summary['known_answer']['pairs']} of {len(pairs)} pairs",
                   unrenderable=[f"{r['circuit']} {r['rule']}" for r in records if r["kind"] == "unrenderable"],
                   subset=a.subset, per_rule_requested=a.per_rule, rules=JUDGE_BREAKS, calls=dict(judge.llm.stats),
                   passes=passes(summary))
    (a.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("known_answer", "controls", "position", "errors", "passes", "calls")},
                     indent=2))
    return 0 if summary["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
