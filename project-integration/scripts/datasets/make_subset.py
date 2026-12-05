"""
Build the prototyping subset datasets/subsets/proto20.json: 20 dataset circuits, so a full pipeline
check takes a couple of minutes instead of half an hour.

    python scripts/datasets/make_subset.py          -> datasets/subsets/proto20.json
    python scripts/pipeline/check_l1.py --subset proto20
No model calls.

Rules (Alessio, 2026-12-01: "mostly easy, 60/20/20, a lot of textbook"):
  - tiers as in the dataset index (AMSchem-Bench's, by device count): easy <= 9, medium 10-19,
    hard 20-40 devices; quotas 12 / 4 / 4 (60 / 20 / 20 %)
  - textbook figures only (no paper or web circuits), most of them from Razavi's CMOS book
  - the circuits the review pages and the progress log already discuss (the known problem cases
    and the model-agent cases), then one per remaining circuit family, and a few that placed
    cleanly as regression guards
The picks are listed here by hand with the reason; the script checks the quotas and the books
against the index and copies tier, book, page, family and device count into the file.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.eval.subsets import SUBSETS, circuits  # noqa: E402

NAME = "proto20"
QUOTA = {"easy": 12, "medium": 4, "hard": 4}
NOT_TEXTBOOK = ("papers / other circuits", "Image2Net (papers / web)")
PICKS = {
    # easy (12)
    "ag-88":   "diff pair with diode and current-source loads: the gallery is one mirror image, ours was mirrored pair by pair",
    "ag-120":  "the textbook five-transistor OTA; placed with no problem before, a regression guard",
    "ag-59":   "smallest circuit (3 devices), cleaned up by the L1 stage; a regression guard",
    "ag-148":  "supply-independent bias circuit, cleaned up by the L1 stage",
    "ag-389":  "sampling switches with hold capacitors and no supply rail: capacitors were upside down, switches upright",
    "ag-394":  "a chain of two sampling switches with a capacitor to ground at each node",
    "ag-413":  "cross-coupled LC oscillator: a pair whose gates face inward",
    "ag-376":  "self-biased PTAT current reference: the bandgap / reference family",
    "ag-1038": "latched comparator fed by sampling switches: switches inside a larger circuit",
    "ag-749":  "inverter comparator with offset cancellation; a large L1 drop among the small circuits",
    "ag-707":  "output stage with Miller compensation between the stages, cleaned up by the L1 stage",
    "ag-500":  "Gilbert-cell mixer: the LO quad is stacked on the RF pair, so it stays upright",
    # medium (4)
    "ag-142":  "model-agent check case: two-stage amplifier with cross-coupled first-stage outputs",
    "ag-364":  "model-agent check case: the model swapped the two output branches, a move the code cannot make",
    "ag-329":  "folded-cascode amplifier: the branches have their own axis beside the input pair",
    "ag-740":  "dynamic latched comparator: clocked devices stacked inside the latch stay upright",
    # hard (4)
    "ag-1006": "model-agent check case: class-B folded-cascode op-amp, the gallery drawing has no problem",
    "ag-983":  "two-stage op amp with a cascoded first stage",
    "ag-1041": "high-speed comparator: preamp, latch, self-biased amplifier and output stage",
    "ag-734":  "sub-1V bandgap reference with power-on reset",
}


def main() -> None:
    found = {rec["id"]: (index, rec) for index, rec in circuits() if rec["id"] in PICKS}
    if missing := sorted(set(PICKS) - set(found)):
        raise SystemExit(f"not in the dataset: {missing}")
    rows = []
    for cid, why in PICKS.items():
        index, rec = found[cid]
        if rec["book"] in NOT_TEXTBOOK:
            raise SystemExit(f"{cid} is not a textbook figure ({rec['book']})")
        rows.append({"id": cid, "set": index.parent.name, "tier": rec["tier"], "devices": rec["device_count"],
                     "book": rec["book"], "page": rec["page"], "family": rec["family"], "name": rec["name"],
                     "why": why})
    tiers = Counter(r["tier"] for r in rows)
    if tiers != Counter(QUOTA):
        raise SystemExit(f"tier counts {dict(tiers)} differ from the quotas {QUOTA}")
    order = {t: k for k, t in enumerate(QUOTA)}
    rows.sort(key=lambda r: (order[r["tier"]], r["devices"], r["id"]))
    out = {"name": NAME,
           "purpose": "prototyping: a full pipeline check in minutes instead of half an hour",
           "rules": __doc__.split("Rules", 1)[1].split("The picks", 1)[0].strip(),
           "quota": QUOTA, "books": dict(Counter(r["book"] for r in rows).most_common()),
           "circuits": rows}
    SUBSETS.mkdir(parents=True, exist_ok=True)
    path = SUBSETS / f"{NAME}.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(path, dict(tiers), out["books"])


if __name__ == "__main__":
    main()
