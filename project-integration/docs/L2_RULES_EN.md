# L2 rules and changes (2026-12-07)

A summary for the team: which rules L2 uses now, how it uses them, and what changed from Alessio's original code. The full discussion is in [L2_RULES_DISCUSSION_CN.md](L2_RULES_DISCUSSION_CN.md) (Chinese).

## 1. How L2 uses the rules

| | L1 | L2 |
|---|---|---|
| Rule files read | `agents/rubric/rubric.yaml` | `rubric.yaml` plus `agents/rubric/l2_rules.yaml`, merged by id |
| Role of the rule score | Guard only: the total may drop by at most 0.02 (`--objective score` is optional) | Optimization target (`l2_rubric` in reports) |
| Scoring checks | `CHECKS` in `checks.py` | `l2_checks()` = `CHECKS` + L2 overrides (only R14 now) + L2 additions (none yet) |

**Merge.** If an id in `l2_rules.yaml` also exists in `rubric.yaml`, only the fields given replace the old ones; the rest are kept. A new id is added. It is scored only if it has a code check; otherwise it only guides the models. L1 never reads this file, so changing L2 rules cannot move the L1 guard.

**Three kinds of rule**

- **A**: a code check plus a DSL fix. A change in its score can make an edit accepted.
- **B**: wording only. It goes into the prompts and guides the critic, refiner and judge.
- **C**: needs a look at the picture, so it needs the judge.

**Gate for accepting an edit**, checked in order:

1. Connectivity must not break.
2. Structural correctness (SYM/GRP, `structural.py`, not part of the score) must not get worse.
3. L1 metrics must not get worse.
4. If all three hold, the edit is accepted when SYM/GRP violations drop or the rule score rises.

When two candidates tie, model mode can add `--judge`: a model looks at both pictures and decides (at most 10 comparisons). The judge only breaks ties; it never overrides the score. Calibration: 19 of 20 correct, and it never picked a broken drawing.

## 2. Current rules

All of R1–R15 have weight 1.0. "Scored" means there is a code check.

| id | Rule | Scored | Changed in L2 |
|---|---|---|---|
| R1 | Supply on top, ground at the bottom | yes | |
| R2 | MOS upright, PMOS source up, NMOS source down, PMOS above NMOS in a branch | yes | |
| R3 | Signal flow left to right; differential ports mirrored | yes | |
| R4 | Matched structures symmetric about one axis, tail centred on the rail side | yes | |
| R5 | Stages grouped and ordered left to right | yes | |
| R6 | Each branch stacked as one vertical column | yes | wording (Yaohui's) |
| R7 | Auxiliary circuits grouped on one side, bias nets labelled | yes | |
| R8 | Feedback and compensation as a separate visible return path | no (B) | |
| R9 | Global and distant nets as labels; important nodes named | yes | |
| R10 | Looks like a textbook figure, building blocks recognisable | no (C) | |
| R11 | Devices on one bias line share a row | yes | |
| R12 | Wiring conventions (no four-way joins, no ambiguous touches, equal input leads) | yes | |
| R13 | Compactness (area use, spacing, no long wires, aspect ratio) | yes | wording (Yaohui's) |
| R14 | Port styles | yes | wording and check: Razavi style |
| R15 | Body connections drawn only when not to the single default rail | yes | check fixed (B+M1 rule) |

**The three L2 overrides** (`l2_rules.yaml`):

- **R6**: Stack the devices of each current branch, including series current sources and cascodes, in one vertical column. Prefer the alignment that keeps connected branches close and wires short. Capacitors and horizontal pass switches are not branch columns. The check is unchanged; the wording only guides the models.
- **R13**: Compact and legible. Keep connected parts close, with clear space for device and net names. Avoid long wires across empty space, but keep the circuit structure recognizable. Aspect ratio is normally at most about 3.5, but legibility and connectivity come first. The check is unchanged; the wording only guides the models.
- **R14**: Razavi house style. Signal inputs and outputs are open circles; bias inputs and clocks are filled dots. The evidence is rule-pool figures ag-563, ag-569 and ag-577. `rubric.yaml`'s R14 still counts clocks as open, for L1. L2 scores R14 with its own check, `L2_CHECK_OVERRIDES["R14"]`.

**The environment variable `TEAM4_L2_RULES`** points L2 at another rule file, for comparison runs.

## 3. Rule-level changes (L2 v1, PRs #6–#10)

In order:

1. **A separate L2 rule file.** Added `l2_rules.yaml` and `l2_rules.py`. L1 reads only `rubric.yaml`, so L2 rule changes leave the L1 guard alone. R6 was the pilot.
2. **Fixes to `rubric.yaml`.** The R15 check now uses the B+M1 rule (the refiner fix changed with it). The R6 and R13 wording moved to the L2 file.
3. **A frozen dataset split.** Dev 189, test 56, rule pool 401 (`l2_rule_split.json`). `split_guard` blocks accidental use of the test set.
4. **Rules induced from the rule pool.** We studied 24 textbook figures from the rule pool. Results:
   - R14 became the Razavi style (clocks filled);
   - two candidates (N1, N2) lacked evidence and were deferred; N3 and N5 were noted but not made into rules.
5. **An L2 check registry.** Added `l2_checks()`, the R14 L2 override, and `l2_rubric` in reports.
6. **A structural fix for differential-pair ports and tails** (`diff_pair_port_tail`). Codex passed it in review round 5.
7. **A calibrated judge.** It breaks ties only, with at most 10 comparisons.
8. **Port-label reach checks** and label recovery from the final layout (`--recover-congestion`).
9. **Final test-set evaluation with the rule files frozen** (56 circuits):

| Group | l2_rubric | Ordinary delivery | SYM violations | D6 visual score |
|---|---|---|---|---|
| main, rule mode | 0.9002 | 39 | 31 | 2.57 |
| new code, rule mode | 0.9326 | 49 | 1 | 3.05 |
| new code, model + judge | 0.9410 | 50 | 1 | 3.43 |

The model-mode rerun of main is paused, so that row is still missing.

## 4. Drawing changes (PR #11, after the rules were frozen)

These are **drawing changes, not rule changes**: `rubric.yaml` and `l2_rules.yaml` are untouched, and so is scoring. Everything was validated on dev 189 and proto20. No code was tuned on test-set results.

**Symbols**

- MOS transistors in textbook style, with source arrows. BJT symbols scaled to match.
- Every ground drawn as a local ground symbol, instead of a wire to one long ground rail.

**Placement**

- Compact spacing first (`COLUMN_GAP=2, GROUP_GAP=2`, spacing computed per row). If that delivers nothing, rerun with normal spacing.
- R, C and L parts with both ends on internal nodes lie flat, so they join in a straight line (e.g. R0 in ag-92).
- Gate and base port leads shortened from 3 grid units to 1.
- One port per bias line, in textbook style: one port on the left, with a wire across the columns. If another device of the same row sits between the two transistors, the pair keeps two ports, so no wire crosses the whole drawing. Clocks are never merged.
- A single-column tail sits at the midpoint of the bar above it.

**Wiring and delivery**

- Device names placed beside their device again. Before, the clash check treated the whole device box as an obstacle and pushed names far away (ag-120).
- `wire_tidy`: opens same-net loops, and turns bar-plus-wire joins into T shapes.
- Supply rails trimmed to just past their contacts (`rail_trim.py`, `--short-rails` on by default). A trim may not add a text clash.

**Dev 189 results** (rule mode)

| Metric | Before round 1 (new symbols and compact placement already in) | After round 1 | After rounds 2 and 3 |
|---|---|---|---|
| Delivered | 189/189 | 189/189 | 189/189 |
| Ordinary / label recovery | 172/17 | 173/16 | 173/16 |
| l2_rubric | 0.9736 | 0.9731 | 0.9741 |
| SYM / GRP violations | 8/28 | 7/23 | 7/23 |
| Same-net loops | — | 26 | 0 |
| Repeated non-clock ports | — | 22 | 16 |

Round 1 shrank the median area to 0.90 of its earlier value. All 178 supply rails got shorter, with a median length of 0.62 of before. All 602 tests pass.

**Random10 comparison** (10 random circuits, the same set as the 12-06 report)

| Metric | Alessio original | 12-06 Claude mode | Current Claude mode | Current rule mode |
|---|---|---|---|---|
| l2_rubric | 0.9722 | 0.989 | 0.9999 | 0.978 |
| Crossings | 29 | 5 | 9 | 35 |
| Bends | 85 | 40 | 41 | 52 |
| Total wire length | 1808 | 852 | 815 | 1593 |
| Area | 8452 | 7256 | 5807 | 10335 |

Current Claude mode delivered all 10 as ordinary deliveries, using 98 model calls. Crossings rose from 5 to 9, in three circuits:

- in ag-376, the one extra crossing comes from compact placement;
- in ag-1024 and ag-734, the initial layout has the same crossings with or without compact spacing, so the gap arises during Claude's L1/L2 optimization.

## 5. Known gaps and open questions

1. R8 (feedback path) and R10 (textbook look) have no code check. They rely on prompt wording and the judge.
2. Should the deferred candidates (N1, N2) go into L2?
3. Finding the cause of the extra Claude-mode crossings needs a `--no-compact` rerun of the three circuits, about 45 model calls.
4. Should we run Claude mode on all of proto20 (about 200–300 model calls)?
5. The model-mode rerun of main is paused, so the test table lacks that row.
6. The content of PRs #6–#11 is merged into main as the L2 baseline (branch `zhaoting/l2-baseline`).

## 6. Base implementation (human made)

As of 2026-12-08, everything in sections 2–4 above is the **L2 base implementation**, made by humans. A rule file that an agent updates on its own sits next to the base implementation. Agents do not edit the base implementation.

**The base implementation consists of**

| Part | Location | Origin |
|---|---|---|
| Shared L1 rules R1–R15 | `agents/rubric/rubric.yaml` | Written by the team from the development set; R15 later fixed to the B+M1 rule |
| L2 rule file | `agents/rubric/l2_rules.yaml` | R14 Razavi style: induced from 24 rule-pool textbook figures; R6 and R13 wording: by Yaohui |
| L2 scoring checks | `agents/rubric/l2_rules.py` (R14 override) | Changed together with R14 |
| Drawing conventions (in code, always on) | PR #11 drawing code (section 4) | Raised by Zhaoting after reviewing the output drawings, implemented by Claude |

**Why `l2_rules.yaml` carries no "base implementation" comment.** Its sha256 is recorded in `datasets/subsets/final_eval_freeze.json` (frozen version `final-2026-12-07`). Any edit, even to a comment, breaks the freeze check, and the test-set results could no longer be reproduced. So the label lives here and the file stays as it is.

**The automatic rule file** (built in a separate conversation, see PR #12 `zhaoting/l2-auto-rules`; outside the scope of this document; how it works now: [L2_AUTO_RULES.md](L2_AUTO_RULES.md)):

- It goes in `agents/rubric/`, next to `l2_rules.yaml`.
- An agent updates it; the base implementation stays untouched.
- How it merges, whether it may override the base, which data it learns from and when its rules take effect: see PR #12.
