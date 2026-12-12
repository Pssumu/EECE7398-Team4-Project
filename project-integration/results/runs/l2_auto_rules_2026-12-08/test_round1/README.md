# Test-set evaluation of the learned L2 rules (freeze auto-2026-12-08)

56 held-out test circuits, rule mode. The agents drew without the originals; a clean-context vision
rater scored similarity to the textbook figure (1-5) with the five drawings anonymised and shuffled.

| Group | Run | Ordinary / label recovery | L2 score (base rules) | Similarity (mean) |
|---|---|---|---|---|
| A | origin/main, rule mode (2026-12-07) | 39 / 17 | 0.9002 | 2.38 |
| B | l2-final-eval code, rule mode (2026-12-07) | 49 / 7 | 0.9326 | 2.66 |
| C | l2-final-eval code, model mode + judge (2026-12-07) | 50 / 6 | 0.9410 | 2.93 |
| E | this code, base rules only (`--auto-rules off`) | 49 / 7 | 0.9429 | 2.91 |
| F | this code, base + learned rules | 49 / 7 | 0.9380 | 2.88 |

- E vs F: 21 of 56 layouts differ. On those, F is rated better on 2 and E on 5; 14 are ties. The
  35 identical pairs all got equal ratings (rater consistency check).
- Scored with base + learned rules, F beats E (0.8606 vs 0.8380): the code enforces the learned
  rules, but they did not make the drawings closer to the originals.
- Files: `report_scores.json` (base-rule score, all groups), `report_scores_auto.json` (E and F with
  the learned rules), `similarity.csv` (per circuit and group). The comparison pictures hold
  textbook figures and stay local.
