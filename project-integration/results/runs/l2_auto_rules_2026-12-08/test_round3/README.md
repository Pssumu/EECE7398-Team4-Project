# Test-set evaluation after learning batch-3, with fixes (freeze auto3-2026-12-08)

Same 56 held-out test circuits, rule mode. Before batch-3, three fixes went in (commit 76d7c68):

- SYM/GRP critiques always come before rule critiques. Base weights are 1.5 at most, so the
  base-only behaviour is unchanged.
- Undo the rule edits a drawing used when the vision rater scores it lower than the previous drawing.
- Prune learned rules still at support 1 after a whole batch (7 removed).

The learned file holds batch-1..3: 50 rules and 5 L2 weight adjustments (R13, R6 1.5; R12, R14
1.25; R9 0.75). Seven groups were re-rated together, anonymised and shuffled (1-5).

| Group | Run | L2 score (base rules) | SYM / GRP | Similarity |
|---|---|---|---|---|
| A | origin/main, rule mode (2026-12-07) | 0.9002 | 31 / 0 | 2.46 |
| B | l2-final-eval code, rule mode (2026-12-07) | 0.9326 | 1 / 12 | 2.70 |
| C | l2-final-eval code, model mode + judge (2026-12-07) | 0.9410 | 1 / 4 | 2.98 |
| E | base rules only | 0.9429 | 0 / 12 | 3.00 |
| G | batch-1+2 rules, code before the fixes | 0.9392 | 1 / 12 | 3.02 |
| G2 | batch-1+2 rules, fixed code | 0.9392 | 0 / 12 | 3.02 |
| H | batch-1..3 rules, fixed code | 0.9353 | 0 / 12 | 3.02 |

- G vs G2: only ag-1010 differs, and its SYM fault is gone.
- E vs H: 18 layouts differ. H is better on 2, E on 3, and 13 are ties. G2 vs H: 14 differ, 2 / 2 / 10.
  All 135 identical pairs got equal ratings.
- Batch-3 learning: 8 rule edits undone by the harm check. Among circuits with several
  iterations, similarity went up on 4, stayed the same on 30, and went down on 6 (batch-2: 3 / 27 / 11).
- Scored with all learned rules: H 0.8691, G 0.8655, E 0.8483.
- Conclusion: the fixes make the loop stable (no SYM regressions, fewer drops while learning). The
  learned rules still give no measurable similarity gain in rule mode, where L2 makes local edits.
