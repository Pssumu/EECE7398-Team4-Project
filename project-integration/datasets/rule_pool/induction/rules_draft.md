# L2 rule draft from the original textbook figures (pilot, 24 figures)

- Status: **revised after the Codex review** (run `20261206-200253-…-7f76e6`, verdict "needs changes";
  section 5). Observations re-judged; N1 narrowed. N1/N2 still wait for the paired comparison
  (our drawing vs the original), step 6.3.
- Decided (Zhaoting, 2026-12-06): **R14 follows the Razavi style in full: signal inputs and outputs as
  open circles, bias inputs and clocks as filled dots** (section 3.2), as an L2-only override.
- Sample: `datasets/rule_pool/pilot.csv` (rule pool only; picked by `scripts/datasets/rule_pilot_select.py`
  from metadata, seed 20261206): Allen-Holberg 5, Johns-Martin 5, Gray-Meyer 4, Razavi CMOS 5,
  Razavi RF 5; easy 12 / medium 7 / hard 5. An exploratory sample: its tier mix (hard 5/24) is not
  the pool's (42/401) or the test set's (4/56), so the counts below are descriptive only.
  Induced in a session that never opened a test figure.
- Evidence: `samples.csv` (figure list), `observations.csv` (24 figures x 21 candidate rules),
  `summary.md` (comply / decidable per rule and book; `scripts/datasets/rule_induction_summary.py`,
  which refuses duplicate, missing or unknown rows).
- Types (docs/L2_RULES_DISCUSSION_CN.md section 4): **A** code check + DSL fix (can move the gate),
  **B** wording only (guides the models), **C** wording + judge (needs the judge in delivery).

## 1. Existing rules: what the originals say

| rule | comply / decidable | books with a violation | verdict |
|---|---|---|---|
| R1 supply top, ground bottom | 23/23 | - | keep |
| R2 MOS upright, source to rail | 23/23 | - | keep (pass-switch exception: ag-790, ag-782, ag-750) |
| R3 signal flow left to right | 22/24 | Johns-Martin, Razavi RF | keep; two conditional visual hints (3.3) |
| R4 matched pairs mirrored, gates outward, tail on axis | 12/13 | Johns-Martin (ag-782) | keep |
| R5 stages left to right | 14/14 | - | keep |
| R6 branch = one column | 21/21 | - | keep |
| R7 auxiliary circuits on one side | 5/5 | - | keep |
| R8 feedback as a separate return path | 9/9 | - | **reword**: above or below (3.1) |
| R9 stage-boundary nodes named | 7/14 | Allen-Holberg, Johns-Martin, Gray-Meyer, Razavi RF | keep as **house style (Razavi 5/6, others 2/8)** (3.4) |
| R9G global nets as symbols or labels | 22/23 | Razavi CMOS (ag-320 bias stubs) | keep |
| R11 one bias line (same gate and source), one row | 8/8 | - | keep |
| R12 wiring conventions | 24/24 | - | keep; hops are a book style (3.5) |
| R13 compact | 24/24 | - | keep |
| R14 port styles, current rule (clocks open) | 13/22 | Johns-Martin, Gray-Meyer, Razavi CMOS, Razavi RF | replaced in L2 by R14L2 |
| R14L2 port styles, decided L2 rule (clocks filled) | 14/22 | Allen-Holberg, Johns-Martin, Gray-Meyer, Razavi CMOS, Razavi RF | **house style (Razavi)** (3.2) |
| R15 body by rule B + M1 | 22/22 | - | keep |

R9 and R9G were one row before the review; they are judged separately now (R9 = what the R9 check
scores; R9G = the "global nets as labels" half of the R9 text). R10 (looks like a textbook figure) is
not scored: every original passes it by definition.

## 2. New candidate rules

### N1. Cascaded transistor stages share one row (A candidate, L2 only; waits for the paired comparison)
- **Trigger (narrowed after review):** two adjacent stages where the earlier stage's output net drives
  the gate of the later stage's input device; both input devices have the same polarity and return to
  the same rail, directly or through a tail current source to that rail.
- **Rule:** those input devices sit on one row (`Placement.y` equal). A tie between two candidate
  rows goes to the row of the earlier stage.
- **Not applicable:** devices in one stage (two inputs of one stage, a latch pair sharing drains), a
  bias mirror, switches, abstract op-amps/buffers, stages of opposite polarity, a device stacked in
  one column with another compared device (R6 wins: ag-994 M5/M6 stay in one column, different rows).
  Complementary halves (N5) are compared within each half.
- **Evidence (5/5, three books):** ag-479 M1 -> M2 -> M3 and ag-569 M1 -> M4, ag-577 latch -> MUX
  (Razavi RF); ag-910 three stages (Gray-Meyer); ag-994 M1, M2 -> M5 (Allen-Holberg). No
  counter-example; no decidable case in Johns-Martin or Razavi CMOS.
- **Check:** pairs of adjacent stages from the netlist (driver output net = gate net of the next input
  device), not "the device nearest the rail" (that may be a load or a tail). Check and fix share one
  grouping function.
- **DSL / fix:** `ALIGN axis=row` on the later stage's input device to the earlier stage's row; matched
  pairs and R11 groups move as a whole or are anchors; candidates that lower R6 or R11 or break
  spacing are dropped before the gate.
- **Gate:** the gate compares to the L2 start layout (hard metrics no increase; wire length, bends,
  area +10% by default) and SYM/GRP to the current layout; R6/R11 have no per-rule guard, so the
  pre-filter matters. Record no-candidate / DSL refused / hard metric / soft metric / SYM-GRP /
  per-rule scores / formal acceptance per run.
- **Before coding:** step 6.3 (paired comparison) decides whether our placement already does this.

### N2. Output load right of its driver (A candidate, low priority)
- **Rule:** a load capacitor/resistor between an output net and a rail sits at or right of the column of
  the driving device's output pin.
- **Evidence (4/4, one figure per book):** ag-690 CL (JM), ag-161 CL (Razavi CMOS), ag-994 RL (AH),
  ag-881 RL (Gray). In ag-690 and ag-994 the load is right of the driver but left of the output
  circle, so the driver column is the reference.
- **Limits:** a resistive load may be an R6 series edge (moving it breaks the column, so exclude R6
  series edges); `MOVE` cannot give it its own ground symbol (that is a renderer choice,
  `circuitviz/local_ground.py`). Only if the development set shows misplaced loads.

### N3. Diode connection drawn as a short jumper beside the device (type B)
- 9/9, four books (ag-1023, ag-994, ag-1029, ag-947, ag-861, ag-189, ag-444, ag-563, ag-470). No length
  threshold and no DSL op for a jumper path: wording only; check what our router draws.

### N5. Complementary halves mirrored about a horizontal axis (type B)
- 2/2, two books: ag-320 (NMOS pair above, PMOS pair below, tails between; the folded cascode is not
  mirrored, Razavi CMOS); ag-881 (upper PMOS half and lower NMOS half, Gray). Limited to clearly
  complementary symmetric branches. SYM covers left-right mirrors only.

### Observations, not proposed
- **N4 one ground symbol per branch:** 16/18; ag-1023 (AH) and ag-782 (JM) share one ground on a bus.
  `LABELIZE` is not allowed on power and ground: a renderer choice.
- **Dashed boxes naming blocks:** ag-994 (AH), ag-577 (Razavi RF).
- **Cross-coupled pairs drawn with crossed diagonal wires:** ag-563, ag-577 (both Razavi RF).
- **R4 beats R13:** ag-444 routes M2's input wire around the pair to keep its gate outward.
- **Output at the top centre:** ag-577 (Dout between the crossed wires); recorded, not a rule.

## 3. Points for review

### 3.1 R8 wording (type C)
Above the forward path: ag-910, ag-790, ag-782 (one CI), ag-861, ag-1042 (D5), ag-796, ag-994 (Miller
C1/C2); below: ag-479 (RF), ag-782 (other CI), ag-1042 (D6 and the output-to-input return); along the
centre line: ag-881. ag-796's k2 below is feed-forward, not counted. Proposed L2 text: *"Feedback and
compensation paths drawn as a visible return path outside the forward path, above or below it,
bridging the stages they span. When several return paths run on the same side and span different
numbers of stages, the one spanning more stages runs farther out."* Local compensation across one
device, feed-forward and clamp paths are not return paths for this rule. R8 still has no code check
and no DSL op for wire paths: it counts only through the judge, which picks among candidates the
models propose.

### 3.2 R14 port styles: Razavi house style, clocks as filled dots (decided)
- Signal inputs/outputs as open circles: every book that draws circles; square pads (ag-479, ag-444)
  and bare text terminals (ag-910, ag-881) count as violations.
- Bias as filled dots: Razavi (ag-421). Johns-Martin uses open circles (ag-690, ag-782); ag-910's VBB is a
  labelled bar, not a port.
- Clocks: Razavi draws them filled in all three figures with clocks (ag-563, ag-569, ag-577);
  Allen-Holberg (ag-1042 Hold/Sample) and Johns-Martin (ag-750) draw them open.
- Implementation (step 6.2): an L2-only R14 check and `RuleRefiner._r14` share one target-style map
  (INPUT/OUTPUT -> open, BIAS/CLOCK -> filled); `style=None` and unknown roles are not scored, as today.
  Initial placement (shared with L1) stays as it is; L2 fixes clocks with `SET_PORT_STYLE`, which L1
  refuses. Control inputs named like Hold/Sample are not recognised as clocks by name today; left as
  is for now and listed as a known gap. Definition: *"House style (Razavi): signal inputs and outputs
  as open circles; bias inputs and clocks as filled dots."*

### 3.3 R3: two conditional visual hints (type B, no score change)
- Several differential inputs to one stage may all enter from below the input row (ag-782: both pairs).
- Inputs coming from another named block may enter from the side of that block (ag-577 "From Latch 2").
The R3 check is unchanged; if these hints should also change the score, an L2-only R3 override can
come later, once block membership and port identity are reliable.

### 3.4 R9: house style (Razavi)
Stage-boundary nodes named: Razavi 5/6 (X, Y, A, B), other books 2/8. Keep R9 as house style; the
check (stage-boundary nodes) is unchanged. Global nets as symbols or labels (R9G) hold in every book.

### 3.5 Crossing hops
Allen-Holberg (ag-994, ag-947, ag-1042) and Gray-Meyer (ag-910, ag-861, ag-924, ag-881) draw crossings
as hops; Johns-Martin and Razavi draw plain crossings. Both satisfy R12; a renderer choice.

### 3.6 Proposed L2 rule set
| id | change | type | when |
|---|---|---|---|
| R14 | L2-only override: clocks filled; "house style (Razavi)" | A, L2 only | step 6.2 |
| R9 | definition says "house style (Razavi)" | A (check unchanged) | step 6.2 (text) |
| R3 | two conditional hints (3.3) | B | step 6.2 (text) |
| R8 | reword (3.1) | C | text in 6.2; counts after the judge (6.5) |
| N3, N5 | new wording | B | step 6.2 (text) |
| N1 | new, narrowed | A, L2 only | after 6.3 decides |
| N2 | new, low priority | A, L2 only | only if 6.3 shows misplaced loads |

### 3.7 L2-only check registry (step 6.2)
Today `l2_score_all()` swaps weights only: the checks come from the shared `CHECKS`, which is also
L1's guard, and `score_all()` gives weight 1 to any registered check without a weight. Plan:
- `agents/rubric/l2_rules.py` keeps a registry of L2 check overrides and additions by id; the L2 score is
  shared `CHECKS` with the overrides applied, plus additions that are **enabled** (an L2 rule entry with
  that id); reuse the weighted mean of `score_all()`.
- One loaded L2 configuration per run feeds the L2 score, `RuleCritic`, `RuleRefiner` and the prompts.
- `CHECKS`, `rubric.yaml`, L1's `_default_score` and its guard stay byte-identical; tests pin L1
  per-rule scores and L1 layouts.
- Reports: keep `rubric` (old rule, history and L1 comparison) and add `l2_rubric` in
  `agents/delivery.py` and `scripts/pipeline/check_l1.py`, passed through to the batch summary.

## 4. Cost of the pilot
About 1k image tokens per figure (24k for the pilot), plus judging and writing the table.

## 5. Codex review (2026-12-06, run `20261206-200253-…-7f76e6`): what changed
Verdict "needs changes"; 16 findings. Applied in this revision:
- N1 overcounted (14/14 -> 5/5): same-row devices inside one stage, bias mirrors, switches and abstract
  blocks are now n/a; trigger narrowed (2.1).
- Re-judged: R8 (ag-994, ag-881 have visible return paths; ag-796 k2 is feed-forward; ag-1042 evidence),
  R11 (only same gate and same source: ag-782, ag-910, ag-563, ag-577, ag-861, ag-1042, ag-470 -> n/a),
  R14 (square pads ag-479, ag-444 -> violate; ag-910 VBB is a bar), R15 (ag-994 arrows are on the
  sources -> comply).
- R9 split into R9 / R9G; R14L2 added beside R14; N5 recorded for every figure.
- Summary script validates the table.
Deferred to step 6: the registry and R14 (6.2), the paired comparison (6.3), N1 trials and gate
logging (6.4), the judge in delivery incl. separate render outputs for the two candidates (6.5).
