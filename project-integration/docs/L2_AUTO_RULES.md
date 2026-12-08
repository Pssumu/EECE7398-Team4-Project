# Learned L2 rules

Two separate experiments share this code:

| Experiment | What it is | How it runs |
|---|---|---|
| **L2 baseline** | The hand-made L2 rules (`rubric.yaml` + `l2_rules.yaml`, merged to `main` by PR #13). | The default: `TEAM4_L2_AUTO_RULES` unset (or `off`). Behaviour and results are those of `main` `003226e`. |
| **L2 learned rules** | The baseline plus rules learned automatically from textbook figures, in a file of their own. | Switched on explicitly: `TEAM4_L2_AUTO_RULES=on` (the repository file) or `=<path>` (another learned rule file); `final_eval.py run --auto-rules on|FILE`. |

The learned rules sit beside the baseline rules and never replace or override them. The baseline
files (`rubric.yaml`, `l2_rules.yaml`), the freeze record `final-2026-12-07` and the baseline results
(`results/runs/l2_baseline_2026-12-07/`, `results/runs/final-2026-12-07/`) are not changed.

## Running and comparing

```bash
cd project-integration
# baseline (default)
PYTHONHASHSEED=0 ../.venv/bin/python scripts/delivery/deliver_schematic.py x.sp --out OUT --optimize
# learned-rule experiment
TEAM4_L2_AUTO_RULES=on PYTHONHASHSEED=0 ../.venv/bin/python scripts/delivery/deliver_schematic.py x.sp --out OUT --optimize
# both on the same circuits, scored the same way (development or rule-pool circuits only)
PYTHONHASHSEED=0 ../.venv/bin/python scripts/pipeline/compare_l2_experiments.py --out OUT --ids datasets/proto20/*.sp
```

`compare_l2_experiments.py` delivers both groups with `final_eval.py run`, then scores both twice with
the same structure analysis: with the **baseline rules** (comparable with every earlier baseline result)
and with the **baseline + learned rules**. Each score names the rules it used (`_scored_with` in the
report when learned rules score). Scores made with different rule sets are not comparable.

## Where the experiment touches the shared code

All learned-rule logic is in `agents/rubric/l2_auto_rules.py`. The shared files have only hooks, and
each hook does nothing while the experiment is off:

| Shared file | Hook | Off (baseline) |
|---|---|---|
| `agents/rubric/l2_rules.py` | `load_l2_rules()` merges the learned rules and `W<id>` weights; `l2_checks()` adds their checks | guarded by `auto_rules_enabled()`: returns main's rules and checks |
| `agents/loop/loop.py` | `soft_budget()`: the 25 % soft-metric allowance for learned-rule edits | `None`: the gate gets main's config and no `soft_ref` |
| `agents/loop/gate.py` | optional `soft_ref` argument | default `None` = `cur_metrics`, as before |
| `agents/loop/rule_agents.py` | RuleCritic puts SYM/GRP critiques first; RuleRefiner sends `A<n>` critiques to their primitive | ordering guarded by `auto_rules_enabled()`; baseline ids are never `A<n>` |
| `agents/llm/split_guard.py` | experiment freeze records are looked up in their own file | experiment records are refused; baseline records checked as before (and refused if the experiment is on) |
| `scripts/pipeline/final_eval.py` | `run --auto-rules`, `score --auto-rules`, `freeze` writes experiment records to `l2_auto_freeze.json` | without the flag / switch: main's behaviour and output format |
| `scripts/delivery/deliver_schematic.py` | `--no-l2` (L1 only, the loop's baseline drawing) | flag not given: unchanged |

Checked on 2026-12-08: with the experiment off, the 189 development circuits in rule mode give the
same delivery, l2_rubric and SYM/GRP per circuit as `dev_fix3` in
`results/runs/l2_baseline_2026-12-07/dev189_rule/report.json`, and the same layout, SVG and L1/L2 logs
as the code of `main` `003226e` (only timings and output paths differ). The test suite runs on the
baseline by default; `tests/test_l2_auto_rules.py` switches the experiment on where it needs it.

## Data

The loop learns only from the 401 rule-pool figures (`datasets/subsets/l2_rule_split.json`,
`rule_pool`). It never reads the development set (189) or the test set (56); `split_guard` refuses
test-set ids in every prompt and the loop checks each circuit against the split.

## Files

| File | Role |
|---|---|
| `agents/rubric/rubric.yaml`, `agents/rubric/l2_rules.yaml` | Base rules R1–R15 plus the L2 overrides. **Unchanged.** |
| `agents/rubric/l2_auto_rules.yaml` | The learned rules A1, A2, ... Written by the learning loop. |
| `agents/rubric/l2_auto_rules.py` | Check primitives used by the learned rules: a code check plus edit proposals for each. Also loading, validation and writing. |
| `scripts/l2_auto/learn_rules.py` | The learning loop: `select`, `run`, `status`. |
| `datasets/rule_pool/auto_rules_ledger.json` | Which rule-pool circuits the loop has used (batch-1, batch-2). A circuit listed here is never selected again. |
| `results/runs/l2_auto_rules_2026-12-08/` | Batches 1-3 (`log.jsonl`, `rules_final.yaml`) and the three test rounds; see its README. The loop also writes a rule snapshot after each iteration (`rules/`) and drawings (`work/`); only the final snapshot of each batch is kept in the repository, the rest stays local. |
| `datasets/subsets/l2_auto_freeze.json` | Freeze records of the experiment (`auto-`, `auto2-`, `auto3-2026-12-08`): the baseline rule hashes plus the learned rule file. Apart from the baseline's `final_eval_freeze.json`. |

## How the learned rules enter L2

- `load_l2_rules()` returns the base rules first, then the learned rules. Learned ids (`A<n>`) can
  never reuse a base id.
- `l2_checks()` adds one check for each learned rule that names a primitive. Those checks count in
  the L2 score with the rule's weight, so the critic, refiner, gate and judge treat both sets alike.
- `RuleRefiner` sends a violation of a learned rule to that rule's primitive, which proposes the
  candidate edits.
- In model mode, rule texts reach the critic, refiner and judge prompts through `rules_text()`,
  as before.
- A learned rule without a `check` is **text only**. It guides the models but cannot get an edit
  accepted on its own.
- Gate: edits proposed for a learned rule may grow the soft Level 1 metrics (wire length, bends,
  area) by up to 25 % (`AUTO_SOFT_TOLERANCE`, the same limit as the L1 gate) over the L2 start
  instead of 10 %. Only rules that are switched on get this. Hard metrics, connectivity, SYM and
  GRP stay strict. Once such an edit is accepted, later edits keep their 10 % over the level it
  reached, but no edit takes the soft metrics more than 25 % over the start. Why: a learned convention such as "exchange the two
  branches so that the input is on the left" moves several devices at once, and with only 10 % it
  was refused (wire length 63 -> 70 on a 4-transistor circuit). With learned rules switched off,
  the gate behaves exactly as before.
- Unset or `TEAM4_L2_AUTO_RULES=off` runs the baseline alone. `TEAM4_L2_AUTO_RULES=on` uses the
  repository file, `=<path>` a different learned rule file. `learn_rules.py` always switches the
  experiment on for itself.

## L2 weight adjustments (from batch-2)

Zhaoting allowed small changes to the L2 scoring (2026-12-08); Level 1 is not to change. The learned
rule file may hold entries `W<base id>` (for example `WR13`, weight 0.75). Each one sets that base
rule's weight **in the L2 score only**. Limits:

- only base rules with a code check (R1–R7, R9, R11–R15);
- weights stay within 0.5–1.5 and change by at most 0.25 per edit;
- at most 5 base rules are adjusted;
- one circuit gives one vote per rule.

`rubric.yaml` and `l2_rules.yaml` stay as they are. Level 1 scores with `rubric.yaml` alone
(`agents/l1/loop.py` `_default_score`), so it is unaffected. With `TEAM4_L2_AUTO_RULES=off` the
adjustments are off too, so the base-rule score stays comparable. The vision agent proposes an
adjustment with the action `reweight`.

## Primitives

| Primitive | Parameters | Fix proposed |
|---|---|---|
| `port_side` | role, side | Move the port to that edge, or exchange its branch with the outermost matching column (then also move the port). |
| `port_lead` | role, max_length | Move the port next to its pin. |
| `port_level` | role | Move the port onto its pin's row or column. |
| `passive_orientation` | kind, connection, orientation | Rotate the part. |
| `pair_gap` | min_gap, max_gap | Move the two halves of a matched pair apart or together. |
| `mirror_reference_side` | side | Exchange the whole branches, or only the two devices. |
| `stack_pitch` | min_pitch, max_pitch | Respace the cascode stack. |
| `row_gap` | min_gap, max_gap | Shift the right-hand part of the drawing. |
| `bias_side` | side | Move the bias group to that side. |
| `port_style` | role, style | Set the port style. |
| `label_role` | role | Replace the net's wire with name labels. |
| `name_role` | role | Add a name label. |
| `gate_toward_port` | role | Flip the transistor. |
| `aspect` | min_ratio, max_ratio | None (score only). |

The vision model chooses the primitives and their parameters, the weights and the wording. The
code does the drawing. A convention that no primitive can express can only be learned as a
text-only rule.

## The learning loop

1. `select --n 50 --seed 7398 --batch batch-1` draws 50 rule-pool circuits, stratified by book.
   It takes only circuits that nothing has used before: not the 24 pilot circuits and not any
   circuit in the ledger. Each netlist must draw the same circuit as its figure, by the same test
   as `rule_pair_compare.py`. The 50 circuits are marked in the ledger.
2. `run --batch batch-1` takes each circuit in turn and runs at most 3 iterations:
   - Draw the circuit with code in rule mode. Iteration 1 is the L1 output (`deliver_schematic.py
     --no-l2`), which serves as the baseline. Later iterations are L1 + L2 with the current rules.
   - A vision Claude call (`agents/llm/claude_cli.py`, Opus) sees `picture1`, the textbook
     original, and `picture2`, our drawing. It also gets the netlist facts, the base rules (marked
     as already implemented) and the learned rules. For each learned rule it gets that rule's score
     on `picture2` and what L2 did with its violations: fixed them, or which gate step refused the
     edits. The call lists the differences, rates the similarity from 1 to 10, and proposes at
     most 3 edits: add, modify, confirm or remove.
   - The edits are validated and written to `l2_auto_rules.yaml`. A circuit is one vote: it adds at
     most 1 to a rule's support, and it can remove or weaken a rule at most once. A rule with
     support 3 or more is only weakened by one figure, never removed. An add identical to an
     existing rule counts as a confirmation.
   - The iteration ends early when the call reports convergence or when nothing changed.
   - Every edit that changes the drawing is checked by drawing the circuit again: by the next
     iteration, or by an extra delivery after the last one. If the circuit can no longer be
     delivered, the edit is reverted.
   - Harm check (from batch-3): when the vision call rates a drawing lower than the previous one,
     the rule edits that drawing used are undone. The next prompt says so. In batch-2, all 12
     drops and all 4 gains were one step, and drops outnumbered gains, so a drop counts as harm.
   - Robustness: the loop pins one rule file for reading, scoring, drawing and writing. It refuses
     to run when `TEAM4_FINAL_EVAL` is set, and checks again that every circuit is in the rule
     pool and not in the test set. It holds a lock, so only one run of a batch goes at a time. The
     rule file and the ledger are replaced atomically. Before each circuit, the rule file is saved
     to `rules/start_<id>.yaml`, so an interrupted circuit restarts from the rules it began with.
3. Every circuit uses the rules as they stand at that moment, so later circuits refine what
   earlier ones taught.
4. `prune --since batch-N --apply` (from batch-3) removes the learned rules that were already
   there when batch N started and still have support 1 after it: a whole batch of figures never
   confirmed them. Weight entries are kept. This keeps the file small and frees room under the
   50-rule cap.

In L2, critiques for symmetry and grouping faults always come before rule critiques. A learned
rule can weigh up to 3, so its critiques could outrank a symmetry fault and use up the rounds
(ag-1010 in the batch-2 test). Base rules weigh at most 1.5, below every structural critique, so
the base-only behaviour does not change.

The split guard refuses test-set ids in every prompt. The loop only reads rule-pool figures.

## Test

The test runs the 56 held-out test circuits in rule mode with `final_eval.py run --auto-rules`:
once with `off` (the base rules on the current code) and once with the learned rule file. For the
second run, the file is copied into the results folder and its sha256 is recorded, so the whole
group uses one version. `final_eval.py score` uses the base rules alone unless `--auto-rules FILE`
is given, so the numbers are comparable with the 2026-12-07 results. The comparison measures
learned rules + their gate allowance against the base rules; the allowance applies only to
learned-rule edits, so the two are one mechanism. The
agents never see the originals. The originals are used only at the end, when a separate rater
scores the similarity. The rater gets the anonymised drawings in a random order and does not know
which group produced which drawing. The comparison report holds textbook figures, so it stays
local.

### Results

- Batch-1 (30 rules): `results/runs/l2_auto_rules_2026-12-08/test_round1/README.md`.
- Batch-2 (50 rules + 4 weight adjustments): `results/runs/l2_auto_rules_2026-12-08/test_round2/README.md`.
  Neither batch gave a measurable similarity gain over the base rules. The batch-2 test also found
  that learned-rule critiques can crowd out the base symmetry repair (ag-1010). Repairing SYM/GRP
  faults first is the next change.
- Batch-3, after that fix, the harm check and pruning: `results/runs/l2_auto_rules_2026-12-08/test_round3/README.md`.
  The SYM regression is gone and learning is steadier. Similarity is still level with the base rules.
