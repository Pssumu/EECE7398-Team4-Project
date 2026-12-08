# Test-set evaluation after learning batch-2 (freeze auto2-2026-12-08)

Same 56 held-out test circuits, rule mode. The learned rule file now holds batch-1 + batch-2:
50 rules (the cap) and 4 L2 weight adjustments (R13, R6 -> 1.5; R12, R14 -> 1.25; L2 score only).
The agents drew without the originals. Clean-context vision raters scored similarity to the
textbook figure (1-5); all six groups were re-rated together, anonymised and shuffled. The numbers
here therefore differ slightly from the batch-1 README; compare groups within one table only.

| Group | Run | Ordinary / label recovery | L2 score (base rules) | SYM / GRP | Similarity (mean) |
|---|---|---|---|---|---|
| A | origin/main, rule mode (2026-12-07) | 39 / 17 | 0.9002 | 31 / 0 | 2.50 |
| B | l2-final-eval code, rule mode (2026-12-07) | 49 / 7 | 0.9326 | 1 / 12 | 2.73 |
| C | l2-final-eval code, model mode + judge (2026-12-07) | 50 / 6 | 0.9410 | 1 / 4 | 2.98 |
| E | this code, base rules only | 49 / 7 | 0.9429 | 0 / 12 | 3.07 |
| F | this code, base + batch-1 rules | 49 / 7 | 0.9380 | 0 / 12 | 3.02 |
| G | this code, base + batch-1 + batch-2 rules | 49 / 7 | 0.9392 | 1 / 12 | 3.04 |

- E vs G: 14 layouts differ; G rated better on 2, E on 5, 7 ties. F vs G: 16 differ; G better on 2,
  F on 1, 13 ties. E vs F: 21 differ; F better 2, E better 6, 13 ties. The 35 identical E/F pairs all
  got equal ratings.
- Scored with all learned rules and weights: G 0.8762 > F 0.8652 > E 0.8584. The code follows the
  learned rules more, but the drawings did not get closer to the originals.
- Learning batch-2: 126 vision calls. Among circuits with several iterations, similarity went
  up on 3, stayed the same on 27, and went down on 11 (batch-1: 4 / 27 / 5).
- Known issue, found on the test set and left unfixed so the result stays clean: on ag-1010, the
  learned A12 critiques were ranked ahead of the base symmetry repair and used up the rounds, so G
  kept a SYM fault that E repairs. Next step: repair SYM/GRP faults before any learned-rule critique.
- Files: `report_scores.json` (base-rule score, all groups), `report_scores_auto2.json` (E, F, G
  with the final learned file), `similarity.csv`. The comparison pictures hold textbook figures and
  stay local.
