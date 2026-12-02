# My Tasks — Zhaoting Zhou (@Pssumu)

**Project:** EECE 7398 Final Project Topic 2 — Netlist-Driven Circuit Schematic Visualization (Team 4)
**My module:** Parsing & Verification (+ evaluation framework, GitHub repository and documentation)

Sources: `plans-and-ideas/Team4_Review_English.docx` (agreed plan), `plans-and-ideas/Meeting_Notes.docx` (meeting with the professor), `references/FinalProjectTopic2 - Google Docs.pdf` (topic).

---

## 0. Where my work sits in the pipeline

```
SPICE netlist
  └─[1] Parsing (ME)  ───────────► netlist.json   (ground truth: connectivity only)
        [2] Structure analysis (Qian)  ► structure.json
        [3] Initial placement (Qian)   ► layout.json  (baseline)
        [4] Routing + metrics (Yaohui) ► routed layout.json + SVG + metrics
        [5] L1 agent (Alessio)  ──┐
        [7] L2 Critic/Refiner ────┤
                                  ▼
        [6] Verification (ME)  ── pass → accept  /  fail → feedback to [5]/[7]  /  repeated fail → fallback to baseline
        [8] Final rendering (Yaohui)
  Evaluation framework + benchmark report (ME) runs over the whole test set
```

Core principle of the project: **connectivity comes from the netlist and is handled by deterministic code; agents only decide placement and presentation.** My parser and verifier are what make that guarantee real.

---

## 1. Shared work in week 1: define the JSON IR (with everyone)

- [ ] Agree on the IR schema for `netlist.json`, `structure.json` and `layout.json` (device type, position, orientation, group, pin-to-net mapping, wire segments, labels).
- [ ] Since `netlist.json` is the first file in the chain, **I draft its schema first** and propose it to the team.
- [ ] Write the schema down in the repo (e.g. `docs/ir_schema.md` + a JSON Schema file) and provide 2–3 example files.
- [ ] Agree with Yaohui on how routed wires and net labels / rail symbols are written into `layout.json`, because the verifier must reconstruct connectivity from exactly that.

## 2. Step 1 — Netlist parser → `netlist.json`

Goal: read a SPICE netlist and output connectivity only (no positions). This is the ground truth for verification.

- [ ] Parse device lines: MOS `M` (D/G/S/B + model + W/L), `R`, `C`, `L`, sources `V`/`I`, diodes `D`, BJTs `Q`, controlled sources `E/F/G/H`, subcircuit instances `X`.
- [ ] Handle `.subckt` / `.ends` hierarchy (keep hierarchy, and optionally provide a flattened version).
- [ ] Handle real-world syntax: `+` continuation lines, `*` / `;` comments, case-insensitivity, parameters (`key=value`), `.include`/`.lib` (at least skip gracefully), `.global`.
- [ ] Normalize nets: ground aliases (`0`, `gnd`, `GND`, `vss`), recognize supply / ground / bias / I/O nets and mark them (useful for rails and labels).
- [ ] Classify device types and pin roles explicitly (NMOS vs PMOS, D/G/S/B), so downstream modules never re-parse the netlist.
- [ ] Clear error messages for unsupported lines; never silently drop a device.
- [ ] Check the netlist format used by Analog Canvas and the Schemato dataset (and Spectre if needed), and make sure the parser can read them.
- [ ] Unit tests with small hand-written netlists (CS amp, diff pair, current mirror, two-stage op-amp, a `.subckt` example).

## 3. Step 6 — Pin-aware connectivity verification

Goal: after every optimization/refinement round, prove that the drawn schematic still matches the original netlist.

- [ ] **Reconstruct a netlist from the routed schematic** (`layout.json`): follow wire segments and junctions; merge nets that share the same net label or rail symbol (VDD/GND).
- [ ] **Typed, pin-aware graph matching:** build a bipartite graph (device nodes ↔ net nodes, edges labelled with pin roles) for both the original and the reconstructed netlist, and compare them by graph isomorphism with device-type and pin-role matching (e.g. `networkx` isomorphism with `node_match` / `edge_match`).
- [ ] Handle interchangeable pins correctly (two terminals of R/C/L; optional MOS drain/source swap, configurable).
- [ ] Outputs:
  - Whole-circuit exact match (pass / fail)
  - Per-net match rate
  - A **human- and agent-readable diff**: which device pin is connected to the wrong net, missing/extra connections, shorted or open nets. This is fed back to Step 5 or Step 7.
- [ ] **Accept/reject logic:** compare the readability metrics from Step 4 with the baseline and the previous iteration; a change is accepted only if connectivity passes and metrics do not get worse (exact rule to agree with Yaohui and Alessio).
- [ ] **Fallback:** after N consecutive failures, revert to the baseline layout and log it (this feeds the fallback rate).
- [ ] Tests: deliberately broken layouts (swapped pins, missing wire, two nets accidentally merged) must be caught.

## 4. Evaluation framework and benchmark reporting

Goal: one command that runs the whole pipeline on a test set and produces the numbers for the report.

- [ ] Batch runner: run all circuits in a test set, keep going if one crashes, save all outputs (JSON, SVG, logs) per circuit.
- [ ] **Correctness metrics (my responsibility):**
  - Successful-generation rate
  - Connectivity preservation rate (exact whole-circuit match and per-net match)
  - Fallback rate (fraction of circuits reverting to the rule-based baseline)
  - Agent improvement rate (fraction of circuits where the agent measurably improves on the baseline)
  - Average improvement over baseline in readability metrics
- [ ] **Collect and aggregate** the L1 readability metrics computed by Yaohui (crossings, overlaps, wires through symbols, label overlaps, wire length, bends, area, symmetry score) and the L2 scores from Alessio's rubric / VLM judge.
- [ ] Results tables (CSV/Markdown) + plots, broken down by circuit complexity, and a baseline vs. agent vs. L2 comparison (ablation).
- [ ] Pick representative **success and failure cases** for the report (the professor said: show a few examples as visual evidence, back them with numbers).
- [ ] Run on: the common test set provided by the course (when released), our own custom benchmark (collected by Qian), and an unseen-source test set (see Section 5).
- [ ] Track API cost / runtime per circuit (the professor recommended starting with an LLM API).

## 5. Points from the professor meeting that affect my part

- [ ] **Read first:** the Schemato paper (`references/Schemato_2411.13899.pdf`) and the Analog Canvas dataset (sign up at analog-canvas.tokenzhang.com; ~5,000–8,000 netlist/schematic pairs). Check what netlist format they use and whether the parser handles it.
- [ ] Reproduce/compare: for the evaluation, include a comparison with what Schemato/EEschematic report where possible, and think critically about their metrics — find gaps we can improve on.
- [ ] **Own test set from unseen sources:** a held-out split of the existing dataset is *not* enough. Work with Qian to collect netlists the model has never seen (textbooks, other open-source circuits) and make sure the evaluation framework reports results on it separately.
- [ ] **Numerical metrics** for (a) readability and (b) closeness to the target (textbook/paper) style. The team promised to define these; I make sure they are implemented in the evaluation framework and reported consistently.
- [ ] **Time management:** clear individual task, work in parallel, regular sync points. Keep my parser output stable early so others are not blocked.

## 6. GitHub repository and documentation

- [ ] Maintain the repo `Pssumu/EECE7398-Team4-Project` (folder structure, `.gitignore`, rules in README/AGENTS.md).
- [ ] Set up the code layout for the pipeline (e.g. `src/` with one package per stage, `tests/`, `data/`, `results/`), dependency file, and a simple CI (run tests) if time allows.
- [ ] Final **README** required by the course: method, setup, how to run the generation pipeline, how to reproduce the reported evaluation.
- [ ] Track progress through branches and pull requests (grades are adjusted by individual contribution).
- [ ] Commit as **Zhaoting Zhou**.

## 7. Shared deliverables (with everyone)

- [ ] Human A/B rating study (also used to check whether the VLM judge is reliable).
- [ ] Test-set analysis.
- [ ] Final report: write the **Parsing & Verification** and **Evaluation** sections; contribution statement for me.
- [ ] Presentation.

Course required deliverables (from the topic): (1) all generated schematics for the common test set + Level 1 evaluation (connectivity preservation, readability metrics, successes/failures/limitations); (2) at least one Level 2 improvement attempt; (3) GitHub repo with README. Items (1) and (3) depend heavily on my module.

---

## 8. Interfaces with teammates

| Teammate | What I give | What I need |
|---|---|---|
| Qian Zhou (structure + placement + dataset) | `netlist.json` + schema, early and stable | Custom benchmark netlists (+ reference schematics) |
| Yaohui Ye (routing + rendering + metrics) | Verifier result + diff | Routed `layout.json` format (wires, junctions, labels), readability metric outputs |
| Alessio Marella (agents) | Verification diff as agent feedback; accept/reject decision | Agent loop hooks; L2 rubric/VLM scores to aggregate |

## 9. Suggested order

1. Week 1: IR schema (team) + parser MVP on simple circuits; read Schemato and Analog Canvas.
2. Week 2: parser complete + tests; verifier MVP (isomorphism on hand-made layouts).
3. Week 3: verifier diff + accept/reject + fallback integrated with the agent loop; evaluation runner MVP.
4. Week 4+: full benchmark runs (common test set, custom set, unseen-source set), tables/plots, README, report sections.

(Exact dates to be set at the team's timeline meeting.)
