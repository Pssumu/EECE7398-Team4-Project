"""
A subset as a dataset folder, laid out like datasets/verified93 and datasets/razavi_cmos96:

    python scripts/datasets/make_subset_folder.py [NAME]        (default proto20)

reads datasets/subsets/NAME.json (the list of circuit ids, built by scripts/datasets/make_subset.py) and writes
datasets/subsets/NAME/ with
    index.json, index.csv   one record per circuit, in the subset's order, as in the sets (paths
                            relative to the folder), plus "set" (the folder it comes from) and
                            "why" (the reason it is in the subset)
    browse.html             source figure next to the gallery redraw, for every circuit
    gallery_check.csv       the rows of the sets' own files for these circuits (same columns)
    rubric_scores.csv
    original/<id>/          the source figure, netlist, page, ports, ... (copied)
    png/, svg/, spice/      the gallery redraw and the SPICE netlist (copied, never re-rendered)

The folder sits under datasets/subsets/, not datasets/, on purpose: every script that reads the whole
dataset globs datasets/*/index.json, and a copy there would count these circuits twice. The ids
file datasets/subsets/NAME.json stays the source of truth (agents/eval/subsets.py reads it); this
folder is a copy for browsing, sharing and for code that wants a self-contained set. Rebuild it
after the subset or the sets change. No model calls, no downloads.
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents.eval import subsets  # noqa: E402
from select_verified_set import write_browser  # noqa: E402

COLS = ["id", "set", "name", "tier", "family", "device_count", "mos_count", "source", "book", "page",
        "site_verdict", "fixed_by", "source_netlist", "spice", "source_figure", "preview_url", "why"]


def rows(path: Path, want: set[str]) -> tuple[list[str], dict[str, dict]]:
    if not path.exists():
        return [], {}
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), {row["id"]: row for row in r if row["id"] in want}


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "proto20"
    spec = subsets.load(name)
    order = [c["id"] for c in spec["circuits"]]
    why = {c["id"]: c.get("why", "") for c in spec["circuits"]}
    found = {rec["id"]: (index, rec) for index, rec in subsets.circuits(name)}
    out = ROOT / "datasets" / "subsets" / name
    if out.exists():
        shutil.rmtree(out)                       # a copy: rebuilt from the sets every time
    for sub in ("original", "png", "svg", "spice"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    records = []
    for cid in order:
        index, rec = found[cid]
        src = index.parent
        r = {**rec, "set": src.name, "why": why[cid]}
        for key in ("png", "svg", "spice"):
            if rec.get(key):
                shutil.copy2(src / rec[key], out / rec[key])
        orig = src / "original" / cid
        if orig.is_dir():
            shutil.copytree(orig, out / "original" / cid)
        records.append(r)

    (out / "index.json").write_text(json.dumps({
        "mode": "subset", "name": name, "purpose": spec.get("purpose"), "rules": spec.get("rules"),
        "quota": spec.get("quota"), "n": len(records),
        "from_sets": dict(Counter(r["set"] for r in records)), "provenance": "datasets/SOURCES.md",
        "built_by": "scripts/datasets/make_subset_folder.py from datasets/subsets/" + f"{name}.json",
        "circuits": records}, indent=2), encoding="utf-8")
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow({**r, "fixed_by": ";".join(r.get("fixed_by") or [])})

    want = set(order)
    sets = sorted({found[c][0].parent for c in order})
    for fname in ("gallery_check.csv", "rubric_scores.csv"):
        cols, got = [], {}
        for s in sets:
            c, g = rows(s / fname, want)
            cols = cols or c
            got |= g
        if cols:
            with open(out / fname, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols)
                w.writeheader()
                for cid in order:
                    if cid in got:
                        w.writerow(got[cid])
    write_browser(records, out)

    tiers = Counter(r["tier"] for r in records)
    print(f"{out}: {len(records)} circuits {dict(tiers)} from {dict(Counter(r['set'] for r in records))}")
    print("families:", dict(Counter(r["family"] for r in records)))


if __name__ == "__main__":
    main()
