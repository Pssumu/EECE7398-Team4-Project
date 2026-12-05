"""
Named subsets of the dataset, for quick runs while prototyping. A subset is a list of circuit ids in
datasets/subsets/<name>.json (built by scripts/datasets/make_subset.py); the circuits themselves stay in their
sets (datasets/razavi_cmos96, datasets/verified93). The file is not called index.json, so the scripts that
read every datasets/*/index.json never see a circuit twice.

    from agents.eval.subsets import circuits
    for index, rec in circuits("proto20"):      # index.json path and its circuit record
        ...
circuits() with no name is the whole dataset, in the usual order (sets sorted, then index order).

scripts/datasets/make_subset_folder.py NAME also writes datasets/subsets/NAME/, a copy laid out like the sets
(index.json/.csv, browse.html, original/, png/, svg/, spice/, the sets' CSVs). It sits one level
down, so datasets/*/index.json never sees it; this module keeps reading datasets/subsets/NAME.json.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBSETS = ROOT / "datasets" / "subsets"


def names() -> list[str]:
    return sorted(p.stem for p in SUBSETS.glob("*.json"))


def load(name: str) -> dict:
    path = SUBSETS / f"{name}.json"
    if not path.exists():
        raise KeyError(f"no subset {name!r} (known: {', '.join(names()) or 'none'})")
    return json.loads(path.read_text(encoding="utf-8"))


def ids(name: str) -> list[str]:
    return [c["id"] for c in load(name)["circuits"]]


def circuits(subset: str | None = None) -> list[tuple[Path, dict]]:
    """(index.json path, circuit record) of every circuit, or of the subset's circuits only."""
    want = set(ids(subset)) if subset else None
    out = [(index, rec) for index in sorted((ROOT / "datasets").glob("*/index.json"))
           for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]
           if want is None or rec["id"] in want]
    if want is not None and (missing := want - {rec["id"] for _, rec in out}):
        raise KeyError(f"subset {subset!r} names circuits not in the dataset: {sorted(missing)}")
    return out
