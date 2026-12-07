"""
Freeze the split for learning L2 rules from the originals (docs/DEVELOPMENT_PLAN.md, "Requirement:
learning rules from the originals"; decisions in docs/L2_RULES_DISCUSSION_CN.md section 9).

    python scripts/datasets/rule_split_freeze.py      # -> datasets/subsets/l2_rule_split.json

Roles:
    development  verified93 + razavi_cmos96 (189; proto20 is a subset). Used while the rules and the
                 project change: regression, tuning, examples. Already seen, so never a test.
    test         held out, frozen: the final evaluation only. No picture, netlist or result of a
                 test circuit may reach a model prompt (agents/llm/split_guard.py refuses them).
    rule_pool    unseen textbook figures the rules are induced from (figures only).

Test selection (decided 2026-12-06, Zhaoting): per-book quotas of rule_split_queue.py (size 60),
in queue order, among the circuits checked "ok" by hand (datasets/rule_pool/test_queue.csv), leaving
out (1) Camenzind, whose figures are LTspice screenshots rather than textbook drawings, and (2)
"source-as-resistor" circuits, whose netlist writes an ideal source as a resistor, so our drawing
would show a resistor the figure does not have. Camenzind is left out of the rule pool as well.

Changing the frozen test list afterwards needs a logged reason that does not depend on how the
rules score on it (CHANGELOG.md and the discussion log).
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_originals as fo                      # noqa: E402

ROOT = fo.ROOT
POOL = ROOT / "datasets" / "rule_pool"
OUT = ROOT / "datasets" / "subsets" / "l2_rule_split.json"
EXCLUDED_BOOKS = ("Camenzind, Designing Analog Chips",)
DEV_SETS = ("verified93", "razavi_cmos96")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    cands = {r["id"]: r for r in csv.DictReader(open(POOL / "candidates.csv", encoding="utf-8"))}
    queue = list(csv.DictReader(open(POOL / "test_queue.csv", encoding="utf-8")))
    unchecked = [q["id"] for q in queue if q["check"] not in ("ok", "reject")]
    if unchecked:
        raise SystemExit(f"queue not fully checked: {unchecked}")

    test, taken = [], Counter()
    for q in sorted(queue, key=lambda q: (q["book"], int(q["rank"]))):
        if q["book"] in EXCLUDED_BOOKS or q["check"] != "ok" or q["note"].startswith("[source-as-resistor]"):
            continue
        if taken[q["book"]] >= int(q["quota"]):
            continue
        taken[q["book"]] += 1
        c = cands[q["id"]]
        test.append({"id": q["id"], "book": q["book"], "page": q["page"], "tier": q["tier"],
                     "devices": int(q["devices"]), "family": q["family"], "site_verdict": q["verdict"],
                     "notation_category": q["notation_category"], "check": q["note"],
                     "figure_sha256": c["figure_sha256"],
                     "netlist_sha256": sha(fo.CACHE / "netlists" / f"{q['id']}.cir")})
    short = {q["book"]: int(q["quota"]) - taken[q["book"]] for q in queue
             if q["book"] not in EXCLUDED_BOOKS and taken[q["book"]] < int(q["quota"])}
    if short:
        raise SystemExit(f"quota not filled: {short}")

    test_ids = {t["id"] for t in test}
    rule_pool = [{"id": c["id"], "book": c["book"], "page": c["page"], "tier": c["tier"],
                  "devices": int(c["devices"]), "site_verdict": c["verdict"], "figure_sha256": c["figure_sha256"]}
                 for c in cands.values() if c["id"] not in test_ids and c["book"] not in EXCLUDED_BOOKS]
    development = sorted({e["id"] for s in DEV_SETS for e in json.loads(
        (ROOT / "datasets" / s / "index.json").read_text(encoding="utf-8"))["circuits"]},
        key=lambda i: (i.split("-")[0], int(i.split("-")[1])))
    proto20 = [e["id"] for e in json.loads((ROOT / "datasets" / "subsets" / "proto20" / "index.json")
                                           .read_text(encoding="utf-8"))["circuits"]]
    assert set(proto20) <= set(development)
    assert not test_ids & set(development) and not test_ids & {r["id"] for r in rule_pool}

    split = {
        "name": "l2_rule_split",
        "frozen": "2026-12-06",
        "purpose": "learning L2 rules from the original textbook figures (professor's requirement, 2026-12-02)",
        "roles": {
            "development": "verified93 + razavi_cmos96 (proto20 is a subset): regression and tuning while the "
                           "rules and the project change; already seen, never a test",
            "test": "held out and frozen: final evaluation only; agents/llm/split_guard.py refuses these ids in "
                    "any model prompt",
            "rule_pool": "unseen AnalogGenie textbook figures the rules are induced from (figures only, any "
                         "site verdict but 'unclear')",
        },
        "sources": {"netlists_and_figures": fo.AG, "site_verdicts": f"{fo.SITE}/api/gallery/sources/analoggenie/comparisons",
                    "audit": "scripts/datasets/rule_pool_audit.py", "fetch": "scripts/datasets/rule_pool_fetch.py",
                    "queue": "scripts/datasets/rule_split_queue.py", "freeze": "scripts/datasets/rule_split_freeze.py"},
        "selection": "unused AnalogGenie #1-1044 (books), not graph-isomorphic to a development circuit or to "
                     "another pool circuit, 2+ MOS, 1-40 devices; test: site verdict 'match' or 'notation' "
                     "(Source as port / Naming / Optional part), fully SPICE-compatible, original figure vs "
                     "netlist checked by hand; per-book quotas proportional to the pool; Camenzind (LTspice "
                     "screenshots) and source-as-resistor circuits left out",
        "counts": {"development": len(development), "proto20": len(proto20), "test": len(test),
                   "rule_pool": len(rule_pool)},
        "test_by_book": dict(Counter(t["book"] for t in test)),
        "test_by_tier": dict(Counter(t["tier"] for t in test)),
        "development": development,
        "proto20": proto20,
        "test": test,
        "rule_pool": rule_pool,
    }
    OUT.write_text(json.dumps(split, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: split[k] for k in ("counts", "test_by_book", "test_by_tier")}, indent=1))


if __name__ == "__main__":
    main()
