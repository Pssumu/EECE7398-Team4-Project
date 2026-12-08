"""
Step 1 of learning L2 rules from the originals: the original textbook figure (AnalogGenie BookN.png)
and page number of every circuit the audit (rule_pool_audit.py) found eligible, plus the facts the
split needs (name, families, site verdict and notation category).

    python scripts/datasets/rule_pool_fetch.py      # -> datasets/rule_pool/candidates.csv
                                                    #    datasets/rule_pool/figures/ag-N.png (local only)

The figures are textbook screenshots: they stay in datasets/rule_pool/figures/, which .gitignore
keeps out of the public repository (redistribution rights not confirmed). candidates.csv records
each figure's size and sha256, so the same file can be fetched again from the pinned revision.

test_candidate: eligible for the held-out test set, before the manual check:
    verdict "match", or verdict "notation" in a category that keeps the drawn circuit
    (Source as port: an ideal source written as a port or resistor; Naming; Optional part),
    and fully SPICE-compatible. "Block expanded" / "Block omitted" are left out: the netlist and the
    figure then show different blocks, so our drawing cannot be compared with the figure.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_originals as fo                      # noqa: E402

OUT = fo.ROOT / "datasets" / "rule_pool"
FIG = OUT / "figures"
TEST_NOTATION = ("Source as port", "Naming", "Optional part")


def fetch(cid: str) -> dict:
    n = int(cid.split("-")[1])
    fig = FIG / f"{cid}.png"
    if not fig.exists():
        data = fo.get(f"{fo.AG}/Dataset/{n}/Book{n}.png")
        if data is None:
            return {"figure": "", "figure_bytes": 0, "figure_sha256": "", "page": ""}
        fig.write_bytes(data)
    page_file = FIG / f"{cid}.page.txt"
    if not page_file.exists():
        page = fo.get(f"{fo.AG}/Dataset/{n}/Pagenumber{n}.txt")
        page_file.write_bytes(page or b"")
    data = fig.read_bytes()
    return {"figure": f"figures/{cid}.png", "figure_bytes": len(data),
            "figure_sha256": hashlib.sha256(data).hexdigest(),
            "page": page_file.read_text(encoding="utf-8", errors="replace").strip()}


def main() -> None:
    site = fo.site_comparisons("analoggenie")
    rows = [r for r in csv.DictReader(open(OUT / "audit.csv", encoding="utf-8")) if r["eligible_rule"] == "True"]
    FIG.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(lambda r: fetch(r["id"]), rows))
    out = []
    for r, g in zip(rows, got):
        s = site.get(r["id"]) or {}
        cat = s.get("category") or ""
        test = r["spice_ok"] == "True" and (r["verdict"] == "match"
                                             or (r["verdict"] == "notation" and cat in TEST_NOTATION))
        out.append({"id": r["id"], "name": s.get("name") or "", "book": r["book"], "page": g["page"],
                    "tier": r["tier"], "devices": r["devices"], "mos": r["mos"],
                    "families": ";".join(s.get("families") or []), "verdict": r["verdict"],
                    "notation_category": cat, "notation_detail": s.get("detail") or "",
                    "spice_ok": r["spice_ok"], "test_candidate": test and bool(g["figure"]), **g})
    with open(OUT / "candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    missing = [r["id"] for r in out if not r["figure"]]
    print(json.dumps({"eligible": len(out), "figures": len(out) - len(missing), "missing_figure": missing,
                      "test_candidates": sum(r["test_candidate"] for r in out),
                      "bytes": sum(r["figure_bytes"] for r in out)}, indent=1))


if __name__ == "__main__":
    main()
