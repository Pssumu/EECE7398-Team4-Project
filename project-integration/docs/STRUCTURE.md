# Project map: where code, workflow, results and reports are

Updated 2026-12-08. Chinese version: [STRUCTURE_CN.md](STRUCTURE_CN.md) (same content). Written for team members and their coding agents: read this
first to find a file, a result or a document. Paths are relative to `project-integration/` unless they
start with the repository root (`Final Project/`).

## 1. What is where, in one table

| You want | Go to |
|---|---|
| How to install and run | `README.md` ("Install", "Run the whole system", "L2 baseline", "L2 learned rules") |
| The pipeline code | `agents/` (entry: `agents/pipeline.py` `run_from_spice`) |
| Deliver one schematic | `scripts/delivery/deliver_schematic.py IN.sp --out DIR --optimize` (`--model` for Claude) |
| L2 rules and their history | `docs/L2_RULES_EN.md` / `docs/L2_RULES_CN.md`; full discussion `docs/L2_RULES_DISCUSSION_CN.md` |
| The learned-rule experiment | `docs/L2_AUTO_RULES.md` |
| Data split (development / test / rule pool) | `datasets/subsets/l2_rule_split.json` |
| Test-set results of L2 | `results/runs/final-2026-12-07/` (baseline), `results/runs/l2_auto_rules_2026-12-08/test_round3/` (learned rules, latest) |
| Development-set results of L2 | `results/runs/l2_baseline_2026-12-07/` |
| L1 results and pages | `results/*.html`, `results/*.json`, `results/runs/l1_*`, `results/runs/repro_2026-12-04_*` |
| Status report of all stages | `results/status_report.docx` |
| Work log and plan | `docs/PROGRESS.md`, `docs/DEVELOPMENT_PLAN.md` |
| Every change | `CHANGELOG.md` (newest first) |
| Tests | `tests/` (`python -m pytest tests`, no model calls, 622 tests) |
| Things not in the repository | section 7 |

## 2. Repository root (`Final Project/`)

```
README.md  AGENTS.md  CLAUDE.md   repository rules (maintained by Pssumu)
plans-and-ideas/  references/     plans and papers (maintained by Pssumu)
members/<github user>/            one folder per member; others' folders are read-only
project/                          the old shared codebase; kept, no longer developed
project-integration/              the main project: all development happens here
```

## 3. Workflow and the code behind each step

A SPICE netlist goes in, a verified schematic comes out. Code places, routes, measures and verifies;
agents (rule-based or Claude) only propose edits, and code gates decide what is kept.

| Step | What | Code |
|---|---|---|
| 1 | Parse SPICE into the netlist IR | `agents/spice.py`, `netlist_ir/` (the connectivity truth) |
| 2 | Structure: differential pairs, mirrors, stages, supplies | `agents/graph/`, `agents/rubric/structure_lite.py` |
| 3 | Initial placement (compact first, then normal spacing) | `agents/place/initial.py` |
| 4 | Routing, metrics, wire tidy | `agents/ye_render.py`, `circuitviz/`, `agents/loop/wire_tidy.py` |
| 5 | **L1**: readability (overlaps, crossings, long wires ...) | `agents/l1/` (`loop.py`; `rule_agent.py`, `model_agent.py`, `claude_agent.py`) |
| 6 | Verify: read the netlist back from the drawing | `agents/verify/` |
| 7 | **L2**: publication style by rules R1–R15 (+ learned rules if on) | `agents/loop/` (`loop.py`, `gate.py`, `rule_agents.py`), `agents/critic/`, `agents/refiner/`, `agents/judge/` |
| 8 | Render, accept (IR + SVG), deliver | `acceptance/`, `agents/delivery.py`, `circuitviz/` (ground symbols, short rails) |

Rules: `agents/rubric/rubric.yaml` (R1–R15, L1 and L2), `agents/rubric/l2_rules.yaml` (L2 overrides),
`agents/rubric/l2_rules.py` (merging and L2 scoring), `agents/rubric/checks.py` (code checks),
`agents/rubric/structural.py` (SYM/GRP). Model calls: `agents/llm/` (`split_guard.py` keeps test-set ids
out of every prompt).

### Two L2 experiments

| Experiment | Rules | How to run |
|---|---|---|
| **L2 baseline** (default) | hand-made `rubric.yaml` + `l2_rules.yaml` | nothing to set |
| **L2 learned rules** | baseline + `agents/rubric/l2_auto_rules.yaml` (50 rules learned from textbook figures) | `TEAM4_L2_AUTO_RULES=on` (or `=<file>`); `final_eval.py run --auto-rules on` |

The learned rules are **off by default**. Their code is `agents/rubric/l2_auto_rules.py` and
`scripts/l2_auto/learn_rules.py`; compare both on the same circuits with
`scripts/pipeline/compare_l2_experiments.py`. Details: `docs/L2_AUTO_RULES.md`.

### Scripts (run from `project-integration/`)

| Folder | Main scripts |
|---|---|
| `scripts/delivery/` | `deliver_schematic.py` (one circuit), `batch_schematics.py`, `run_batch.py` |
| `scripts/pipeline/` | `final_eval.py` (test-set evaluation: freeze / run / score), `compare_l2_experiments.py`, `check_l1*.py`, `check_judge.py`, `check_verify.py`, `verify_l1_claude_runs.py` |
| `scripts/l2_auto/` | `learn_rules.py` (learned-rule loop: select / run / status / prune) |
| `scripts/datasets/` | building the datasets, rule pool and split (`rule_pool_*`, `rule_split_*`, `to_spice.py`, ...) |
| `scripts/reports/` | review pages and reports from the results |

## 4. Data (`datasets/`)

| Path | What |
|---|---|
| `verified93/`, `razavi_cmos96/` | Development set: 189 circuits (netlist, SPICE in `spice/`, textbook figure) |
| `subsets/proto20.json`, `subsets/proto20/` | 20 development circuits for quick checks |
| `subsets/l2_rule_split.json` | Frozen split: `development` 189, `test` 56 (final evaluation only), `rule_pool` 401 (rules are learned only from these) |
| `subsets/final_eval_freeze.json` | Baseline freeze record `final-2026-12-07` (rule file hashes) |
| `subsets/l2_auto_freeze.json` | Learned-rule freeze records `auto-`, `auto2-`, `auto3-2026-12-08` |
| `rule_pool/` | Rule-pool metadata (`candidates.csv`, `audit.csv`, `pilot.csv`), `induction/` (hand induction from 24 figures), `checks/`, `auto_rules_ledger.json` (150 circuits used by the learned-rule loop, never reused) |
| `gallery-download/`, `SOURCES.md` | Where the circuits come from |

Test-set rule: do not open test-set figures or netlists, and do not tune code or rules on test results.
Use the development set or the rule pool.

## 5. Results (`results/`)

Each run has its own folder in `results/runs/`; old runs are never deleted. Folders with a README
explain themselves.

| Folder | What | Data | Headline |
|---|---|---|---|
| `runs/l2_auto_rules_2026-12-08/` | Learned L2 rules: batches 1–3 (`log.jsonl`, `rules_final.yaml`) and test rounds 1–3 (scores, anonymised similarity ratings) | rule pool (learning), test 56 | round 3: baseline 3.00 vs learned 3.02 similarity /5, no measurable gain |
| `runs/l2_baseline_2026-12-07/` | L2 baseline: dev 189 rule mode (`dev_fix3`), random10 Claude run, Alessio's code on random10, four-group comparison | development | dev 189: 173/16 delivered, l2_rubric 0.9741, SYM/GRP 7/23 |
| `runs/final-2026-12-07/` | L2 v1 test-set evaluation: three groups (main rule mode, new rule mode, new model mode + judge), prompt log, pair checks | test 56 | l2_rubric 0.900 / 0.933 / 0.941 |
| `runs/judge_calibration_2026-12-07/` | Calibration of the L2 pairwise judge on known-answer pairs | development | 19 of 20 pairs picked the original |
| `runs/repro_2026-12-04_l1_claude_proto20/`, `..._run2/` | Two reproductions of Alessio's L1 Claude result | proto20 | |
| `runs/l1_check_proto20/`, `runs/l1_claude_proto20/` | L1 runs per circuit: pictures (placed / L1 / L2) of the rule agent; pictures, sessions and tries of the Claude agent | proto20 | pages `results/l1_check_proto20.html`, `results/l1_claude_proto20.html` |
| `runs/l1_compare_2026-12-04/` | Two side-by-side L1 comparisons | development | |
| `runs/verify_l1_claude_runs/` | Independent correctness check of the three L1 Claude runs (`README_CN.md`) | proto20 | |
| `runs/integration_ir/` | IR integration check on 10 sample circuits (netlist, structure, layout, acceptance JSON) | samples | |
| `*.html`, `*.json` (top of `results/`) | L1-stage review pages (self-contained) and their data | proto20 | |
| `status_report.docx`, `report_figs/` | Status report of all stages | | |

Score fields used everywhere: *ordinary* = delivered without label recovery; `l2_rubric` = L2 score with
the baseline rules; SYM / GRP = symmetry / grouping faults (fewer is better).

## 6. Documents (`docs/`)

| File | What |
|---|---|
| `STRUCTURE.md` / `STRUCTURE_CN.md` | This map (English / Chinese) |
| `L2_RULES_EN.md` / `L2_RULES_CN.md` | L2 rules, how L2 uses them, every change and result (team summary) |
| `L2_AUTO_RULES.md` | Learned-rule experiment: design, how to run and compare, hooks, data, results |
| `L2_RULES_DISCUSSION_CN.md` | Full L2 discussion record |
| `L2_OPTIMIZATION_CN.md`, `L2_REFERENCE_STYLE.md` | Earlier L2 notes (optimisation and validation 2026-12-05; reference-inspired candidate selection) |
| `LOCAL_GROUND_SYMBOLS.md`, `LOCAL_SUPPLY_SYMBOLS.md` | Ground and supply symbol conventions |
| `DEVELOPMENT_PLAN.md`, `PROGRESS.md` | Plan and status per stage; work log |
| `MODEL_TESTING_EN.md` | Testing the model pipeline with a real Claude Code account on another computer |
| `ISSUES_CN.md`, the other `*_CN.md` guides | Known issues and Chinese guides |
| `contracts/`, `change_logs/` | Agreed formats; detailed logs per piece of work |

## 7. Not in the repository (and why)

The repository is public, so textbook figures and anything that shows them stay off GitHub. Model
caches stay local too. These exist only on the author's machine; ask Zhaoting for them.

| What | Why |
|---|---|
| Textbook figures `datasets/rule_pool/figures/`, `pairs/`; netlist cache `datasets/sources/` | Copyright; download scripts in `scripts/datasets/` |
| Team report on the learned rules (PDF, Chinese and English, with the 56 test circuits next to their textbook figures) | Contains textbook figures |
| Acceptance pages of the three learned-rule test rounds and of the drawing changes (HTML) | Contain textbook figures |
| Drawings of the learned-rule loop (`results/runs/l2_auto_rules_*/*/work/`) and its 518 per-iteration rule snapshots | Figures; snapshots are intermediate (the final file of each batch is in the repository) |
| `results/runs/final-2026-12-07_local/`, `claude_l1l2_random10_2026-12-06/`, `repro_2026-12-06_yaohui/`, `judge_calibration_2026-12-07/pictures/` | Contain textbook figures |
| `results/runs/llm_cache/`, `results/runs/llm_usage.jsonl` | Model caches |

## 8. Adding something

| New | Put it in |
|---|---|
| Code | the matching `agents/` subfolder; L2 rules in `agents/rubric/` |
| A script | `scripts/<group>/` |
| A run's results | `results/runs/<name>_<date>/` with an English README; no local paths, no textbook figures |
| A document | `docs/`, linked from `README.md` and from section 6 here |
| A test | `tests/test_*.py`, no model calls |
| A new experiment | off by default, switched on explicitly; its logic in its own module, shared files only get hooks that do nothing when it is off; its freeze records apart from the baseline's; show on dev 189 that the baseline is unchanged |
| Every commit touching `project-integration/` | an entry at the top of `CHANGELOG.md`; new folders in README "Layout" and here |

Changes reach GitHub only through a branch and a pull request.
