"""
Pick the pilot sample for inducing L2 rules from the original textbook figures
(docs/L2_RULES_DISCUSSION_CN.md, sections 9.3 and 10, step 3).

    python scripts/datasets/rule_pilot_select.py      # -> datasets/rule_pool/pilot.csv

Selection uses metadata only (book, page, tier, device families); no figure is opened.
Only circuits in the frozen split's `rule_pool` are eligible, never `test` or `development`.

    * per-book quota: 24 figures, 5 per book except Gray-Meyer (smallest pool) with 4;
    * within a book, tiers by largest remainder of the book's tier counts, with at least one figure
      for every tier the book has;
    * within a tier, a seeded shuffle, preferring a device-family set not yet taken in that book
      and a page at least MIN_PAGE_GAP away from every page taken in that book (neighbouring pages
      tend to be variants of one figure; a missing page number is never a clash);
    * two batches of 12, alternating within each book so both batches span books and tiers.
"""
from __future__ import annotations

import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPLIT = ROOT / "datasets" / "subsets" / "l2_rule_split.json"
CANDS = ROOT / "datasets" / "rule_pool" / "candidates.csv"
OUT = ROOT / "datasets" / "rule_pool" / "pilot.csv"

SEED = 20261206
MIN_PAGE_GAP = 3
QUOTA = {
    "Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed.": 5,
    "Razavi, RF Microelectronics, 2nd ed.": 5,
    "Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed.": 5,
    "Allen, Holberg, CMOS Analog Circuit Design, 3rd ed.": 5,
    "Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed.": 4,
}
TIERS = ("easy", "medium", "hard")
FIELDS = ("id", "batch", "book", "page", "tier", "devices", "mos", "families", "site_verdict", "figure")


def tier_quota(counts: Counter, n: int) -> dict[str, int]:
    """Largest-remainder allocation of n over tiers, then at least 1 per present tier."""
    total = sum(counts.values())
    exact = {t: n * counts[t] / total for t in TIERS}
    q = {t: int(exact[t]) for t in TIERS}
    for t in sorted(TIERS, key=lambda t: exact[t] - q[t], reverse=True)[: n - sum(q.values())]:
        q[t] += 1
    for t in TIERS:
        if counts[t] and not q[t]:
            donor = max(TIERS, key=lambda d: q[d])
            q[donor] -= 1
            q[t] = 1
    return q


def page_clash(page: str, pages: set[int]) -> bool:
    return page.isdigit() and any(abs(int(page) - p) < MIN_PAGE_GAP for p in pages)


def pick(rows: list[dict], k: int, rng: random.Random, fams: set, pages: set) -> list[dict]:
    rows = rows[:]
    rng.shuffle(rows)
    chosen = []
    for need_new_fam in (True, False):
        for r in rows:
            if len(chosen) == k:
                break
            if r in chosen or page_clash(r["page"], pages) or (need_new_fam and r["families"] in fams):
                continue
            chosen.append(r)
            fams.add(r["families"])
            if r["page"].isdigit():
                pages.add(int(r["page"]))
    if len(chosen) < k:
        raise SystemExit(f"not enough figures for {rows[0]['book']} / {rows[0]['tier']}")
    return chosen


def select() -> list[dict]:
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    pool = {r["id"] for r in split["rule_pool"]}
    banned = {t["id"] for t in split["test"]} | set(split["development"])
    assert not pool & banned
    rows = [r for r in csv.DictReader(open(CANDS, encoding="utf-8")) if r["id"] in pool]
    assert len(rows) == len(pool) and set(QUOTA) == {r["book"] for r in rows}

    rng = random.Random(SEED)
    by_book = defaultdict(list)
    for r in sorted(rows, key=lambda r: int(r["id"].split("-")[1])):
        by_book[r["book"]].append(r)

    out, batch_a_first = [], True
    for book, n in QUOTA.items():
        book_rows = by_book[book]
        q = tier_quota(Counter(r["tier"] for r in book_rows), n)
        fams, pages, picks = set(), set(), []
        for t in TIERS:
            if q[t]:
                picks += pick([r for r in book_rows if r["tier"] == t], q[t], rng, fams, pages)
        # alternate batches within the book; books with an odd count alternate which batch gets more
        first, second = ("1", "2") if batch_a_first else ("2", "1")
        for i, r in enumerate(picks):
            out.append({**r, "batch": first if i % 2 == 0 else second, "site_verdict": r["verdict"]})
        if n % 2:
            batch_a_first = not batch_a_first

    assert len(out) == sum(QUOTA.values()) and not {r["id"] for r in out} & banned
    assert Counter(r["batch"] for r in out) == {"1": 12, "2": 12}
    return out


def main() -> None:
    out = select()
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(out, key=lambda r: (r["batch"], r["book"], TIERS.index(r["tier"]))))
    print(f"wrote {OUT.relative_to(ROOT)}: {len(out)} figures")
    for key in ("batch", "book", "tier", "families"):
        print(f"  {key}: {dict(Counter(r[key] for r in out))}")


if __name__ == "__main__":
    main()
