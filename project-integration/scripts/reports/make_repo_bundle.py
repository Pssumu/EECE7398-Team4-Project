"""
Copy the project and its local dependencies into a folder
(default: results/runs/test_repo_bundle):

    python scripts/reports/make_repo_bundle.py [OUT_DIR]

What goes in:
  - the in-folder code, schema, local legacy baselines, tests, scripts, documentation and fixtures;
  - the datasets: datasets/verified93, datasets/razavi_cmos96, datasets/subsets (proto20.json and the proto20
    folder), and the 189 gallery entries they point to (datasets/gallery-download/entries/<id>.json);
  - the latest results on the 20 and the files the pages and the report are built from
    (results/l1_*proto20*.json, results/runs/l1_check_proto20/, results/runs/l1_claude_proto20/);
  - the latest review pages (results/l1_claude_proto20.html, l1_check_proto20.html, l1_summary.html),
    the status report and its figures, docs/DEVELOPMENT_PLAN.md, docs/PROGRESS.md, datasets/SOURCES.md;
  - this project's README.md, requirements.txt and .gitignore.
Left out on purpose: the PDFs (textbook and papers), the rest of gallery-download (8,000 entries),
older experiments and their pages, results/runs/llm_cache and results/runs/llm_usage.jsonl (the Claude answers
and usage log), personal notes. No model calls.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "results/runs/test_repo_bundle"

TREES = ["agents", "acceptance", "netlist_ir", "circuitviz", "legacy", "scripts", "docs", "tests",
         "datasets/verified93", "datasets/razavi_cmos96", "datasets/subsets",
         "results/report_figs", "results/runs/l1_check_proto20", "results/runs/l1_claude_proto20"]
FILES = ["docs/DEVELOPMENT_PLAN.md", "docs/PROGRESS.md", "datasets/SOURCES.md", "results/status_report.docx",
         "results/l1_claude_proto20.html", "results/l1_check_proto20.html", "results/l1_summary.html",
         "results/l1_check_proto20.json", "results/l1_check_proto20_old.json", "results/l1_claude_proto20.json",
         "results/l1_history_proto20.json", "results/l1_variants_proto20.json", "results/verify_check_proto20.json",
         "results/l1_heuristics_ab_proto20.json"]
SKIP = ("__pycache__", ".pyc", "_new.docx", ".pytest_cache", "llm_cache", "llm_usage.jsonl")

def copy_tree(src: Path, dst: Path) -> int:
    n = 0
    for p in src.rglob("*"):
        if p.is_dir() or any(s in str(p) for s in SKIP):
            continue
        q = dst / p.relative_to(src)
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, q)
        n += 1
    return n


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Copy the project and its local dependencies into a folder.")
    ap.add_argument("out", nargs="?", type=Path, default=DEFAULT_OUT,
                    help="output folder, relative to the current directory (default: results/runs/test_repo_bundle)")
    OUT = ap.parse_args(argv).out.resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for t in TREES:
        count += copy_tree(ROOT / t, OUT / t)
    for f in FILES:
        (OUT / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, OUT / f)
        count += 1
    entries = sorted({rec["gallery_entry"] for index in (ROOT / "datasets").glob("*/index.json")
                      for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]})
    for e in entries:
        (OUT / "datasets" / e).parent.mkdir(parents=True, exist_ok=True)     # gallery_entry is relative to datasets/
        shutil.copy2(ROOT / "datasets" / e, OUT / "datasets" / e)
        count += 1
    for name in ("README.md", "requirements.txt", ".gitignore"):
        shutil.copy2(ROOT / name, OUT / name)
        count += 1
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file() and ".git" not in p.parts)
    print(f"{OUT}: {count} files, {size / 1e6:.1f} MB ({len(entries)} gallery entries)")


if __name__ == "__main__":
    main()
