# Learned L2 rules, batches 1-3 and test rounds 1-3 (2026-12-08)

Results of the learned-rule experiment (`docs/L2_AUTO_RULES.md`). The L2 baseline it is compared with
is `../l2_baseline_2026-12-07/` (development set) and `../final-2026-12-07/` (test set).

| Folder | Contents |
|---|---|
| `batch-1/`, `batch-2/`, `batch-3/` | One learning batch each (50 rule-pool circuits; seeds 7398, 73982, 73983). `log.jsonl`: one line per iteration (vision-model differences, similarity 1-10, proposed and applied rule edits, L2 outcome per learned rule). `rules_final.yaml`: the learned rule file at the end of the batch. |
| `test_round1/` | Test set after batch 1 (freeze `auto-2026-12-08`); five groups rated together. |
| `test_round2/` | Test set after batch 2 (freeze `auto2-2026-12-08`); six groups rated together. |
| `test_round3/` | Test set after the fixes and batch 3 (freeze `auto3-2026-12-08`); seven groups rated together. The authoritative comparison. |

Each test folder holds a README, `report_scores.json` (all groups scored with the baseline rules),
`report_scores_auto*.json` (scored with the learned rules too) and `similarity.csv` (anonymised 1-5
ratings by a clean-context rater, per circuit and group). Ratings are redone for every round, so compare
groups within one round only.

`rules_final.yaml` of batch 1, 2 and 3 has the sha256 recorded in the freeze records `auto-`, `auto2-`
and `auto3-2026-12-08` (`datasets/subsets/l2_auto_freeze.json`): these are the rule files the test
rounds used. Batch 3's file is the current `agents/rubric/l2_auto_rules.yaml`. To rerun a round, point
the experiment at it, for example `final_eval.py run --auto-rules results/runs/l2_auto_rules_2026-12-08/batch-2/rules_final.yaml`.

## Summary

| Round 3 group | Rules | L2 score (baseline rules) | SYM / GRP | Similarity /5 |
|---|---|---|---|---|
| E | baseline only | 0.9429 | 0 / 12 | 3.00 |
| G2 | baseline + batch 1-2 | 0.9392 | 0 / 12 | 3.02 |
| H | baseline + batch 1-3 | 0.9353 | 0 / 12 | 3.02 |

No measurable similarity gain in rule mode; the fixes before batch 3 removed the SYM regression and
halved similarity drops during learning. See `test_round3/README.md`.

## Not in the repository

The rule snapshot after every iteration (`rules/v*.yaml` and `rules/start_<id>.yaml`, 518 files in all) and the
drawings of the loop (`work/`, next to textbook figures) are kept locally by the author, outside the
repository. Comparison pages and the team report contain textbook figures and are local only.
