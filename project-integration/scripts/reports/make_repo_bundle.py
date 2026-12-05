"""
Copy the minimal set for the team repository into a folder (default: ../team4_repo_bundle):

    python scripts/reports/make_repo_bundle.py [OUT_DIR]

What goes in:
  - the code: agents/ (with its prompts and rubric.yaml), tests/, fixtures/, and the scripts the
    current system needs (the import closure of the entry points below and of the tests);
  - the datasets: datasets/verified93, datasets/razavi_cmos96, datasets/subsets (proto20.json and the proto20
    folder), and the 189 gallery entries they point to (datasets/gallery-download/entries/<id>.json);
  - the latest results on the 20 and the files the pages and the report are built from
    (results/l1_*proto20*.json, results/runs/l1_check_proto20/, results/runs/l1_claude_proto20/);
  - the latest review pages (results/l1_claude_proto20.html, l1_check_proto20.html, l1_summary.html),
    the status report and its figures, docs/DEVELOPMENT_PLAN.md, docs/PROGRESS.md, datasets/SOURCES.md;
  - README.md, requirements.txt and .gitignore, written here.
Left out on purpose: the PDFs (textbook and papers), the rest of gallery-download (8,000 entries),
older experiments and their pages, results/runs/llm_cache and results/runs/llm_usage.jsonl (the Claude answers
and usage log), personal notes. No model calls.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "team4_repo_bundle"

SCRIPTS = ["ab_l1_variants", "check_l1", "check_l1_claude", "check_text_clearance", "check_verify", "fetch_originals",
           "make_l1_claude_page",
           "make_l1_page", "make_l1_summary", "make_methods_report", "make_repo_bundle", "make_status_report",
           "make_subset", "make_subset_folder", "report_figs", "select_validation_set", "select_verified_set",
           "to_spice"]
TREES = ["agents", "tests", "datasets/verified93", "datasets/razavi_cmos96", "datasets/subsets",
         "results/report_figs", "results/runs/l1_check_proto20", "results/runs/l1_claude_proto20"]
FILES = ["docs/DEVELOPMENT_PLAN.md", "docs/PROGRESS.md", "datasets/SOURCES.md", "results/status_report.docx",
         "results/l1_claude_proto20.html", "results/l1_check_proto20.html", "results/l1_summary.html",
         "results/l1_check_proto20.json", "results/l1_check_proto20_old.json", "results/l1_claude_proto20.json",
         "results/l1_history_proto20.json", "results/l1_variants_proto20.json", "results/verify_check_proto20.json",
         "results/l1_heuristics_ab_proto20.json"]
SKIP = ("__pycache__", ".pyc", "_new.docx", ".pytest_cache")

REQUIREMENTS = """\
# Python 3.11 or newer (developed on 3.13)
networkx>=3.2
matplotlib>=3.8
numpy>=1.26
python-docx>=1.1
Pillow>=10.0
jsonschema>=4.20
resvg-py>=0.5      # only to rebuild the datasets' PNG pictures from SVG (scripts/datasets/fetch_originals.py)
"""

GITIGNORE = """\
__pycache__/
*.pyc
.pytest_cache/
results/runs/llm_cache/
results/runs/llm_usage.jsonl
results/runs/test_*
*_new.docx
~$*
"""

README = """\
# Netlist-to-schematic: agents, stand-ins and data (team 4, EECE 7398)

A SPICE netlist in, a readable schematic out, along the proposal's 8 stages. Deterministic code reads,
places, routes, measures and verifies; agents (code-only or Claude) only propose edits, and code gates
decide what is kept. The status report, `results/status_report.docx`, describes every stage, algorithm,
rule and result.

## Install

    pip install -r requirements.txt

Claude as an agent (optional) needs Claude Code installed and signed in (`claude` on the PATH); it runs
on your own account. Everything else runs without it.

## Run the whole system on the 20-circuit prototyping set

    python scripts/pipeline/check_l1.py              # stages 1-8 with the code-only L1 and L2 agents (~5 min)
                                            # -> results/l1_check_proto20.json, results/runs/l1_check_proto20/
    python scripts/pipeline/check_l1_claude.py       # Claude as the L1 agent (20 sessions on your Claude account)
    python scripts/pipeline/check_verify.py          # stage 6 check: read-back vs typed graph match
    python scripts/reports/make_l1_page.py          # -> results/l1_check_proto20.html
    python scripts/reports/make_l1_claude_page.py   # -> results/l1_claude_proto20.html
    python scripts/reports/make_l1_summary.py       # -> results/l1_summary.html
    python scripts/reports/make_status_report.py    # -> results/status_report.docx

`python scripts/pipeline/check_l1.py --all` runs all 189 circuits (~30 min); `--old-settings` runs L1 without
stage 4's hints, stage 6's shorts-first order and crowding, for comparison.

One netlist on its own:

    python -m agents.spice datasets/verified93/spice/ag-142.sp -o netlist.json

or from Python, `agents.pipeline.run_pipeline` (see its docstring).

## Tests

    python -m pytest tests                  # or run each file: python tests/test_verify.py

## Layout

    agents/            the pipeline: spice.py (stage 1), graph/ (2), place/ (3), loop/ (4: router, metrics,
                       evaluation; and the L2 loop), l1/ (5), verify/ (6), critic/ refiner/ judge/ (7),
                       dsl/ (the edit language), rubric/ (R1-R15, SYM/GRP), ir.py (netlist/structure/layout JSON)
    scripts/           runs, pages, the report, dataset builders
    tests/             unit and integration tests (no model calls)
    datasets/verified93    93 human-made circuits (netlist + textbook figure), SPICE in spice/
    datasets/razavi_cmos96 96 circuits from Razavi's CMOS book
    datasets/subsets/      proto20.json (the 20-circuit set) and proto20/ (the same as a dataset folder)
    datasets/gallery-download/entries/   the 189 gallery entries the datasets point to
    results/*.html        the latest review pages (self-contained)
    docs/PROGRESS.md   the work log; docs/DEVELOPMENT_PLAN.md the plan and status per stage
"""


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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for t in TREES:
        count += copy_tree(ROOT / t, OUT / t)
    for s in SCRIPTS:
        (OUT / "scripts").mkdir(parents=True, exist_ok=True)
        src = next((ROOT / "scripts").rglob(f"{s}.py"))
        (OUT / src.parent.relative_to(ROOT)).mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, OUT / src.relative_to(ROOT))
        count += 1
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
    for name, text in (("README.md", README), ("requirements.txt", REQUIREMENTS), (".gitignore", GITIGNORE)):
        (OUT / name).write_text(text, encoding="utf-8")
        count += 1
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file() and ".git" not in p.parts)
    print(f"{OUT}: {count} files, {size / 1e6:.1f} MB ({len(entries)} gallery entries)")


if __name__ == "__main__":
    main()
