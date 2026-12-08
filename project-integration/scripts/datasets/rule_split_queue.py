"""
Step 2 of learning L2 rules from the originals: the order in which test-set candidates are checked
by hand (original figure vs netlist), before the split is frozen.

    python scripts/datasets/rule_split_queue.py [--size 60] [--seed 7]   # -> datasets/rule_pool/test_queue.csv

Quotas per book are proportional to the books of the whole eligible pool (candidates.csv), so the
test set has the same book mix as the circuits the rules are learned from (professor's requirement:
similar characteristics). Inside a book: every hard candidate first (hard circuits are scarce), then
the "match" ones (no notation difference), then "notation" ones round-robin over circuit families,
two easy for each medium. Each book's queue holds 1.5x its quota, so rejected circuits have spares.
The `check` and `note` columns are filled in by hand: ok / reject.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import select_validation_set as sv                # noqa: E402

OUT = sv.ROOT / "datasets" / "rule_pool"


def order(cands: list[dict], rng: random.Random) -> list[dict]:
    hard = [c for c in cands if c["tier"] == "hard"]
    match = [c for c in cands if c["tier"] != "hard" and c["verdict"] == "match"]
    rest = [c for c in cands if c not in hard and c not in match]
    for lst in (hard, match):
        rng.shuffle(lst)
    queues = {t: defaultdict(list) for t in ("easy", "medium")}
    for c in rest:
        queues[c["tier"]][c["family"]].append(c)
    for q in queues.values():
        for lst in q.values():
            rng.shuffle(lst)

    def round_robin(q):
        fams = sorted(q)
        rng.shuffle(fams)
        while any(q.values()):
            for f in fams:
                if q[f]:
                    yield q[f].pop()
    easy, medium = round_robin(queues["easy"]), round_robin(queues["medium"])
    mixed = []
    for k in range(len(rest)):
        src = (medium, easy) if k % 3 == 2 else (easy, medium)
        nxt = next(src[0], None) or next(src[1], None)
        if nxt:
            mixed.append(nxt)
    return hard + match + mixed


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--size", type=int, default=60)
    p.add_argument("--seed", type=int, default=7)
    a = p.parse_args()
    rows = list(csv.DictReader(open(OUT / "candidates.csv", encoding="utf-8")))
    for r in rows:
        r["family"] = sv.family_of({"name": r["name"]})
    pool_books = Counter(r["book"] for r in rows)
    rng = random.Random(a.seed)
    out = []
    for book, n in sorted(pool_books.items()):
        quota = round(a.size * n / len(rows))
        cands = [r for r in rows if r["book"] == book and r["test_candidate"] == "True"]
        queue = order(cands, rng)[:math.ceil(quota * 1.5)]
        for k, r in enumerate(queue, 1):
            out.append({"book": book, "quota": quota, "rank": k, "id": r["id"], "name": r["name"],
                        "page": r["page"], "tier": r["tier"], "devices": r["devices"], "family": r["family"],
                        "verdict": r["verdict"], "notation_category": r["notation_category"],
                        "notation_detail": r["notation_detail"], "figure": r["figure"], "check": "", "note": ""})
    with open(OUT / "test_queue.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    by = defaultdict(Counter)
    for r in out:
        by[r["book"]][(r["verdict"], r["tier"])] += 1
    for b, c in by.items():
        print(f"{b[:30]:30} quota {out[[x['book'] for x in out].index(b)]['quota']:2}  queue {sum(c.values()):2}  {dict(c)}")
    print("families:", dict(Counter(r["family"] for r in out)))


if __name__ == "__main__":
    main()
