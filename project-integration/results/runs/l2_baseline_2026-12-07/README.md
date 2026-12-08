# L2 baseline results (2026-12-07)

Results of the L2 base implementation: the frozen L2 v1 rules (`agents/rubric/rubric.yaml`,
`agents/rubric/l2_rules.yaml`) with the PR #11 drawing changes (textbook MOS/BJT symbols, ground symbols,
compact placement, names beside devices, flat bridges, short gate leads, one bias port per pair, centred
tails, wire tidy, short rails). Rules and changes: `docs/L2_RULES_EN.md` (Chinese: `docs/L2_RULES_CN.md`).

All runs use code commit `7699032` (branch `zhaoting/l2-symbols`), `PYTHONHASHSEED=0`, and are scored
with this project's structure analysis and L2 rubric (`scripts/pipeline/final_eval.py score`). No test-set
circuit is used here.

## Folders

| Path | What |
|---|---|
| `dev189_rule/` | Development set (189), rule mode (`final_eval.py run --mode rule`). `report.json` holds two runs: `dev_fix2` (rounds 1-2) and `dev_fix3` (round 3, short rails; the baseline). `runs.jsonl` and `config.json` belong to `dev_fix3`. Drawings are not kept; rerun to regenerate them. |
| `random10_claude/` | Claude mode (L1 + L2) on the 10 circuits of `../claude_l1l2_random10_2026-12-06/`, same settings: `inputs/`, `cases/<id>/` (layout, SVG, L1/L2 logs), `logs/`, `run_all.sh` (98 model calls, ~12 min), `report.json` (scores). |
| `random10_alessio/` | Alessio's original code (rule-mode L2, a copy of `members/alemarefanim/`) rerun on the same 10 circuits: pictures, layouts and the driver `alessio_drive.py` (run inside the copy). |
| `compare_random10.json` | Scores and L1 metrics of the four random10 groups below, per circuit and summed. |

## Summary

Development set 189, rule mode:

| Run | Delivered | Ordinary / label recovery | l2_rubric | SYM / GRP |
|---|---|---|---|---|
| Before PR #11 round 1 (commit `4e99786`) | 189 | 172 / 17 | 0.9736 | 8 / 28 |
| Baseline (`dev_fix3`) | 189 | 173 / 16 | 0.9741 | 7 / 23 |

Random10 (sums over the 10 circuits for crossings, bends, wire length and area):

| Metric | Alessio original | 2026-12-06 Claude | Baseline Claude | Baseline rule |
|---|---|---|---|---|
| l2_rubric (mean) | 0.9722 | 0.989 | 0.9999 | 0.978 |
| Crossings | 29 | 5 | 9 | 35 |
| Bends | 85 | 40 | 41 | 52 |
| Wire length | 1808 | 852 | 815 | 1593 |
| Area | 8452 | 7256 | 5807 | 10335 |

The extra crossings of the baseline Claude run against 2026-12-06 come from ag-1024, ag-734 and ag-376
(ag-376's one from compact placement; the other two arise in the Claude L1/L2 loop). Not yet resolved.

The comparison pages with the textbook figures stay local (the screenshots are not redistributed).
