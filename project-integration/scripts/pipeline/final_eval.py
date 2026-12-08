"""Step 7 of the L2 rule learning: the final evaluation on the held-out test set
(docs/L2_RULES_DISCUSSION_CN.md 10.9, decisions D5, D8).

    python scripts/pipeline/final_eval.py freeze --name final-2026-12-07
    python scripts/pipeline/final_eval.py run --code DIR --mode rule|model [--judge] --out OUT [--jobs 4]
    python scripts/pipeline/final_eval.py score OUT [OUT ...] --report REPORT.json

freeze  records the rule files' hashes (agents/llm/split_guard.FROZEN_FILES) and the commit in
        datasets/subsets/final_eval_freeze.json. `run` of this project's code needs
        TEAM4_FINAL_EVAL=<name>: only then may a prompt name a test circuit, and only while the
        rule files are unchanged; each such prompt is logged.
run     delivers every test circuit with the code in DIR (this project, or a worktree of main as the
        baseline, D8): `deliver_schematic.py --recover-congestion` with --optimize (rule) or --model
        (model, plus --judge if asked), PYTHONHASHSEED=0. The SPICE files are written from the cached
        AnalogGenie netlists by this project's converter; a netlist it cannot convert is listed as
        not convertible. Results go to OUT/<id>/ and OUT/runs.jsonl.
        --auto-rules on|FILE runs the learned-rule experiment (TEAM4_L2_AUTO_RULES, docs/L2_AUTO_RULES.md);
        without it the runs are the L2 baseline.
score   scores every delivered layout with THIS project's structure analysis and L2 rubric, so the
        two code versions are measured the same way, and writes per-circuit rows and a summary
        (ordinary delivery = delivered without label recovery).
Nothing here prints netlists or figures; the test figures are compared separately (D6).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "scripts" / "datasets"))

SPLIT = PROJECT / "datasets" / "subsets" / "l2_rule_split.json"
NETLISTS = PROJECT / "datasets" / "sources" / "netlists"


def test_ids() -> list[str]:
    return [t["id"] for t in json.loads(SPLIT.read_text(encoding="utf-8"))["test"]]


def freeze(name: str) -> None:
    from agents.llm import split_guard
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT, capture_output=True, text=True).stdout.strip()
    from agents.rubric.l2_auto_rules import auto_rules_enabled, freeze_auto
    if auto_rules_enabled():      # learned-rule experiment: its own record file (docs/L2_AUTO_RULES.md)
        return freeze_auto(name, commit)
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *split_guard.FROZEN_FILES], cwd=PROJECT,
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit(f"commit the rule files first: {dirty}")
    path = split_guard.FREEZE_FILE
    records = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if name in records:
        raise SystemExit(f"freeze record {name!r} exists already")
    records[name] = {"files": split_guard.file_hashes(), "commit": commit,
                     "frozen": time.strftime("%Y-%m-%d"), "log": f"results/runs/{name}/model_prompts.jsonl"}
    path.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print(f"frozen {name}: {records[name]['files']} at {commit[:10]}")


def spice_for(cid: str) -> str | None:
    import to_spice
    try:
        return to_spice.to_spice(cid, to_spice.read_analoggenie((NETLISTS / f"{cid}.cir").read_text()),
                                 (NETLISTS / f"{cid}.ports").read_text().split(), ["* final evaluation"])
    except (OSError, ValueError):
        return None


def run(code: Path, mode: str, judge: bool, out: Path, jobs: int, timeout: int, ids: list[str] | None = None,
        auto_rules: str | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    flags = ["--optimize"] if mode == "rule" else ["--model", "--model-timeout", "180"] + (["--judge"] if judge else [])
    env = {**os.environ, "PYTHONHASHSEED": "0"}
    rules_hash = None
    if auto_rules is not None and auto_rules.strip().lower() in ("on", "1", "auto"):
        from agents.rubric.l2_auto_rules import AUTO_RULES_FILE
        auto_rules = str(AUTO_RULES_FILE)
    if auto_rules is not None and auto_rules.strip().lower() != "off":
        # learned rules (docs/L2_AUTO_RULES.md): the runs read a copy kept with the results, so the
        # whole group uses one version even if the file changes meanwhile; its hash is recorded
        import hashlib
        import shutil
        src = Path(auto_rules).resolve()
        if not src.is_file():
            raise SystemExit(f"--auto-rules {auto_rules}: no such file")
        from agents.rubric.l2_auto_rules import load_auto_rules
        load_auto_rules(src)                 # valid before anything runs
        copy = out / "auto_rules.yaml"
        if copy.resolve() != src:
            shutil.copyfile(src, copy)
        rules_hash = hashlib.sha256(copy.read_bytes()).hexdigest()
        auto_rules = str(copy)
    if auto_rules is not None:
        env["TEAM4_L2_AUTO_RULES"] = auto_rules

    def one(cid: str) -> dict:
        text = spice_for(cid) if not cid.endswith(".sp") else Path(cid).read_text()
        cid = cid if not cid.endswith(".sp") else Path(cid).stem
        d = out / cid
        d.mkdir(exist_ok=True)
        if text is None:
            return {"id": cid, "delivered_from": "not_convertible"}
        sp = d / f"{cid}.sp"
        sp.write_text(text, encoding="utf-8")
        target = d / "delivery"
        if target.exists():
            import shutil
            shutil.rmtree(target)
        t0 = time.monotonic()
        try:
            subprocess.run([sys.executable, str(code / "scripts" / "delivery" / "deliver_schematic.py"), str(sp),
                            "--out", str(target), "--recover-congestion", *flags],
                           cwd=code, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"id": cid, "delivered_from": "timeout"}
        rep_file = target / "delivery.json"
        rep = json.loads(rep_file.read_text()) if rep_file.exists() else {}
        return {"id": cid, "delivered_from": rep.get("delivered_from", "error"),
                "seconds": round(time.monotonic() - t0, 1), "model_run": rep.get("model_run"),
                "recovery": (rep.get("congestion_recovery") or {}).get("status")}
    with ThreadPoolExecutor(max_workers=jobs) as pool, open(out / "runs.jsonl", "w", encoding="utf-8") as f:
        for row in pool.map(one, ids or test_ids()):
            f.write(json.dumps(row, default=str) + "\n")
            f.flush()
            print(row["id"], row["delivered_from"], flush=True)
    config = {"code": str(code), "mode": mode, "judge": judge, "flags": flags}
    if rules_hash is not None:            # learned-rule experiment: the pinned rule file
        config.update(auto_rules=auto_rules, auto_rules_sha256=rules_hash)
    (out / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")


def score(outs: list[Path], report: Path, auto_rules: str = "off") -> None:
    """auto_rules: the learned rules the score uses: "off" (the default: base rules only, comparable
    with every earlier result) or a learned rule file."""
    if auto_rules.strip().lower() in ("on", "1", "auto"):
        from agents.rubric.l2_auto_rules import AUTO_RULES_FILE
        auto_rules = str(AUTO_RULES_FILE)
    if auto_rules.strip().lower() != "off" and not Path(auto_rules).is_file():
        raise SystemExit(f"--auto-rules {auto_rules}: no such file")
    os.environ["TEAM4_L2_AUTO_RULES"] = auto_rules
    from agents.ir import Layout, load_json
    from agents.rubric.l2_rules import l2_score_all
    from agents.rubric.structural import faults
    from agents.rubric.structure_lite import analyze
    from agents.rubric.checks import score_all
    from agents.spice import read_spice
    result = {}
    for out in outs:
        cfg = json.loads((out / "config.json").read_text())
        rows = []
        for r in map(json.loads, (out / "runs.jsonl").read_text().splitlines()):
            lay = out / r["id"] / "delivery" / "layout.json"
            if r["delivered_from"] not in ("none", "error", "timeout", "not_convertible") and lay.exists():
                n = read_spice(out / r["id"] / f"{r['id']}.sp")
                s = analyze(n)
                layout = load_json(Layout, lay)
                r.update(faults=faults(n, layout, s), l2_rubric=round(l2_score_all(n, layout, s)[1], 4),
                         rubric=round(score_all(n, layout, s)[1], 4))
            rows.append(r)
        delivered = [r for r in rows if "l2_rubric" in r]
        mean = (lambda xs: round(sum(xs) / len(xs), 4) if xs else None)
        result[out.name] = {
            "config": cfg, "circuits": len(rows),
            "not_convertible": sum(r["delivered_from"] == "not_convertible" for r in rows),
            "delivered": len(delivered),
            "ordinary": sum(r["delivered_from"] in ("final", "last_ok", "baseline") for r in rows),
            "label_recovery": sum(r["delivered_from"] == "label_recovery" for r in rows),
            "failed": [r["id"] for r in rows if r["delivered_from"] in ("none", "error", "timeout")],
            "l2_rubric_mean": mean([r["l2_rubric"] for r in delivered]),
            "rubric_mean": mean([r["rubric"] for r in delivered]),
            "SYM": sum(r["faults"]["SYM"] for r in delivered), "GRP": sum(r["faults"]["GRP"] for r in delivered),
            "rows": rows}
    if auto_rules.strip().lower() != "off":   # learned-rule experiment: say which rules scored
        from agents.rubric.l2_rules import load_l2_rules
        result["_scored_with"] = {"auto_rules": auto_rules, "rules": [r["id"] for r in load_l2_rules()]}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    for k, v in result.items():
        if k.startswith("_"):
            continue
        print(k, {x: v[x] for x in ("circuits", "not_convertible", "delivered", "ordinary", "label_recovery",
                                    "l2_rubric_mean", "rubric_mean", "SYM", "GRP")}, "failed:", len(v["failed"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--name", required=True)
    r = sub.add_parser("run")
    r.add_argument("--code", type=Path, default=PROJECT)
    r.add_argument("--mode", choices=["rule", "model"], required=True)
    r.add_argument("--judge", action="store_true")
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--jobs", type=int, default=4)
    r.add_argument("--timeout", type=int, default=3600)
    r.add_argument("--ids", nargs="*", help="SPICE files instead of the test set (a smoke run on development circuits)")
    r.add_argument("--auto-rules", default=None,
                   help="learned-rule experiment: 'on' (agents/rubric/l2_auto_rules.yaml) or a learned rule file; "
                        "default: the L2 baseline")
    s = sub.add_parser("score")
    s.add_argument("outs", type=Path, nargs="+")
    s.add_argument("--report", type=Path, required=True)
    s.add_argument("--auto-rules", default="off",
                   help="rules the score uses: off (default, the baseline rules) or on / a learned rule file "
                        "(baseline + learned rules)")
    a = ap.parse_args(argv)
    if a.cmd == "freeze":
        freeze(a.name)
    elif a.cmd == "run":
        run(a.code.resolve(), a.mode, a.judge, a.out.resolve(), a.jobs, a.timeout, a.ids, a.auto_rules)
    else:
        score([o.resolve() for o in a.outs], a.report, a.auto_rules)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
