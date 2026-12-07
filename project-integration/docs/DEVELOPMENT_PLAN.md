# Development plan: Agents module (Alessio Marella)

**My duties (team proposal):** L1 layout optimization agent, L2 critic + refiner, prompt design and feedback loops, textbook-based evaluation rubric, human/VLM evaluation design.

**Working principle:** build against my own version of the data format, with stand-ins for teammates' modules (routing, metrics, verification, rendering). Swap in the real modules when they exist. Only the information content has to match the team's format.

**Progress log:** [docs/PROGRESS.md](PROGRESS.md)

---

## Research framing (why Level 2 is a contribution)

AMSchem already covers Level 1: training-free, verifier-guided generation with visual feedback. It uses drawing conventions only as **hints while generating**. It never checks them on the finished schematic, and it scores readability by similarity to a single reference drawing.

**Level 2 = convention-conformance optimization:** take a schematic whose connectivity is already verified and improve a reference-free textbook-convention score. Connectivity is a hard constraint. The symmetry and grouping of matched structures are part of correctness too (they are part of what the schematic says, not of its looks: they show which devices are matched and which form a stage), so they may never get worse; they are not required to be perfect, because the textbooks themselves stagger matched pairs and cross half circuits. Level 1 metrics may never get worse.

- **C1:** Textbook Convention Rubric as a measurable objective (code checks + vision-model checks)
- **C2:** Hybrid critic grounded in circuit-structure IDs; critiques citing unknown IDs are rejected
- **C3:** Refiner limited to typed structural edits. Acceptance order: correctness (connectivity, then symmetry and grouping faults never more), then Level 1 non-regression, then improvement: fewer symmetry/grouping faults first, else a higher Level 2 score. The best version so far is always kept.
- **C4:** Measuring how well the vision judge agrees with humans, and which conventions actually need vision

---

## Status

| Step | What | Status |
|---|---|---|
| 1 | Data format (dataclasses + example circuits) | **Done v0.1**: format + 5T OTA; symbol pins match the gallery's; layout has port style and MOS body-shown fields; 4 more example circuits to add |
| 2 | Rubric checkers | **Code checks done**: R1–R7, R9, R11–R15 implemented and validated on 189 layouts (every break caught), plus the structural correctness checks SYM and GRP (calibrated against the human figures); R8, R10 and the vision halves of R7, R9 go to the vision model (step 5); weights and the human-figure validation still open |
| 3 | Edit language | **Done**: 15 typed operators (REORDER added 2026-12-02: stage 3's column ordering as an edit), strict JSON parser, preconditions from the structure; every broken copy repaired by its edits (1006/1006 including SYM and GRP, none rejected) |
| 4 | Agent loop with stand-ins | **Done**: mock Env, gate (symmetry/grouping never worse), rule-based critic/refiner (= baseline B3), JSONL logs; break-and-recover 961/1006 repaired (SYM 39/40, GRP 20/23) with the detour router (935 with the old one, 939 before the text check), connectivity, Level 1 and symmetry/grouping held in all 1006. Names placed by code since 2026-12-01: names touching the drawing 1,352 → 7 of 3,356; the gate counts what is left |
| 5 | Model layer (prompts, critique format, cache) | **Done**: Claude on each user's own Claude account (`python scripts/claude_account.py login`, `claude -p` in safe mode), cached and logged; vision critic (full rule definitions) and model refiner; the loop with both repaired 3/3 broken copies and replays from the cache; pairwise judge (both picture orders): 28/28 originals preferred over broken copies, 4/4 identical pairs "no difference", optional gate step (off by default); the critic alone (one picture, no code findings) described the break in 24/28; the loop with the judge in the gate still repaired 3/3, and the judge's 3 acceptances were 2 better and 1 no better by eye |
| 6 | Break-and-recover experiment | **Partly done**: code-only repair on all 1,006 broken copies (step 4) and the judge's known-answer check 28/28 (step 5); the full system on 3 cases only |
| 5b | L1 stage (proposal stage 5), with stand-ins for the initial placement (proposal stage 3) and the stage-4 recommendations, and a router that avoids running on another net | **Done v0.1**: every circuit from its SPICE netlist; code-only L1 on all 189 halves the weighted Level 1 problems (3,102 → 1,504), connectivity, symmetry and grouping held; L2 afterwards rubric 0.950 → 0.968 with Level 1 never worse; model agent on 3 circuits: better on 1, equal on 1, worse on the 23-device one |
| 7 | Evaluation design document | Not started |
| — | Provenance audit of all sources ([datasets/SOURCES.md](../datasets/SOURCES.md)) | **Done**: gallery redraws are AI-drawn; only AnalogGenie and the Image2Net validation set have human-made netlists |
| — | `verified93`: human-made netlist + figure, site-checked, fully SPICE-compatible (supports 2 and 6) | **Done**: 41 easy / 40 medium / 12 hard (was `verified100`; 7 Image2Net circuits left out) |
| — | `razavi_cmos96`: Razavi CMOS textbook figures with page numbers (supports 2, 6, 7) | **Done** |
| — | SPICE netlists for both sets (`spice/<id>.sp`, converted from the originals, nothing filled in; checked with ngspice) | **Done** |
| — | `validation100`, `razavi27` | Superseded (not human-made / no original netlist); folders gone |
| — | Dataset roles (2026-12-06, [datasets/subsets/l2_rule_split.json](../datasets/subsets/l2_rule_split.json)) | **Frozen**: `verified93` + `razavi_cmos96` (189, proto20 inside) are now the **development set**, used while the rules and the project change; the final **test set** is 56 new held-out AnalogGenie textbook circuits; 401 more figures form the **rule pool**. Folder names are unchanged |

---

## Where each proposal stage stands (2026-12-02)

The proposal's eight stages, with who owns each and what runs today. A stand-in is ours, to be replaced by the owner's module; the agents only read the shared format. `agents/pipeline.py` runs all eight on one SPICE netlist.

| # | Stage (owner) | Runs today | Missing |
|---|---|---|---|
| 1 | Parsing (Zhaoting) | Stand-in `agents/spice.py` (Zhaoting keeps ownership): SPICE to netlist.json, .subckt hierarchy flattened and recorded (`Netlist.hierarchy`), errors naming the line, `python -m agents.spice`; 189 human-made circuits with SPICE netlists | Zhaoting's parser |
| 2 | Graph analysis (Qian; written by me since 2026-12-01) | `agents/graph/`: typed device-net graph; block library matched by subgraph isomorphism (pairs, split pairs, cross-coupled pairs, cascode links); mirrors; common source, follower, common gate, active and passive loads, compensation, bias; signal-flow layering into stages with their nets; coupled groups; `structure.json`. Same stages and pairs as the old rules where they were right (checked on the 20) | CMFB, cascode mirrors as one block, pseudo-differential pairs |
| 3 | Initial placement (Qian; written by me on Qian's behalf since 2026-12-01) | `agents/place/initial.py` (baseline B1): a plan with no coordinates, then the grid (after AMSchem); symmetric blocks as one mirror image, switches lying flat, bias ports on each side; all 189 placed with no overlapping parts, weighted problems before L1 3,102 → 2,766. Column ordering by barycentric sweeps (`agents/place/order.py`, layered graph drawing's crossing reduction), which the L1 agents apply as the edit REORDER | Block templates (or model-proposed plans) for big circuits |
| 4 | Routing and evaluation (Yaohui) | Stand-ins in `agents/loop/`: Manhattan maze router (`maze.py`: Lee's algorithm with A*, never through a symbol or along another net; default since 2026-12-02; wires between the rails, at most 2 units beyond the outermost part or port), Level 1 metrics, code-placed names, renderer (PNG or SVG), recommendations (`recommend.py`), and since 2026-12-02 the IC/PCB heuristics in `evaluate.py` (congestion, routing complexity, symmetry and grouping quality; hints for the agents, an L1 option: 94 → 92 on the 20); rubric and SYM/GRP checks (mine). Yaohui keeps ownership | Yaohui's router and evaluation; net labels by the router; Schemdraw (stage 8) |
| 5 | L1 optimisation agent (me) | `agents/l1/`: loop and gate, code-only agent (old placement, all 189: weighted problems 3,102 → 1,504; on the 20-circuit set `datasets/subsets/proto20.json` with the new placement, graph analysis, maze router and the REORDER tool: placed 172 → 81 after L1, only crossings left, 4 min) and model agent (3 circuits, old placement; told about REORDER since 2026-12-02). Since 2026-12-02 the gate also keeps the grid (parts that shared a row or column still do, edge ports stay outside the parts) and the router keeps wires between the rails: on the 20, placed 169 → 96 after L1, drawings orderly. The proposal's score is an option (`--objective score`), compared blind in `results/l1_objective_ab.html` Since 2026-12-02 also Claude as the agent (`agents/l1/claude_agent.py`): it drives L1 through six tools on our MCP server (`workbench.py`, `mcp_server.py`), the code vetoes correctness only; on the 20 after L1 70 against code-only 96, rubric 0.953 Since 2026-12-02 (evening) stages 4 and 6 drive the code-only search: stage 4's hints, the verifier's shorts first (a gain by themselves), congestion and detours in the tie-break; on the 20, 94 → 90, every drawing's netlist matching the original | Claude given the new hints (new sessions); Score weights calibrated against a judge; wiring edits (net labels, wire shape); model agent on more circuits |
| 6 | Verification (Zhaoting) | Stand-in `agents/verify/` (Zhaoting keeps ownership): netlist read back from the drawing (union-find), typed pin-aware graph match (VF2), feedback by stage, metric comparison, fallback policy in the pipeline; used by both gates | Zhaoting's verifier |
| 7 | L2 critic + refiner (me) | Rubric R1–R15, SYM/GRP; code-only critic and refiner (961/1,006 broken copies; on the L1 output, rubric 0.950 → 0.968); model critic, refiner and pairwise judge (3/3, 28/28) | Rubric weights; the full system on more circuits |
| 8 | Final rendering (Yaohui) | Stand-in matplotlib picture | Publication-style Schemdraw SVG |

## Requirement: learning rules from the originals (professor, 2026-12-02) · split frozen 2026-12-06

**Status:** the split is frozen in [datasets/subsets/l2_rule_split.json](../datasets/subsets/l2_rule_split.json)
(scripts `scripts/datasets/rule_pool_audit.py` → `rule_pool_fetch.py` → `rule_split_queue.py` →
`rule_split_freeze.py`; decisions in [L2_RULES_DISCUSSION_CN.md](L2_RULES_DISCUSSION_CN.md) section 9):
- **development** (189): `verified93` + `razavi_cmos96`, proto20 inside. Already seen, so used for
  regression and tuning while the rules and the project change, never as the test.
- **test** (56): unused AnalogGenie textbook circuits (Razavi CMOS 18, Razavi RF 13, Johns-Martin 11,
  Allen-Holberg 9, Gray-Meyer 5; easy 40 / medium 12 / hard 4), each original figure checked against
  its netlist by hand. `agents/llm/split_guard.py` refuses their ids in every model prompt (called by
  `ClaudeCLI.ask` before the cache).
- **rule pool** (401): unused textbook figures the rules are induced from (figures only).
- Left out: circuits isomorphic to a development circuit, Camenzind (LTspice screenshots), and
  netlists that write an ideal source as a resistor (test only).


The model should learn new drawing rules by itself, by comparing our final schematics with the original figures. It needs a training set for extracting rules and a test set it never sees, for testing them.
- **Training set:** the circuits the model may look at (our final drawing, the original figure, their differences).
- **Test set:** held out. No picture, netlist or result of a test circuit reaches any prompt; it only checks learned rules.
- **Similar characteristics:** the same mix of tiers, circuit families (`family` in the index: opamp_ota, comparator, amplifier_basic, bandgap_reference, oscillator, rf, current_mirror_bias, other), books and device counts.
- **Different schematics:** no circuit in both sets, including the same circuit drawn in another book (checked by netlist graph matching, `agents/eval/netlist_match.py`).
- **Already-seen circuits count as training:** proto20 and every circuit the placement rules were tuned on by hand.
- **A learned rule:** a written convention plus a code check or placement rule, with the training circuits it came from. It is kept only if on the test set it brings our drawings closer to the originals without breaking correctness (connectivity, SYM, GRP).
- **Enforced by code:** the split is a file (`datasets/subsets/`); the code that builds prompts refuses test-set ids.
- **Order:** the split first, then the rule-proposing agent on the training differences, then the test that keeps or drops each rule.

---

## Step 1: Data format

- **Goal:** the three pipeline files (`netlist.json`, `structure.json`, `layout.json`) as dataclasses, with every field my agents need.
- **Build:** `agents/ir.py`; example circuits in `agents/examples.py`. 5T OTA done; still to add: two-stage Miller op-amp, cascode current mirror, folded cascode, fully differential amplifier with CMFB.
- **Depends on:** nothing. Align with the team's format later.
- **Done when:** every example circuit passes `check_*` and the round-trip tests pass.

## Step 2: Rubric checkers

- **Goal:** one code function per convention. Each returns a score from 0 to 1 plus the devices that break the convention.
- **Build:**
  - `agents/eval/gallery_adapter.py`: gallery project → `Netlist` + `Layout` (+ partial `Structure`)
  - `agents/rubric/checks.py` and `rubric.yaml` (criterion, scope, checker type, weight)
- **Validate:** human drawings should score high and deliberately broken copies low. This sets thresholds and weights.
  - Human drawings exist only as source figures (raster). The gallery redraws are AI layouts.
  - So decide how to score the human figures: vision model, box annotation, or both. See the open issue in PROGRESS step F.
- **Done when:** on the validation set, human drawings beat broken copies on every code-checked criterion by a clear margin.

**Rubric v0.2** (reviewed against the literature and Razavi's figures; evidence in [PROGRESS step J](PROGRESS.md)).
Sources:
- **RzT:** Razavi's text, *Design of Analog CMOS Integrated Circuits* 2nd ed. (book pages);
- **Rz:** Razavi figures in `razavi_cmos96` (figure ids cited);
- **AC:** Analog Canvas drawing guide and Razavi visual contract;
- **AMS:** AMSchem;
- **EES:** EESchematic;
- **P:** team proposal.

| ID | Convention | Scope | Checked by | Sources |
|---|---|---|---|---|
| R1 | Supply on top, ground at the bottom: VDD as one horizontal bar above all parts; ground symbols under the branches they end, at a common bottom level (no bottom rail needed). The principle: higher potential is drawn higher | Whole circuit | Code | RzT (p. 9, p. 34), Rz (all), P, AC |
| R2 | MOS drawn vertically, PMOS source up, NMOS source down; in a branch, higher potential drawn higher (where one transistor's low end meets another's high end, the first is above; this is why a PMOS degenerating an NMOS source sits below it, Razavi ag-14). Clocked pass switches are exempt: drawn horizontally (ag-386, ag-389) | Device / branch | Code | RzT (p. 9: "the source of the PMOS device is positioned on top as a visual aid because it has a higher potential"; p. 34), Rz, AMS ("device orientation, vertical ordering"), P |
| R3 | Signal flow left to right through cascaded stages; single-ended inputs at the left edge, outputs at the right. Differential circuits: inputs and outputs mirrored on both sides | Whole circuit | Code | Rz (ag-142, ag-405; ag-364, ag-84), P |
| R4 | Matched structures symmetric (the mirror-image and same-row parts are structural correctness, SYM below): differential pair with gates outward, tail centred below; the pairs hanging off it centred on a shared axis, which may be a second axis beside the pair (folded cascode, ag-329); those pairs may face either way (ag-364 cascodes share one bias line from the left). Mirror closure wire and shared gate line: not checked yet (need wires per device) | Block | Code | Rz (ag-344, ag-364, ag-84), AMS (18 block guides), AC, EES |
| R5 | Stages ordered left to right and drawn side by side (a stage's region holding another stage's device is structural correctness, GRP below) | Stage | Code | Rz (ag-142), P |
| R6 | Each branch (devices in series between supply and ground, cascodes included) stacked as one vertical column with aligned x. Capacitors (no branch current; load capacitors sit beside the node) and pass switches are left out | Branch | Code | Rz (ag-381, ag-364), AC |
| R7 | Auxiliary circuits (bias, start-up, CMFB) grouped apart on one side (left or right); bias nets labelled. Code part: free-standing auxiliary devices on one side; a mirror half next to its signal-path partner is exempt (Allen & Holberg Fig. P6.3-13, ag-988) | Stage | Code + vision model | Rz (ag-344 left, ag-383 right), AMS ("separation of signal, bias and feedback paths") |
| R8 | Feedback and compensation paths visible: a separate return route outside or below the forward path, bridging the stages it spans. No code proxy: it is a routing pattern (Razavi ag-276 draws the feedback divider vertically, with the return wire along the bottom) | Stage | Vision model | Rz (ag-251, ag-405, ag-344), AMS ("exposure of feedback connections"), AC |
| R9 | Global and distant nets as symbols or matching labels, not long wires; important internal nodes named. Code part: nodes passing one stage to the next are named (Razavi X, Y); tail nodes optional (named in ag-364, not in ag-84, ag-142, ag-329); long wires are R13's | Whole circuit | Code + vision model | Rz (X, Y, P nodes), AMS ("critical-net exposure", "treatment of global nets"), AC |
| R10 | Looks like a textbook figure overall: standard building blocks recognisable at a glance | Whole circuit | Vision model, pairwise only | RzT (redraws circuits so a familiar topology shows: p. 128, p. 277, p. 623), P, AMS (MOS rubric), EES (aesthetics), AC |
| R11 | Row alignment: MOS sharing both gate and source net (mirrors, current sources on one bias line) share a row (same y). Matched pairs on one row is structural correctness (SYM below). Vertical order is R2's job | Block / whole | Code | Rz (ag-344, ag-364, ag-381, ag-142), EES ("alignment") |
| R12 | Wiring conventions: a junction dot at every T-join, no four-way joins, crossings without dots; matched inputs get equal-length leads | Whole circuit | Code | Rz, AC (visual contract: dot = confirmed contact) |
| R13 | Compactness: part area at least ~36–45% of the drawing, close neighbours, no wire across empty sheet (more than ~4 device pitches), aspect ratio at most 3.5; repeated stages evenly spaced | Whole circuit | Code | AC (targets measured on human-drawn gallery circuits), Rz (ag-405), P ("grouping compactness") |
| R14 | Port styles: signal inputs and outputs as open circles at the drawing's edges; bias inputs as filled dots at the outer end of their gate line | Whole circuit | Code | Rz (all), AC (`port` vs `port-filled`) |
| R15 | Body connections drawn when not to the rail (3-terminal symbol otherwise); rail bodies may then be drawn too, for contrast (Razavi ag-22: both bodies dashed) | Device | Code | RzT (p. 9: "we usually omit these connections in drawing"; p. 34: bulk to the most negative / positive supply unless stated), Rz, data (9 circuits tie a body to its source) |

**Rendering, not layout** (for the renderer, Yaohui's and our stand-in): MOS symbols with an arrow on the source, so source and drain look different. Razavi prefers them over switch-style symbols "because the visual distinction between S and D proves helpful in understanding the operation of circuits" (p. 9). Analog Canvas's `textbook-3terminal` symbols already do this.

**Structural correctness, not in the score** (`agents/rubric/structural.py`): symmetry and grouping are part of the drawing's correctness, not its looks.
- **SYM:** each matched pair on one row; the half circuits not crossed; the differential pair drawn as mirror images.
- **GRP:** each stage in its own region, with no transistor of another stage or of the bias circuitry inside it.
- **Never worse, not pass/fail.** The gate never lets either fault count grow, whatever the gain elsewhere, and accepts an edit that removes a fault ahead of any style gain.
  - Checked against the human figures (PROGRESS step P): all 14 redraws that fail were drawn the same way by the textbook (Allen & Holberg stagger differential pairs with both gates left; cross-coupled halves drawn crossed), or were misread by the stand-in structure analysis.
  - A pass/fail verdict would call textbook figures wrong.
- **What R4, R5, R7 and R11 keep:** the habits around them (gates outward, tail centred, stages left to right, bias on one side, bias-line rows).

**Not in the rubric, but in the gate:** the Level 1 metrics from the proposal must never get worse:
- wire crossings, wires through symbols, device overlaps, label overlaps;
- wire length, bends, drawing area.

These are Yaohui's metrics; until they exist, the stand-in in step 4 computes them. Without them an optimiser could satisfy R1–R15 with a cluttered drawing, e.g. by stacking parts on top of each other to make them "aligned".

**Not in the rubric, but in the evaluation (step 7):** AMSchem's reference-based scores (same relative placement and orientation as the original figure, crossings and bends relative to it). They are needed for the AMSchem-Bench comparison. Our rubric stays reference-free.

## Step 3: Edit language

- **Goal:** the only way agents can change a layout. The model never writes coordinates or wires, so connectivity is preserved by design.
- **Operators:** `MOVE`, `ALIGN`, `MIRROR`, `FLIP` / `ROTATE`, `SWAP`, `ORDER_STAGES`, `STACK`, `PLACE_BIAS`, `LABELIZE`, `SPACE`, plus `NAME`, `SET_PORT_STYLE`, `SHOW_BODY` for rubric v0.2's R9, R14 and R15
- **Build:** `agents/dsl/`, providing `apply(edits, netlist, layout, structure) → new layout` plus the rejected edits with reasons, with preconditions checked against `structure.json` (for example, `MIRROR` only on pairs marked symmetric). Shared by the L1 and L2 agents. Geometric edits drop the wires (the router reruns).
- **Done when:** every operator is unit-tested, and invalid edits are rejected with a reason.

## Step 4: Agent loop with stand-ins

- **Goal:** the full critic → refiner → route → verify → gate loop, running before teammates' modules exist.
- **Build:** `agents/loop/`
  - `interfaces.py`: an `Env` with `route`, `metrics`, `verify`, `render`
  - `mocks.py`: router (L-shaped paths, with short detours so two nets never run on one line), Level 1 metrics, per-net connectivity check, matplotlib renderer
  - `text_place.py`: where each name goes (rail, port, device, net), chosen by code to keep clear of wires, symbols, dots and other names; the renderer draws it there and the metrics count what is left. The agents decide which nodes get a name, not where its letters go
  - `gate.py`: correctness first (connectivity; symmetry SYM and grouping GRP faults never more than in the current layout), then Level 1 must not get worse than in the starting layout (hard metrics not at all, including names touching the drawing; soft ones by at most 10 %), then fewer SYM/GRP faults or a higher Level 2 score (optionally, off by default: or the pairwise judge prefers it in both picture orders, with the Level 2 score not lower); best version so far is kept
  - Stop rules: no open violations, no improvement for 2 rounds, or 6 rounds maximum
  - Every step logged to JSONL
- **Done when:** the loop runs end to end on the example circuits, using the stand-ins and a dummy critic.

## Step 5: Model layer

- **Goal:** prompts and the model interface.
- **Build:**
  - Critic, refiner and pairwise-judge prompts (the judge runs both image orders and takes a majority vote)
  - JSON schema for critiques, and a grounding filter that drops critiques citing unknown IDs
  - API wrapper with a response cache (hash of prompt + image) and token counting
- **Done when:** the critic returns schema-valid critiques on validation pictures, and reruns hit the cache.

## Step 6: Break-and-recover experiment

- **Goal:** the first result that needs no teammate code.
- **Build:** `agents/eval/perturb.py` and `recovery_exp.py`
  - Break human drawings in known ways: flip PMOS, swap stage order, break symmetry, move the bias network
  - Run the code-only search (B3) and the full system on the same cases, and measure how much of the rubric score comes back
  - Reuse the broken-vs-original pairs as known-answer tests for the vision judge (the original should win)
- **Done when:** there is a recovery table for B3 vs the full system, plus the judge's accuracy on the known-answer pairs.

## Step 7: Evaluation design document

- **Goal:** the human study and the plan for checking the judge.
- **Build:** rating protocol, A/B question ("Which is closer to how a textbook or ISSCC paper would draw this circuit?"), rater instructions, a simple HTML rating form.
  - The form also asks AMSchem's five readability aspects (layout clarity, wire cleanliness, spacing and alignment, text legibility, visual balance), so our human scores can be compared with theirs.
- **Success criteria, written down before any results:**
  - No connectivity regressions
  - Full system beats B1 on the code score for at least 70% of circuits, with no Level 1 metric worse by more than ε
  - Humans prefer the full system over B1 more than 60% of the time, p < 0.05
  - Vision judge agrees with humans to within about 10 points of how well humans agree with each other
- **Done when:** the team has reviewed the document and 1–2 raters have piloted it.

---

## What I will need from teammates (at integration)

- **Qian (`structure.json`):** stage IDs in signal-flow order, matched pairs with their symmetry axes, cascode chains, bias-network membership
- **Initial placement (proposal stage 3):** written by me on Qian's behalf since 2026-12-01 (`agents/place/initial.py`, no longer a stand-in). From Qian: agreement on the plan format (`Plan` in that file) if Qian extends it, e.g. with more block templates
- **Yaohui (Step 4):** routing, metrics and PNG rendering, callable as a deterministic function that finishes in a few seconds. The router is Manhattan and never runs a wire through a symbol or on top of another net's wire or pin (our stand-in: the maze router, `agents/loop/maze.py`). The recommendations of proposal stage 4 as a list of items, each naming the devices and nets involved and where (our stand-in: `agents/loop/recommend.py`), which is what the L1 agent reads. The renderer places every name (rail, port, device, net) clear of wires, symbols and other text, and the metrics count any name it could not place clear (our stand-in: `agents/loop/text_place.py`, `text_clashes`); the agents only decide which nodes get a name. His "symmetry-preservation score for matched structures" (proposal, Level 1) means the same as my SYM check: agree on one implementation, used by the gate as a correctness constraint
- **Zhaoting (Step 6):** `verify(layout) → pass/fail + differences`, callable

## Folder layout

```
agents/
  ir.py  examples.py  spice.py    # step 1 (+ SPICE reader)
  rubric/  checks.py  structural.py  rubric.yaml  structure_lite.py   # step 2 (structural: SYM/GRP correctness;
                                         # structure_lite: net roles, switches, the old rules; analyze() runs agents/graph)
  graph/  typed_graph.py  blocks.py  analysis.py        # the structure analysis (proposal stage 2): netlist -> structure.json
  dsl/  edits.py  apply.py  geometry.py   # step 3
  loop/  interfaces.py  mocks.py  symbols.py  text_place.py  gate.py  rule_agents.py  loop.py   # step 4
         maze.py                                        # the Manhattan maze router (proposal stage 4 stand-in)
         recommend.py                                   # stand-in for the stage-4 recommendations
  place/  initial.py                                    # the initial placement (proposal stage 3): plan, then grid
          order.py                                      # column ordering by barycentric sweeps (REORDER, for the L1 agents)
  l1/  loop.py  rule_agent.py  model_agent.py  prompts/ # the L1 stage (proposal stage 5): loop + gate, code-only and model agents
  pipeline.py                                           # the proposal's 8 stages on one SPICE netlist
  llm/  claude_cli.py  account.py   critic/  vision_critic.py  prompts/   refiner/  llm_refiner.py  prompts/
  judge/  pairwise.py  prompts/   # step 5 (judge: R10, C4; also an optional gate signal)
  eval/  gallery_adapter.py  netlist_match.py  perturb.py  oracle.py  recovery_exp.py  judge_calibration.py
         critic_calibration.py  pages.py  subsets.py   # steps 2, 3, 5, 6 (pages: the review pages' shared style;
                                                       # subsets: named subsets of the dataset, datasets/subsets/)
scripts/   (2026-12-04: grouped into pipeline/ delivery/ reports/ datasets/; claude_account.py stays here)
           make_fixtures.py  select_validation_set.py  select_verified_set.py  fetch_originals.py  to_spice.py
           check_gallery_adapter.py  run_rubric.py  check_dsl.py  run_loop.py
           claude_account.py  check_vision_critic.py  check_model_loop.py  check_judge.py  check_critic_alone.py
           make_judge_page.py  make_loop_judge_page.py  check_text_clearance.py  make_text_page.py
           check_l1.py  check_l1_model.py  make_l1_page.py  make_subset.py
tests/fixtures/  five_t_ota/
datasets/  verified93/  razavi_cmos96/  sources/  subsets/  gallery-download/  SOURCES.md   (docs/PROGRESS.md: the work log)
           #   subsets/proto20.json: 20 textbook circuits (12 easy, 4 medium, 4 hard) for ~2-minute checks
           #   each set: index.*, spice/<id>.sp, original/<id>/, svg/, png/, browse.html, gallery_check.csv, rubric_scores.csv
results/   (outputs; per-run folders and the Claude cache in results/runs/)
           rubric_summary.json
           judge_check.json/.html  critic_check.json  critic_check_review.json   # step 5 results and review pages
           model_loop_check.json  model_loop_judge_check.json  model_loop_judge.html  model_loop_judge_review.json
           text_clearance.json/.html   # names clear of the drawing, before and after
           l1_check.json/.html  l1_model_check.json   # the pipeline from the netlist: placement, L1, L2
tests/
```
