# Changelog: shared project (`project/`)

`project/` is the team's shared, first-version codebase. It started as a copy of Alessio's work
(`members/alemarefanim/`, commit `d35ba50`, 2026-12-02). Anyone on the team may change it, but **every
change must be logged here**.

`members/alemarefanim/` stays as Alessio's personal original. Do not edit it to change the shared project.

## Rules

1. `git pull` before you start and before you push.
2. Every commit that touches `project/` adds an entry at the **top** of the log below, in the same commit.
3. One entry per change: date, your name, what changed and why, and the files touched.
4. Big or breaking changes (IR format, interfaces between stages, file layout): tell the team first.
5. Run the tests before you push: `cd project && python -m pytest tests`.

Entry template:

```
### YYYY-MM-DD · Your Name
- What changed and why.
- Files: `agents/...`, `tests/...`
```

## Log

### 2026-12-06 · Zhaoting Zhou: local-path fixes (PR #3, merged 2026-12-12)
- Claude L1 sessions (`results/runs/*/<id>_session.json` and the cache) are now stored with this checkout's path written as `<repo>`; the 53 Windows paths of one machine in Alessio's `results/runs/l1_claude_proto20/` sessions were rewritten the same way (`<repo>/project-integration/results/runs/...`, where the pictures are now). Only path strings changed.
- `scripts/pipeline/diff_parsers.py --out` is now relative to the current directory (it was joined to the project folder, so a relative path wrote into `project-integration/`); the default is unchanged.
- `scripts/reports/make_repo_bundle.py` parses its arguments: `--help` printed nothing and copied the project into a folder named `--help`; a relative OUT_DIR is resolved from the current directory.
- Files: `agents/l1/claude_agent.py`, `scripts/pipeline/diff_parsers.py`, `scripts/reports/make_repo_bundle.py`, `tests/test_local_paths.py`, `results/runs/l1_claude_proto20/*_session.json`. Tests: 563 passed; after merging into the final main: 626 passed.

### 2026-12-12 · Zhaoting Zhou (with Claude Code)
- Final sync after the report: commit three run folders that were only on the local machine.
  `results/runs/claude_l1l2_random10_2026-12-06/` (Claude L1+L2 on 10 random circuits: inputs, cases, logs,
  scripts), `results/runs/judge_calibration_2026-12-07/pictures/` (our own original/broken renders used to
  calibrate the judge) and `results/runs/repro_2026-12-06_yaohui/` (reproduction of Yaohui's 1edd830 vs 497769a).
  The random10 textbook reference figures and the HTML page that embeds them stay local (`.gitignore`).
  Results only; no code change.
- Files: `results/runs/claude_l1l2_random10_2026-12-06/`, `results/runs/judge_calibration_2026-12-07/pictures/`,
  `results/runs/repro_2026-12-06_yaohui/`, `.gitignore`

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- Chinese version of the project map, `docs/STRUCTURE_CN.md` (same content as `docs/STRUCTURE.md`);
  both link each other and README links both. Documentation only.
- Files: `docs/STRUCTURE_CN.md`, `docs/STRUCTURE.md`, `README.md`

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- Project map for team members and their agents: `docs/STRUCTURE.md` lists the workflow and the code of each
  step, the two L2 experiments, data, every results folder with what it holds and its headline number,
  the documents, what is kept outside the repository (textbook figures, reports and pages that show them,
  model caches) and where new things go. README links it at the top and in "Layout". Documentation only.
- Files: `docs/STRUCTURE.md`, `README.md`

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- L2 baseline and learned rules become two separate experiments. The baseline (main `003226e`) is the
  default; the learned rules run only when switched on (`TEAM4_L2_AUTO_RULES=on` or `=<file>`,
  `final_eval.py run --auto-rules on|FILE`). Previously they were on unless set to `off`.
- Learned-rule logic moved into `agents/rubric/l2_auto_rules.py` (`merge_auto_rules`, `SoftBudget` /
  `soft_budget`, freeze helpers). The shared files keep small hooks that do nothing while the experiment
  is off: `l2_rules.py`, `loop/loop.py`, `loop/gate.py` (`soft_ref`), `loop/rule_agents.py` (SYM/GRP-first
  ordering now only in the experiment), `llm/split_guard.py`, `final_eval.py` (baseline `config.json` and
  report format as main), `deliver_schematic.py --no-l2`. `learn_rules.py` switches the experiment on for
  every subcommand. `tests/conftest.py` removed (the baseline is now the default).
- Experiment freeze records moved to `datasets/subsets/l2_auto_freeze.json`; `final_eval_freeze.json` is
  back to main's (baseline only). A baseline record is refused with the experiment on, an experiment record
  with it off.
- New `scripts/pipeline/compare_l2_experiments.py`: delivers both experiments on the same circuits and
  scores both with the baseline rules and with baseline + learned rules.
- Results reorganised into `results/runs/l2_auto_rules_2026-12-08/` (batch-1..3 `log.jsonl` +
  `rules_final.yaml`, `test_round1..3/`, README); the other 518 per-iteration rule snapshots stay local.
- Baseline check, experiment off: dev 189 rule mode matches `dev_fix3` of
  `results/runs/l2_baseline_2026-12-07/` circuit by circuit (173/16, l2_rubric 0.9741, SYM/GRP 7/23), and
  layouts, SVGs and L1/L2 logs equal those of main's code. Tests: 622 passed (602 of main + 20).
- Files: `agents/rubric/l2_auto_rules.py`, `agents/rubric/l2_rules.py`, `agents/loop/{loop,gate,rule_agents}.py`,
  `agents/llm/split_guard.py`, `scripts/pipeline/{final_eval,compare_l2_experiments}.py`,
  `scripts/l2_auto/learn_rules.py`, `datasets/subsets/{final_eval_freeze,l2_auto_freeze}.json`,
  `tests/test_l2_auto_rules.py`, `tests/conftest.py`, `docs/L2_AUTO_RULES.md`, `docs/L2_RULES_{CN,EN}.md`,
  `README.md`, `.gitignore`, `results/runs/l2_auto_rules_2026-12-08/`.

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- Learned L2 rules, fixes and batch-3. RuleCritic puts SYM/GRP critiques before every rule critique,
  so a heavy learned rule can no longer use up the rounds (ag-1010). The learning loop undoes the rule
  edits a drawing used when that drawing is rated less similar than the previous one. `learn_rules.py
  prune` removes rules still at support 1 after a whole batch (7 removed). Batch-3: 50 more circuits
  (150 used), 7 rules added, 50 rules total. Freeze `auto3-2026-12-08`.
- Test set (rule mode, seven groups re-rated): base only 3.00, batch-1+2 3.02, batch-1..3 3.02, no SYM
  regression. Details: `results/runs/l2-auto-rules/test-auto3-2026-12-08/README.md`.
- Files: `agents/loop/rule_agents.py`, `scripts/l2_auto/learn_rules.py`, `agents/rubric/l2_auto_rules.yaml`,
  `datasets/rule_pool/auto_rules_ledger.json`, `datasets/subsets/final_eval_freeze.json`,
  `tests/test_l2_auto_rules.py`, `docs/L2_AUTO_RULES.md`, `results/runs/l2-auto-rules/`.

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- Learned L2 rules, batch-2: 50 more unused rule-pool circuits (seed 73982, ledger now 100), rules
  modified and extended in place to 50 (the cap). The loop may now also adjust a base rule's weight in
  the L2 score (`W<id>` entries, 0.5-1.5, step 0.25, at most 5; never Level 1). The result: R13, R6
  set to 1.5 and R12, R14 set to 1.25. Freeze `auto2-2026-12-08`.
- Test set (rule mode, all six groups re-rated): similarity 3.04 with batch-1+2 rules vs 3.02 batch-1
  only and 3.07 base only. Details and a known SYM-priority issue are in
  `results/runs/l2-auto-rules/test-auto2-2026-12-08/README.md`.
- Files: `agents/rubric/l2_auto_rules.{py,yaml}`, `agents/rubric/l2_rules.py`, `scripts/l2_auto/learn_rules.py`,
  `datasets/rule_pool/auto_rules_ledger.json`, `datasets/subsets/final_eval_freeze.json`,
  `tests/test_l2_auto_rules.py`, `docs/L2_AUTO_RULES.md`, `results/runs/l2-auto-rules/`.

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- Learned L2 rules: a second L2 rule file (`agents/rubric/l2_auto_rules.yaml`), peer of the hand-made
  rules, which stay unchanged as the base implementation. 14 check primitives with edit proposals
  (`agents/rubric/l2_auto_rules.py`); learned rules enter `load_l2_rules`/`l2_checks` and `RuleRefiner`;
  their edits get a 25 % soft-metric budget over the L2 start. `TEAM4_L2_AUTO_RULES=off` = base only.
- Learning loop `scripts/l2_auto/learn_rules.py`: 50 unused rule-pool circuits (ledger
  `datasets/rule_pool/auto_rules_ledger.json`), up to 3 iterations each of draw (L1 baseline, then
  L1+L2) -> vision Claude comparison with the textbook figure -> rule edits. 30 rules learned.
- `deliver_schematic.py --no-l2`; `final_eval.py run --auto-rules` (pinned copy + hash), `score` uses
  the base rules by default; freeze `auto-2026-12-08` covers the learned rule file.
- Test set (rule mode): similarity 2.88 with learned rules vs 2.91 base only (21/56 drawings
  differ); details in `results/runs/l2-auto-rules/test-auto-2026-12-08/README.md`.
- Codex review (12 findings) fixed before the final learning run. Docs: `docs/L2_AUTO_RULES.md`.
- Files: `agents/rubric/l2_auto_rules.*`, `agents/rubric/l2_rules.py`, `agents/loop/{loop,gate,rule_agents}.py`,
  `agents/llm/split_guard.py`, `scripts/l2_auto/`, `scripts/pipeline/final_eval.py`,
  `scripts/delivery/deliver_schematic.py`, `tests/test_l2_auto_rules.py`, `tests/conftest.py`.

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- L2 baseline for main: the L2 rule work (PRs #6-#10) and the textbook drawing changes (PR #11) become the
  usable baseline. README gains an "L2 baseline" section (rules, data split, commands, delivery defaults)
  and its layout list names the new rule, dataset and result files; the L2 rules summary drops "unmerged".
- Results of the baseline kept in `results/runs/l2_baseline_2026-12-07/`: dev 189 rule-mode scores, the
  random10 Claude run (inputs, cases, logs, scores, run script), Alessio's original code rerun on random10,
  and the four-group comparison. Local paths removed; pictures with textbook figures stay local.
- No code change. Tests: 602 passed.
- Files: `README.md`, `docs/L2_RULES_CN.md`, `docs/L2_RULES_EN.md`, `results/runs/l2_baseline_2026-12-07/`

### 2026-12-08 · Zhaoting Zhou (with Claude Code)
- L2 rules summary, section 6: the current L2 rules (rubric.yaml, l2_rules.yaml, the R14 check and the
  PR #11 drawing conventions) are marked as the human-made base implementation, with the origin of
  each part; the agent-updated rule file is its peer (PR #12). l2_rules.yaml itself is not edited: its
  hash is frozen in datasets/subsets/final_eval_freeze.json.
- Files: `docs/L2_RULES_CN.md`, `docs/L2_RULES_EN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Team summary of the L2 rules and what changed, in Chinese and English: how L2 uses the rules,
  the current rule table with the R6/R13/R14 overrides, the rule-level changes of L2 v1 (PRs #6-#10)
  with the test-set results, the drawing changes of PR #11 with dev 189 and random10 results, and
  open questions. Documentation only; no code or rule file changed.
- Files: `docs/L2_RULES_CN.md`, `docs/L2_RULES_EN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Short supply rails at delivery (`circuitviz/rail_trim.py`, `deliver_schematic.py --short-rails`,
  default on): each rail reaches its outermost contacts plus 1 grid (one contact: a short bar, as
  Razavi draws V_DD), lengthened step by step while it would leave more names touching something
  (measured as render_svg places them; ag-177's V_DD name pushed VIN1 onto a wire), tried before the
  full rail, which stays when the short one fails acceptance. L1 and L2 still route to full rails.
- Dev 189, rule mode: all 178 rails shorter (median length x0.62); delivery and scores unchanged
  (173/16, SYM/GRP 7/23, l2_rubric 0.9741). Tests: 602 passed.
- Files: `circuitviz/rail_trim.py`, `scripts/delivery/deliver_schematic.py`.

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- One port for a pair's bias line, as in the textbook (Razavi's V_b1 in ag-92): when a mirrored
  pair shares a bias line from a port that reaches only their two gates, and nothing stands between
  the two on their row, both gates face left and one port sits at the left gate; the router joins
  the right gate (`initial._one_port_gate`, `Plan.one_port`). Otherwise a port at each outward gate
  as before (a line across ag-926 ran over the whole drawing). Clock ports are unchanged.
- A transistor alone in its column whose drain (source) net is otherwise a bar of pins at one
  height moves to the bar's middle (`initial._centre_on_bars`): the tail source of a pair.
- Same-net wire loops are opened after routing (`agents/loop/wire_tidy.py`, called from
  `circuitviz/alessio.SchemdrawEnv.route`): one edge of a cycle at a time, the one leaving the
  shortest wiring and fewest corners after dropping dangling ends; connectivity is kept (ag-86).
  A net of a bar of pins plus one pin above or below it is redrawn as one straight bar and one
  straight drop when that is clear of symbols and other nets and no longer (ag-92, ag-120 tails).
- Dev 189, rule mode, against the previous commit: ordinary/label recovery 173/16 (same), SYM/GRP
  7/23 (same), l2_rubric 0.9731 -> 0.9741; circuits with a same-net wire loop 26 -> 0; with a repeated
  non-clock port 22 -> 16. Tests: 602 passed.
- Files: `agents/place/initial.py`, `agents/loop/wire_tidy.py`, `circuitviz/alessio.py`.

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Device names beside their device again. The previous change put a transistor's name beside its
  drain-source line, inside its pin box, but the clash test still counted the whole box as the
  device's own symbol, so every near spot clashed and the name fell back to a far one (ag-120: M0-M4
  away from their devices). `hits(..., owner=)` now tests a device's own name against what the symbol
  draws (`_drawn_boxes`: the box up to the line and the source arrowhead); obstacles carry them
  under `own`. Used by `place_text`/`text_clashes` and by `quality.labels`.
- A resistor, capacitor or inductor between two internal signal nets lies down between two pins of
  its nets at one height, so each side is one straight wire (`initial._lying_bridges`; ag-92's R0
  had two bends). Not on a port's net, only into free space clear of port leads, with no other
  net's pin on the line, and only when the wiring gets no longer.
- A port at an upright transistor's gate (base) sits 1 unit out (`GATE_PORT_OUT`, was 3): the
  symbol already draws ~2.3 units of lead, so its lead now looks as long as other ports' (ag-120 VIN1).
- The compact try packs columns by row (`ROW_AWARE` in `COMPACT`, `initial._column_xs`): the gap is
  kept between the real boxes of parts that share a row, in any two columns; columns sharing no row
  keep their order, and a column sharing no row with any other (a tail source) is centred between
  its neighbours. Normal spacing is unchanged.
- Delivery reruns with normal spacing when the compact try delivers nothing, even after an agent
  failure (that failure can be the compact layout's own, e.g. a render-time junction conflict).
- Dev 189, rule mode, against the previous commit: delivered 189/189, ordinary/label recovery
  172/17 -> 173/16, l2_rubric 0.9736 -> 0.9731, SYM/GRP 8/28 -> 7/23, compact used 161 -> 170,
  median drawing area x0.90 (x0.54 against the normal-spacing drawings). Tests: 602 passed.
- Files: `agents/loop/text_place.py`, `circuitviz/quality.py`, `agents/place/initial.py`,
  `scripts/delivery/deliver_schematic.py`.

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Tighter drawings. Delivery places with smaller gaps first (`--compact`, default on;
  `agents/place/initial.COMPACT`: COLUMN_GAP 2, GROUP_GAP 2, via the `spacing()` context manager)
  and keeps that run if ordinary delivery passes with an optimised drawing (final or last_ok);
  otherwise it runs again with the normal gaps (4/4), then label recovery as before. Each run gets
  fresh copies of the L1/L2 agents (they keep state; without this ag-983's fallback differed from a
  plain normal run), sharing the model client and retry log; a model failure keeps the first run
  (it would fail again). The manifest records `spacing`. Smaller gaps alone (no fallback) lost
  ordinary deliveries on proto20 (2/2/6: 19 -> 16) and so grew the mean area.
- Device names beside the drawn drain-source (collector-emitter) line instead of the 4-grid box
  (`text_place._device_spots`; not with a drawn MOS body); SVG margin 2 grid instead of 5
  (`formal_svg.VIEW_PAD`).
- dev 189, rule mode, vs 3e7a518: delivery unchanged (172 ordinary + 17 label recovery, none lost
  or gained); 161 compact, 28 normal; drawing area median x0.60; l2_rubric mean 0.9676 -> 0.9736,
  rubric 0.9629 -> 0.9688; SYM 7 -> 8 (ag-86), GRP 28. proto20: 19 + 1 as before. 602 tests pass.
- Files: `agents/place/initial.py`, `agents/loop/text_place.py`, `circuitviz/formal_svg.py`,
  `scripts/delivery/deliver_schematic.py`, `CHANGELOG.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Every ground as a symbol: when the symbols do not fit right under the pins (side-facing pins such as
  BJT bases, or another net's wire just below a pin), `local_ground_candidate` now puts them where the
  ground wires reach the rail: the rail goes, the routed wires stay, so nothing new crosses. The rail
  stays only if neither fits. proto20 rule mode: 20/20 circuits without a ground rail (16 under the
  pins, 4 at the rail taps), delivery and scores unchanged.
- BJT symbols scaled 2x with their arrowheads (`BJT_SCALE`), like the MOS: the emitter arrow was too
  small to see. 602 tests pass.
- Tests: an obstructed ground now goes to the rail taps, and keeps the rail only when those are
  blocked too; `test_no_unverified_baseline_is_delivered` runs with `--no-local-ground` (ground
  symbols render through `formal_svg`, not the broken renderer that test installs).
- Files: `circuitviz/local_ground.py`, `circuitviz/alessio.py`, `tests/test_local_ground.py`,
  `tests/test_model_delivery.py`, `docs/LOCAL_GROUND_SYMBOLS.md`, `CHANGELOG.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Textbook ground symbols, on by default. `--local-ground` (Yaohui's post-L2 conversion of the ground
  rail into symbols under each ground pin) is now the default (`--no-local-ground` turns it off) and
  also converts a single ground pin. With one ground net (role hint `ground`) the symbol has no text:
  SVG group `data-kind="ground"` (leader + three bars), read by `acceptance/svg.py` as that net (else
  `ground_ambiguous`); several ground nets keep their names. The layout keeps named `NetLabel`s, so the
  IR layer is unchanged. Unnamed symbols reserve no text space (`formal_svg.text_layout`, also used by
  the clearance check). Decided by Zhaoting (acceptance change approved; L1/L2 still see the rail;
  side-facing ground pins later).
- Fix: `render_svg` gave rail and port texts back in layout order, while `quality.labels` places them
  sorted, so a net with several ports could get another port's text (`label_detached`, ag-88 VB1).
  Both now use the same order.
- proto20 rule mode: delivery 20/20 (19 ordinary + 1 label recovery) as before, l2_rubric mean 0.9623,
  SYM/GRP 0; 16/20 circuits draw ground symbols (11 with the old named, opt-in version). 602 tests pass.
- Files: `circuitviz/formal_svg.py`, `circuitviz/local_ground.py`, `circuitviz/local_supply.py`,
  `acceptance/svg.py`, `scripts/delivery/deliver_schematic.py`, `tests/test_local_ground.py`,
  `tests/test_local_supply.py`, `docs/LOCAL_GROUND_SYMBOLS.md`, `CHANGELOG.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- MOS symbols in textbook (analog) style: Schemdraw `AnalogNFet`/`AnalogPFet` with the gate centred, an
  arrow on the source (NMOS out, PMOS in), or on the body when the body is drawn. The plain `NFet`/`PFet`
  drew an arrow only on a drawn body, so 3-terminal MOS had none. The symbol is scaled 2x to fill the
  4-grid pin span (`MOS_SCALE`) and its arrowheads with it; under a drawn body arrow a plain line is
  added so the body lead touches the symbol (else `pin_detached`, seen on ag-364). Shared renderer only:
  formal SVG, model-mode PNG and L1 verification. proto20 rule mode (`final_eval.py run --ids`): same
  layouts, delivery and scores as 75c86e6 (20/20 delivered, l2_rubric 0.9623); arrowheads 4 -> 166.
  All 601 tests pass.
- Files: `circuitviz/alessio.py`, `CHANGELOG.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Step 7 of the L2 rule learning: final evaluation on the 56 held-out test circuits. `scripts/pipeline/final_eval.py`
  (`freeze`, `run`, `score`); the rule files are frozen in `datasets/subsets/final_eval_freeze.json`, and
  `split_guard` lets a prompt name a test circuit only with `TEAM4_FINAL_EVAL=<freeze name>` and unchanged rule
  files, logging each such prompt (`results/runs/final-2026-12-07/model_prompts.jsonl`).
- Results (all 56 delivered in every run; same scorer): main rule mode ordinary 39, l2_rubric 0.9002, SYM 31;
  new rule mode ordinary 49, l2_rubric 0.9326, SYM 1 (22 circuits up, 0 down vs main); new model mode with the
  judge ordinary 50, l2_rubric 0.9410, SYM 1. Figure comparison against the originals (one fresh reviewer, 1-5):
  main 2.57, new rule 3.05, new model 3.43; new rule vs main better 18, same 38, worse 0. main in model mode is
  still to run (the first attempt ran out of the account's usage window and does not count).
- Files: `scripts/pipeline/final_eval.py`, `agents/llm/split_guard.py`, `tests/test_l2_rule_split.py`,
  `datasets/subsets/final_eval_freeze.json`, `results/runs/final-2026-12-07/`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Step 6.6 of the L2 rule learning: the formal renderer only places a port's text where its ink box, measured
  the way the SVG acceptance measures it (`formal_svg.port_text_fits`, DejaVu Sans at the SVG font size),
  lies within 1 grid of the port circle (`labels(..., port_fits=...)` from `formal_svg.render_svg`), the
  `label_detached` limit; before, a crowded port's text was pushed up to 3.45 grids away and the drawing
  failed. L1 metrics and MockEnv do not pass `port_fits`, so the `check_l1` benchmark is unchanged (proto20
  identical); in the formal delivery the L1/L2 loops verify candidates with the SVG acceptance, so they can
  now accept candidates that were rejected for detached text (e.g. ag-189, ag-210). Net-label recovery now
  starts from the final layout, then L1's, then the baseline, so L1/L2 edits are kept
  (`congestion_recovery.recovered_from`).
- Known minor gap: the acceptance has no text-clash check and a port text may now overlap another text
  (rule pool ag-922, IB2/VOUT2, about 0.35 x 0.52 grid); logged, not fixed.
- Rule-mode delivery, old vs new: development set ordinary 158 -> 172, with recovery 188 -> 189; rule pool
  ordinary 239 -> 303, with recovery 391 -> 394; no circuit lost; port-text detachment 15 -> 0 and 90 -> 0.
- Files: `circuitviz/quality.py`, `circuitviz/formal_svg.py`, `scripts/delivery/deliver_schematic.py`,
  `tests/test_label_reach.py`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Step 6.5 of the L2 rule learning: the pairwise judge in the formal delivery. `deliver_schematic.py --judge`
  (model mode only) gives L2's gate a judge that breaks ties (no rubric gain, nothing lost), at most `--judge-max`
  comparisons per circuit (default 10); a failed comparison counts as no preference. The judge's two pictures are
  drawn under separate names (they overwrote each other as `current.png`). Calibration moved to L2's R14
  (`perturb.L2_BREAKS`, L2 checks) and runs on the formal renderer (`scripts/pipeline/check_judge.py`).
- Calibration on proto20 passes the thresholds (`judge_calibration.THRESHOLDS`): original preferred in both orders
  19/20, broken copy 0, controls "no difference" 4/4, picture1 share 0.525 (44 live calls). Model-mode delivery of
  ag-88, ag-142, ag-364 with the judge: all delivered, l2_rubric equal or higher. Rule mode and model mode without
  `--judge` are unchanged.
- After Codex review (rounds 6-7): a judge I/O error (`OSError`) also counts as no preference; the judge's client
  does not retry and `--judge-max` is at most 10, so a circuit costs at most 20 judge requests (D4); `--judge-keep`
  may not overlap `--out`; calibration needs >= 16 scorable pairs, >= 8 rules and >= 4 controls (20 of 21 pairs
  scorable, 11 rules). A blinded check of the 24 real tie pairs the judge was asked on 6 development circuits:
  of the 11 candidates it accepted, none was judged worse.
- Files: `agents/formal_support.py`, `agents/loop/loop.py`, `agents/pipeline.py`, `scripts/delivery/deliver_schematic.py`,
  `agents/eval/perturb.py`, `agents/eval/judge_calibration.py`, `scripts/pipeline/check_judge.py`, `tests/test_judge.py`,
  `tests/test_model_delivery.py`, `results/runs/judge_calibration_2026-12-07/`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Step 6.4 of the L2 rule learning: stage 2 recognises a differential pair whose tail current is written as a port
  (AnalogGenie "Source as port": IB1, IB2, IBIAS). New net attribute `current_port` (a whole IB<n> / IBIAS port
  name, no other MOS body on the node) and template `diff_pair_port_tail`. Such a pair becomes a DIFF_PAIR block
  and a symmetry group with nothing on its axis; a pair with both gates on clock / bias lines is a steering pair
  (OTHER, R4's outward-gate test skipped) when both drains are off the rails, and no pair when one drain is on a
  rail (charge pump). Groups stay exclusive and no growth splits a port-tail pair; `fully_diff` counts these pairs.
- Why: 105 of 395 rule-pool netlists write the tail as a port, so SYM had nothing to check and the placement did
  not mirror the pair (docs/L2_RULES_DISCUSSION_CN.md 10.7-10.8). The development set (189) has none: its
  structures and its seeded L1 results (initial placement, L1 layout, accepted edits, stop) are identical.
- Rule pool, 86 circuits change: ordinary rule-mode delivery 35 -> 45 (8 lost, accepted by Zhaoting; all 8
  deliver with `--recover-congestion`); SYM violations on co-delivered circuits 47/191 -> 4/191 (ordinary) and
  174/701 -> 11/706 (with recovery). Codex acceptance review, 5 rounds, accepted (run `20261207-044240-…-87eab4`).
- Files: `agents/graph/typed_graph.py`, `agents/graph/blocks.py`, `agents/graph/analysis.py`,
  `tests/test_graph.py`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Step 6.3 of the L2 rule learning, the paired comparison: `scripts/datasets/rule_pair_compare.py` draws the comparable
  pilot circuits through the formal rule-mode delivery (`deliver_schematic.py --optimize`, net-label recovery only if
  ordinary delivery fails) and pairs each drawing with its original figure under `datasets/rule_pool/pairs/` (local
  only, `.gitignore`). Observations in `datasets/rule_pool/induction/pairs.csv`: 12 comparable circuits; N2 already
  holds (2/2), N1 has too little evidence (1 of 2); the larger gaps are pair symmetry and crossings (not seen by the
  rubric), unrecognised port roles (R3 not applicable on ag-569), an IB-named current output drawn as a bias dot, and
  the label-recovery path dropping L2 edits. Mixer LO ports are filled dots in Razavi RF (ag-505, 511, 518, 596), as
  clocks, so R14's L2 style keeps LO with clocks. No code under `agents/` changed.
- Files: `scripts/datasets/rule_pair_compare.py`, `datasets/rule_pool/induction/pairs.csv`, `.gitignore`,
  `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-07 · Zhaoting Zhou (with Claude Code)
- Rule draft revised after the Codex review (run `20261206-200253-…-7f76e6`): observations re-judged (R8, R11,
  R14, R15), R9 split into R9 / R9G, R14L2 and N5 recorded, N1 narrowed to adjacent transistor stages (14/14 -> 5/5);
  `scripts/datasets/rule_induction_summary.py` now refuses duplicate, missing or unknown rows.
- L2-only check registry (`agents/rubric/l2_rules.py`: `l2_checks`, `L2_CHECK_OVERRIDES`, `L2_CHECK_ADDITIONS`): the L2
  score runs the shared `CHECKS` with L2 overrides, plus L2-only checks the L2 rule file lists. `CHECKS`, `rubric.yaml`
  and Level 1 are unchanged (`checks.py`: R14 split into `port_style_check` + `PORT_STYLE`, and `score_all` takes an
  optional registry; default behaviour identical).
- R14 in L2 = Razavi house style, decided by Zhaoting: bias inputs **and clocks** as filled dots (Razavi draws clocks
  filled: rule pool ag-563, ag-569, ag-577). `l2_r14_port_styles` and `RuleRefiner._r14` share `L2_PORT_STYLE`;
  the R14 text is in `l2_rules.yaml`. Changes the L2 prompts' R14 line (model cache misses on replay).
- Reports: `l2_rubric` (the score the L2 gate uses) beside `rubric` in `agents/delivery.py` stage metrics and
  candidates, `scripts/pipeline/check_l1.py` (+ `l2_rubric_mean`, `l2_l2rubric_not_lower`) and `check_l1_claude.py`.
- Tests: 3 new in `tests/test_l2_rules.py` (L2 R14 vs shared R14, registry additions counted only when listed,
  `_r14` and the rule loop fill a clock port).
- Files: `agents/rubric/{checks.py,l2_rules.py,l2_rules.yaml}`, `agents/loop/rule_agents.py`, `agents/delivery.py`,
  `scripts/pipeline/{check_l1.py,check_l1_claude.py}`, `scripts/datasets/rule_induction_summary.py`,
  `datasets/rule_pool/induction/`, `tests/test_l2_rules.py`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-06 · Zhaoting Zhou (with Claude Code)
- Rule induction, step 3: `scripts/datasets/rule_pilot_select.py` picks 24 pilot figures from the rule pool only
  (metadata, no figure opened; per-book quotas 5/5/5/5/4, tiers by largest remainder with every tier present,
  new device families and pages at least 3 apart preferred, seed 20261206), in two batches of 12:
  `datasets/rule_pool/pilot.csv`. Test: `tests/test_rule_pilot.py`.
- Rule induction, step 4, both batches (24 figures, in a session that never opened a test figure):
  `datasets/rule_pool/induction/{samples.csv,observations.csv,summary.md,rules_draft.md}`;
  `scripts/datasets/rule_induction_summary.py` builds the comply/decidable summary. Draft only: no rule or
  check changed yet.
- Files: `scripts/datasets/{rule_pilot_select.py,rule_induction_summary.py}`, `datasets/rule_pool/pilot.csv`,
  `datasets/rule_pool/induction/`, `tests/test_rule_pilot.py`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-06 · Zhaoting Zhou (with Claude Code)
- Frozen split for learning L2 rules from the originals (professor's requirement, `docs/DEVELOPMENT_PLAN.md`):
  `datasets/subsets/l2_rule_split.json`. `verified93` + `razavi_cmos96` (189, proto20 inside) become the
  **development set** for all work on rules and the project (folders not renamed); the final **test set** is 56
  new held-out AnalogGenie textbook circuits (each figure checked against its netlist by hand); 401 more figures
  form the **rule pool**. Built by `scripts/datasets/rule_pool_audit.py`, `rule_pool_fetch.py`,
  `rule_split_queue.py`, `rule_split_freeze.py`; working files in `datasets/rule_pool/`.
- `agents/llm/split_guard.py`: `ClaudeCLI.ask` refuses any prompt, system prompt or image name that names a test
  circuit (ag-N / ag_N), before the cache lookup.
- Textbook screenshots (`datasets/rule_pool/figures/`) and raw source caches (`datasets/sources/`) stay local
  (`.gitignore`): redistribution not confirmed.
- Files: `agents/llm/{split_guard.py,claude_cli.py}`, `scripts/datasets/rule_*.py`, `datasets/subsets/l2_rule_split.json`,
  `datasets/rule_pool/{audit.csv,summary.json,candidates.csv,test_queue.csv,checks/}`, `tests/test_l2_rule_split.py`,
  `docs/{DEVELOPMENT_PLAN.md,L2_RULES_DISCUSSION_CN.md}`, `.gitignore`

### 2026-12-06 · Zhaoting Zhou (with Claude Code)
- L2 rule file: `agents/rubric/l2_rules.yaml` overrides or adds rubric entries by id for Level 2 only
  (`agents/rubric/l2_rules.py`: `load_l2_rules`, `l2_score_all`; `TEAM4_L2_RULES=<path>` for experiments).
  The L2 score (`loop.run` default), `RuleCritic`, and the critic/refiner/judge rule text and rule ids read
  it; Level 1 keeps reading `rubric.yaml` alone. Pilot: Yaohui's R6/R13 wording (d218997) moved there,
  weights unchanged, so the pilot itself leaves default scores and the R6/R13 prompt text unchanged. Discussion: `docs/L2_RULES_DISCUSSION_CN.md`.
- `rubric.yaml`: header says what the code reads; R6/R13 back to their pre-d218997 wording; R15 text now
  states rule B + M1.
- Fix: `RuleRefiner._r15` used "body on a rail?" and hid bodies that the R15 check and acceptance want drawn
  when there are several ground (or supply) nets; it now uses `body_shown()`.
- Note: the R15 text change alters L2 prompts, so old `--model-offline` caches miss at L2.
- Files: `agents/rubric/{l2_rules.py,l2_rules.yaml,rubric.yaml}`, `agents/loop/{loop.py,rule_agents.py}`,
  `agents/critic/vision_critic.py`, `tests/test_l2_rules.py`, `docs/L2_RULES_DISCUSSION_CN.md`

### 2026-12-05 · Yaohui Ye: make project-integration self-contained
- Copy team acceptance fixtures, the historical parser+IR and draft verifier+IR/schema into local `tests/data/team_fixtures/` and `legacy/`, with original commit/hash provenance. Adapt tests, the fixture builder and parser comparison to local files; the historical parser hash is checked without Git.
- Include all local runtime code and baselines in the project bundle, use an in-project default output, add standalone no-sibling regression checks, and document changes/dependency boundaries in `docs/项目整合修改记录_CN.md`. Independent full-copy tests: 559 passed with four non-formal MOS-body warnings; the later parser/IR tamper check also passed.
- Files: `legacy/`, `tests/data/team_fixtures/`, fixture/renderer tests, `scripts/pipeline/diff_parsers.py`, `scripts/reports/make_repo_bundle.py`, `README.md`, `docs/YAOHUI_INTEGRATION_CN.md`, `docs/实现与剩余工作_CN.md`, and the new change record. No other repository folders modified.

### 2026-12-05 · Yaohui Ye: consolidate routing and rendering inside project-integration
- Copy the routing, quality metrics, formal SVG, local ground and local supply implementation into `circuitviz/`; delivery and L1 verification now import the in-tree copy. Keep L2 and both optional power flags in this folder and leave other repository folders unchanged.
- Bring in the author's renderer/router checks and sample fixtures, update current setup documentation, and add a standalone delivery test with no sibling `members/` or `project/`. Some existing team acceptance tests still need teammate fixtures; live model quality is not claimed. Full tests: 557 passed, with four existing non-formal MOS-body warnings.
- Files: `circuitviz/`, `scripts/delivery/deliver_schematic.py`, `scripts/pipeline/verify_l1_claude_runs.py`, `agents/ye_render.py`, `requirements.txt`, `tests/renderer_checks/`, `tests/examples/`, `tests/test_integration_local_renderer.py`, renderer/L2/power tests, `README.md`, `docs/YAOHUI_INTEGRATION_CN.md`, and current setup/style guides.

### 2026-12-05 · Yaohui Ye: optional local supply symbols
- Add `--local-supply` to replace suitable supply rails with clear, named T-shaped symbols after L2, optionally combined with `--local-ground`. Try both, supply only, ground only and the original, with existing IR and actual-SVG gates on each; preserve separate supply names and log the selected style.
- Add positive, name-tampering, obstruction, fallback and CLI tests; the SVG verifier reads the visible net name and leader, while the T-bar remains artwork. Document usage, scope and conservative limitations.
- Files: `scripts/delivery/deliver_schematic.py`, `tests/test_local_supply.py`, `docs/LOCAL_SUPPLY_SYMBOLS.md`, `docs/LOCAL_GROUND_SYMBOLS.md`, and `members/Yeyaohui11/routing-schemdraw/circuitviz/{formal_svg.py,local_ground.py,local_supply.py}`.

### 2026-12-05 · Yaohui Ye: optional clear local ground symbols
- Add opt-in `--local-ground` delivery: replace eligible ground rails with named local ground symbols only where there is room, retain the original layout as fallback, and require both original-netlist and actual-SVG acceptance. The existing reader checks the visible name and leader; the bars themselves are artwork, not a new verifier schema.
- Cover multiple symbols, obstructed geometry, SVG failure fallback and CLI delivery; document the post-L2 scope and current limitations.
- Files: `scripts/delivery/deliver_schematic.py`, `tests/test_local_ground.py`, `docs/LOCAL_GROUND_SYMBOLS.md`, and `members/Yeyaohui11/routing-schemdraw/circuitviz/{formal_svg.py,local_ground.py}`.

### 2026-12-05 · Yaohui Ye: make L2 branch selection more readable
- Compare accepted L2 candidates per critique and select the best eligible one, favoring structural integrity, rubric score and shorter, simpler wiring; retain `pick="first"` for the previous behavior. Clarify readable branch, current-source and feedback guidance in the L2 rubric and model prompts without weakening electrical gates.
- Add a reference-inspired circuit, real-SVG connectivity checks and comparison documentation. In a live Claude smoke test no proposed edit passed the gates; local supply/ground symbols still require renderer support. Prompt changes invalidate previous model cache keys.
- Files: `agents/loop/loop.py`, `agents/rubric/rubric.yaml`, `agents/critic/prompts/critic_system.md`, `agents/refiner/prompts/refiner_system.md`, `tests/test_l2_feedback.py`, `tests/test_l2_reference_style.py`, `tests/data/netlist_ir/l2_reference_style.sp`, `docs/L2_REFERENCE_STYLE.md`. Tests: 506 passed.

### 2026-12-05 · Yaohui Ye: improve L2 refinement feedback and candidate handling
- Mirror the shared project's L2 rejection feedback, structural precondition hint, critique rotation and atomic candidate handling in this reorganized copy, preserving existing verification gates and the original refiner interface.
- Add targeted tests and the same scoped real-model before/after documentation. Changed L2 prompts require new model-cache entries.
- Files: `agents/loop/loop.py`, `agents/refiner/llm_refiner.py`, `tests/test_l2_feedback.py`, `docs/L2_OPTIMIZATION_CN.md`. Tests: 504 passed.

### 2026-12-04 · Zhaoting Zhou (done by Claude): I-04, a measuring tolerance in check_text_clearance
- `scripts/pipeline/check_text_clearance.py`: text boxes measured on the picture are shrunk by `MEASURE_TOL`
  (0.01 grid) before the clash test. A text exactly CLEAR from a wire or dot counted as a clash on the picture
  but not in the metric: float noise from the transform (ag-1170, 2.3 -> 2.299999999999997) and a glyph ~0.008
  wider than `text_size` (ag-146). All 189 circuits now agree with `text_clashes`; the metric is unchanged.
- `docs/ISSUES_CN.md`: I-04 fixed; fix options for I-02 and I-07 (both delivered by `--recover-congestion`).

### 2026-12-04 · Zhaoting Zhou (done by Claude): fixes from docs/ISSUES_CN.md (I-01, I-05, I-06, I-08, I-09, I-10)
- I-01: `agents/ye_render.py` wraps Yaohui's `SchemdrawEnv` and hands the renderer the ports in (net, x, y)
  order, the order `circuitviz.quality.labels` places their texts in; with a net's ports in another order a
  port got another port's text (label_detached, net read as open). ag-88, ag-389, ag-1038: SVG layer now
  passes. Yaohui's folder is unchanged; `deliver_schematic.py` and `verify_l1_claude_runs.py` use the wrapper.
- I-05: `fetch_originals.py` uses argparse (`--help` works). I-06: `deliver_schematic.py` resolves the SPICE
  and `--out` paths at entry. I-08: `integration_ir_half.py --out DIR` (default unchanged; trial runs go to a
  git-ignored `results/runs/test_*`).
- I-09: Yaohui's three proto20 checks, which read the old `data/subsets` and are skipped here, copied to
  `tests/test_ye_proto20_cases.py` reading `datasets/subsets` (4 tests, all pass).
- I-10: `scripts/reports/l1_claude_spread.py`: mean, range and best of N over several Claude L1 runs
  (3 proto20 runs: 68.7 problems on average, 63-80, best of 3: 55) -> `results/l1_claude_spread.json`.
- Files: `agents/ye_render.py`, `scripts/delivery/deliver_schematic.py`, `scripts/pipeline/verify_l1_claude_runs.py`,
  `scripts/datasets/fetch_originals.py`, `scripts/pipeline/integration_ir_half.py`,
  `scripts/reports/l1_claude_spread.py`, `tests/test_ye_render.py`, `tests/test_ye_proto20_cases.py`,
  `docs/ISSUES_CN.md`. Tests: 500 pass (7 of them new).

### 2026-12-04 · Zhaoting Zhou (done by Claude): independent check of Claude's L1 drawings
- `scripts/pipeline/verify_l1_claude_runs.py`: replays each run's kept edit chain, exports, draws the SVG with
  Yaohui's formal renderer (or the stand-in, `--renderer mock`) and runs the final acceptance against the 0.2 truth.
- Alessio's run and both reproductions: IR layer 60/60 pass; SVG layer 51/60 — ag-88, ag-389, ag-1038 fail identically
  in every run and already at the placement (repeated port labels drawn >1 grid from their anchor: label_detached
  -> open). Details: `results/runs/verify_l1_claude_runs/README_CN.md`.

### 2026-12-04 · Zhaoting Zhou (done by Claude): reorganise the project-integration copy
- Copy `project-integration/` only (the team's `project/` keeps the old layout). Inputs -> `datasets/`
  (verified93, razavi_cmos96, subsets, gallery-download, SOURCES.md, gallery_known_issues.json); outputs ->
  `results/` (pages, JSON, reports, report_figs; `runs/` -> `results/runs/`, including `llm_cache/`); documents ->
  `docs/` (DEVELOPMENT_PLAN, PROGRESS, MODEL_TESTING_EN, the three Chinese guides, change_logs); `fixtures/` ->
  `tests/fixtures/`; scripts grouped into `scripts/{pipeline,delivery,reports,datasets}/` (`claude_account.py` stays).
- Paths fixed in 70 files (code, docstrings, README, guides, .gitignore); markdown links remapped (none newly
  broken). `gallery_entry` in the index files is now read relative to `datasets/`. Historical records
  (this log, `docs/PROGRESS.md`, `docs/change_logs/`, `results/`) keep the paths of their time.
- Checked: 493 tests pass; check_l1, check_verify, integration_ir_half, check_l1_claude --offline (cache) and
  make_subset give the same numbers as before; the report scripts and make_repo_bundle run; deliver_schematic gives
  a byte-identical SVG. Yaohui's member tests that read `$TEAM_CODE/data/subsets/proto20` skip here (old layout).

### 2026-12-04 · Zhaoting Zhou (done by Claude): schemdraw in the shared requirements
- `scripts/deliver_schematic.py` / `batch_schematics.py` load Yaohui's renderer
  (`members/Yeyaohui11/routing-schemdraw`), which needs Schemdraw, but `requirements.txt` did not list it: a plain
  `pip install -r requirements.txt` left the formal delivery unable to run and skipped 2 tests. Add `schemdraw==0.23`
  (the version pinned in his `requirements-integration.txt`); README notes `pip install pytest` for the tests.
- Files: `requirements.txt`, `README.md`.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Z1/Z4/Z5/Z6/Z7 groundwork (not yet approved)
- Delivery chain `final -> last_ok -> baseline -> none` (`agents/delivery.py`): the stages of `run_pipeline`
  (same gates and Fallback; tests prove the same handed-on layout, gate rejections included), each stage
  committed atomically as soon as it exists; every kept candidate is exported, drawn and accepted on its
  own against the 0.2 truth. Delivery rule fixed in code: a drawing made now, read back, both layers pass,
  sha256 unchanged. Failed drawings are kept with their reports; a timeout or crash still delivers from
  the committed stages. Alessio's code unchanged.
- `scripts/run_batch.py`: immutable lock (inputs copied with sha256, agents, timeouts, config snapshot,
  code hash, Python and package versions); one permanent folder per attempt and an atomic `current/`
  pointer; per-step subprocesses with timeouts; one call per batch at a time; draft `manifest.csv`.
- `agents/eval/report.py`: offline metrics over the whole locked list (IR pass per candidate, delivered
  recomputed from records, three kinds of fallback, net match with coverage, paired improvements on two
  metrics by actual stage input/output).
- `scripts/diff_parsers.py`: Z1 regression against Alessio's original parser (188/189 identical; ag-601
  unused_port). `agents/eval/strict_match.py`: Z7 exact de-dup on the 0.2 truth plus variant pairs.
- `acceptance/acceptance.yaml` (JSON syntax, draft 0.1; stage timeout 900 s, Zhaoting's decision D5);
  `.gitignore`: `runs/batch_*/`.
- Details: `change_logs/2026-12-03_my_tasks/LOG_CN.md`. Tests: `tests/test_stage_delivery.py` (renamed from test_delivery.py on 2026-12-04),
  `tests/test_strict_match.py` (469 pass).

### 2026-12-03 · Yaohui Ye: cross-computer model testing guide
- Add English setup, live model testing, result interpretation and troubleshooting instructions for the formal L1/L2 delivery path.
- Restore the documented `scripts/claude_account.py` entry point by delegating to the existing account helper, so its status/login commands can actually be run.
- Files: `MODEL_TESTING_EN.md`, `scripts/claude_account.py`, `README.md`.

### 2026-12-03 · Yaohui Ye: align formal delivery with proposal stages
- Change the formal single and batch delivery defaults to Claude L1/L2; preserve explicit rule and baseline modes. Model requests have bounded retries and a clearly reported, dual-verified baseline fallback. Batch manifests add mode and fallback-reason columns; the delivery manifest distinguishes requesting optimization from selecting a changed layout.
- Rasterize model pictures from the formal SVG; require original-truth IR plus actual SVG acceptance at intermediate gates; save stage JSON, verification reports and iteration logs. Existing generic pipeline calls keep their previous gate unless strict formal mode is selected.
- Add tests for model and rendering failures, L2 failure, strict short/SVG rejection, retry recovery, trace files and batch fallback reporting. Document the changed defaults, model usage and remaining online evaluation.
- Files: `agents/{pipeline,formal_support}.py`, `scripts/{deliver_schematic,batch_schematics}.py`, `tests/{test_formal_gate,test_model_delivery,test_batch_delivery,test_congestion_cli}.py`, `requirements.txt`, `README.md`, `模型对接与验证_CN.md`, `复杂电路布线优化_CN.md`, `实现与剩余工作_CN.md`.

### 2026-12-03 · Yaohui Ye: connect model L1/L2 to formal delivery
- Add an opt-in Claude model mode to the existing formal SPICE/Schemdraw delivery, retaining the rule and no-optimization modes, stage gates and original-truth IR/SVG acceptance. Record stage attempts and model usage; report model failures rather than silently claiming model execution.
- Exercise all three actual model-agent interfaces with a fake client and the real parser, router and delivery, including a failure case. Document the PNG/SVG difference and the remaining real-account evaluation.
- Files: `scripts/deliver_schematic.py`, `tests/test_model_delivery.py`, `模型对接与验证_CN.md`, `README.md`.

### 2026-12-03 · Yaohui Ye: opt-in complex-circuit congestion recovery
- Add an experimental fallback that widens the layout, builds verified same-net label connections, then restores safe wire routes under readability limits. It is only attempted after the normal delivery candidates fail and must pass both layout and actual SVG acceptance.
- Expose `--recover-congestion` in the single-circuit and batch tools. Add `label_recovery` as a possible `delivered_from` value; downstream manifest readers must handle it.
- Files: `acceptance/delivery.py`, `scripts/{deliver_schematic,batch_schematics}.py`, `tests/{test_delivery,test_congestion_cli}.py`, `复杂电路布线优化_CN.md`, `README.md`; renderer and recovery tests remain under `members/Yeyaohui11/routing-schemdraw/`.

### 2026-12-03 · Yaohui Ye: acceptance edge cases and verified delivery
- Check label leaders against the complete visible pin segment, and use a bounded exact graph match for chains of interchangeable R/C/L pins when the local reading is insufficient. Preserve conservative failure diagnostics if the bounded search cannot establish a match.
- Add an opt-in dual-layer delivery selector and isolated per-circuit batch runner with timeout, manifest and explicit `none` on failure; retain the existing default pipeline.
- Document implementation, reproduction, current test results and remaining limitations in `实现与剩余工作_CN.md`.
- Files: `acceptance/{compare,svg,delivery}.py`, `scripts/{deliver_schematic,batch_schematics}.py`, `tests/{test_remaining_acceptance,test_delivery,test_batch_delivery}.py`, `实现与剩余工作_CN.md`, `docs/contracts/verifier.md`, `README.md`.

### 2026-12-03 · Yaohui Ye: inspect the generated SVG in the formal flow
- When `run_from_spice` generates an SVG and no other SVG was supplied, pass that exact file to final acceptance; previously the picture was generated while the SVG layer was not requested.
- Files: `agents/pipeline.py`, `tests/test_formal_picture.py`, `README.md`.

### 2026-12-03 · Zhaoting Zhou (done by Claude): SHARED_WORK summary and known issues
- `change_logs/2026-12-03_shared_work/SUMMARY_CN.md` / `SUMMARY_EN.md`: what the shared part does, the conventions,
  and each person's next steps. Reports gain a "known issues" section: the 2 findings left from Codex's round-7
  acceptance (label leader on another net's lead body; a whole chain of reversed resistors), not fixed for v1.
- Files: `change_logs/2026-12-03_shared_work/*`.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Codex re-review round 5 fixes (round 6, plan agreed with Codex)
- SVG role check based on the elements readers actually consumed; no nested data-kind groups; `label-leader`
  only in label groups; one device group per device with a checkable `data-type` (polarity for MOS/BJT);
  crossing-dot check uses the pin reading of the complete drawing; empty geometry is "not drawn".
- Details: `change_logs/2026-12-03_shared_work/LOG_CN.md` section 19. Files: `acceptance/svg.py`,
  `tests/test_codex_rereview_fixes.py`, docs.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Codex re-review round 4 fixes (round 5)
- SVG: a painted element with no electrical role touching the circuit -> `svg_unsupported`; device polarity
  (nmos/pmos, npn/pnp) checked (`type_mismatch`); crossing-dot check uses the swappable-pin reading; path data
  must start with M.
- Final acceptance: an external port reached only by legal implied bodies needs no label (decision A, same as
  the Layout gate).
- Details: `change_logs/2026-12-03_shared_work/LOG_CN.md` section 18. Files: `acceptance/{svg,compare}.py`,
  `tests/test_codex_rereview_fixes.py`, docs.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Codex re-review round 3 fixes (round 4, SVG whitelist)
- SVG layer reads a whitelisted subset only (listed in `acceptance/svg.py` and `docs/contracts/verifier.md`);
  anything else -> `svg_unsupported` / `font_unmeasurable`. Strict path grammar; filled open paths closed
  implicitly; exact painted extent (fixes false `viewbox_clip`); label anchors compared in root units;
  missing matplotlib -> `font_unmeasurable`.
- Layout gate: hidden-body exemption only for nets made only of implied bodies; a pin at a collinear joint
  checked against both sides. Same-net crossing check uses the swappable-pin reading (`swappable_relabel`).
- Parser: exact underflow check without decimal-context rounding.
- Details: `change_logs/2026-12-03_shared_work/LOG_CN.md` section 17. Files: `acceptance/{svg,compare}.py`,
  `agents/verify/extract.py`, `netlist_ir/parser.py`, `tests/test_codex_rereview_fixes.py`, docs.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Codex re-review fixes (round 3)
- The 14 findings of Codex's re-review fixed; finding 5 kept as decided (option A). Details in
  `change_logs/2026-12-03_shared_work/LOG_CN.md` section 16.
- SVG layer: unique internal segment keys and document-wide unique ids; `!important`, dashes, zero-size root,
  invalid path data handled; clipping checked for every painted element (miter joins counted); pin contact
  against the drawn shapes; one leader per label; ambiguous rail text refused; tolerance in root units;
  `grid_mismatch`; `font_assumed` warning and glyph-changing styles unmeasurable.
- Both layers: same-net crossing without a dot -> `missing_junction`. Layout gate: named rails must reach
  their net; a pin of another net on a line is reported.
- Parser: numeric BJT model names, top-level `.global` ports, exact underflow check, both micro signs.
- Inputs that crashed now give `layout_unreadable` / `svg_unreadable`; rails of one net get unique ids.
- Files: `acceptance/{svg,geometry,compare,core,layout,convert,__main__}.py`, `agents/verify/extract.py`,
  `netlist_ir/parser.py`, `tests/test_codex_rereview_fixes.py` (new), `docs/contracts/verifier.md`.

### 2026-12-03 · Zhaoting Zhou (done by Claude): Codex review fixes and Yaohui's answers
- Codex review (14 findings) and Yaohui's answers (YAOHUI_ALIGN_CN.md, commit 1ae1efc) addressed; details in
  `change_logs/2026-12-03_shared_work/LOG_CN.md` section 15.
- Parser: case-only spelling, port `0` / global ports, nested net-name collisions and ambiguous `Q` lines refused;
  bad numbers (`2e`, overflow, underflow) are not numbers. Junction rule: a same-net crossing gets a dot.
  Read-back (both `acceptance/geometry.py` and `agents/verify/extract.py`) no longer depends on how wires are
  split; ports must reach a pin of their net; nets reached only by implied bodies are compared.
- SVG layer rewritten: transforms, styles and visibility; unsupported features -> unverifiable; DejaVu Sans
  text measurement; outer-end pin anchors; label leaders; all crossing dots judged together.
- CLI input errors -> unverifiable (exit 2); formal flow renders the exported layout; R15 uses rule B + M1;
  id encoding per Yaohui. Tests: 356 pass.
- Files: `netlist_ir/parser.py`, `agents/junctions.py`, `agents/verify/extract.py`, `agents/pipeline.py`,
  `agents/rubric/{checks,structure_lite}.py`, `agents/place/initial.py`, `acceptance/{svg,geometry,compare,core,convert,__main__}.py`,
  `tests/test_codex_review_fixes.py`, `tests/test_rubric.py`, `tests/test_acceptance.py`.

### 2026-12-03 · Zhaoting Zhou (done by Claude, to be reviewed)
- SHARED_WORK_CN.md items 1-5, the parts that do not wait for Yaohui. Full log and reports (CN/EN):
  `change_logs/2026-12-03_shared_work/`.
- New: `netlist_ir/` (Zhaoting's 0.2 parser extended to the v1 matrix: .subckt/X flattening, sky130 XM/XQ,
  M/Q/D/J/F, .global/.model, top detection; checker R6/R8; adapter 0.2 -> agents/ir.py), `acceptance/`
  (Zhaoting's verifier, report 0.2, plus the new SVG layer and a Layout converter), `agents/junctions.py`
  (shared junction rule), `agents/export.py` (merge same-net overlaps), `agents.pipeline.run_from_spice`
  (formal flow verified against the 0.2 truth), `scripts/integration_ir_half.py` (item 4 first half),
  `data/gallery_known_issues.json`, `docs/contracts/`, tests (316 pass).
- Changed (Alessio update points 2-8): `agents/spice.py` (no name-based merging of local vdd/vss, undefined
  subckt and BJT substrate refused), `agents/ir.py` (strict load_json), `agents/verify/extract.py` (T needs a
  dot, ports must touch their net, body rule B + M1), `agents/verify/match.py` (bulk=True),
  `agents/place/initial.py` (show_body with M1), `agents/rubric/structure_lite.py` (rails from the netlist's
  lists only); tests updated where the old behaviour was removed on purpose.
- Files: `netlist_ir/`, `acceptance/`, `agents/{ir,spice,pipeline,junctions,export}.py`, `agents/verify/`,
  `agents/place/initial.py`, `agents/rubric/structure_lite.py`, `scripts/integration_ir_half.py`,
  `data/gallery_known_issues.json`, `docs/contracts/`, `runs/integration_ir/`, `tests/`, `README.md`,
  `change_logs/2026-12-03_shared_work/`

### 2026-12-03 · Zhaoting Zhou
- Created `project/` as the shared first version: an exact copy of `members/alemarefanim/` at commit
  `d35ba50` (2442 files; `__pycache__` not copied).
- Added this changelog.
- Files: `project/` (all), `project/CHANGELOG.md`
