# Work Plan — Zhaoting Zhou (Parsing & Verification · Evaluation Framework · Repository)

> Sources: `members/Zhaoting-Zhou/tasks/MY_TASKS_EN.md`, `plans-and-ideas/Team4_Review_English.docx` (agreed plan), `plans-and-ideas/Meeting_Notes.docx`, `references/FinalProjectTopic2 - Google Docs.pdf`.
> Status (2026-12-02): the deadline, presentation date and public dataset release date are all unknown; the repository has no code yet.
> Drafted by Claude and reviewed adversarially by Codex over 4 rounds (Codex's round-4 verdict: ready to finalize, no high-severity issues; its 3 medium comments are included). Chinese version: [WORK_PLAN_CN.md](WORK_PLAN_CN.md).

---

## 0. Five principles

1. **I am the start of the critical path.** Until `netlist.json` is settled, nobody else can start.
2. **The ground truth must be trustworthy.** The parser would rather reject a circuit (`parse_failed`) than output connectivity that might be wrong.
3. **Verification must not verify itself.** Reconstruct connectivity only from geometry and visible text, never from `net` fields in `layout.json`; before delivery, also check the line segments and pins **actually drawn** in the final SVG.
4. **Don't wait for others, but don't mistake a stub for integration.** Stubs are only for fault injection and standalone demos; "interfaces integrated" must be proven with teammates' real outputs.
5. **Minimum first, enhancements later.** Nothing from Section 7 until everything in Section 1 is done.

---

## 1. Minimum deliverable (must be done)

A **real, deterministic pipeline** (parse → structure → place → route → render → verify) that runs the whole public test set with one command and produces:

1. All SVGs for the public test set (including generated-but-failed ones, clearly marked);
2. A per-circuit list `submission/manifest.csv` (fields in M5);
3. Level 1 evaluation: generation rate, whole-circuit connectivity preservation rate, dual-check pass rate, per-net match rate (with coverage), and basic readability metrics such as crossings and overlaps;
4. Representative successes and failures;
5. **One** Level 2 attempt from Alessio (before/after figures + references + results/limitations), which I package and check;
6. README: method, setup, generation, reproducing the evaluation.

**First-version scope:** support only the dialects and devices that appear in the known samples; produce **flattened** schematics only (to be confirmed by the team); compare by exact "instance ID + type + pin partition".

---

## 2. Start card (can be done today)

| # | What | Who |
|---|---|---|
| 1 | Confirm in the group chat: deadline/presentation dates, weekly sync time, shared code in a root `src/` or in personal folders, who approves IR changes, flattened-only first version or not | **You** |
| 2 | `cd "$HOME/Desktop/7398/Final Project"` then `git pull` | You |
| 3 | Until the shared directory is agreed: `mkdir -p members/Zhaoting-Zhou/code && cd members/Zhaoting-Zhou/code` | You |
| 4 | In `code/`: `python3 -m venv .venv`, `source .venv/bin/activate`, `pip install networkx jsonschema pytest`; add `.venv/` to `.gitignore` | You (AI guides) |
| 5 | Hand-write `tests/data/rc_divider.sp` (V1 R1 R2 C1) and a hand-labeled `tests/data/rc_divider.expected.json`: device table + the `{(device, pin)}` list for each net | You write, AI checks |
| 6 | Register on Analog Canvas (https://analog-canvas.tokenzhang.com) and download about 10 netlists: simple ones, four-terminal MOS ones, ones with `.subckt` (aim to cover syntax features, not volume) | **You** |

**First acceptance artifact** (in `code/`):
- `python -m parser tests/data/rc_divider.sp -o out/rc_divider.netlist.json` produces the file;
- `pytest tests/test_parser.py` passes = the net-to-pin lists match `rc_divider.expected.json` exactly.

---

## 3. Milestones

### M0 (days 0–2) Decisions + samples
- You: start card steps 1 and 6.
- Survey sample syntax (dialect, continuation lines, subcircuits, `.global`, `.model`, body-terminal style, controlled sources) in `docs/netlist_dialects.md`, and fix the **first-version capability matrix** (what is supported, what is explicitly rejected).
- Read the evaluation section of Schemato and the connectivity-check method of EEschematic; note their metric definitions and statistical conventions.
- Done when: capability matrix + reading notes exist.

### M1 (days 2–7) IR v0 + minimal verifier + one real integration
**A. `netlist.json` v0** (`docs/ir_schema.md` + `schemas/netlist.schema.json`, with `ir_version`)
- Stable instance ID = hierarchical path (`X1.M3`); device type, polarity, full pin list (MOS defaults to D/G/S/B), source line number.
- **Nets keep their original names.** Node semantics depend on the dialect:
  - if supported dialects give different connectivity for the same input (e.g. whether `gnd` equals `0`), the **dialect must be specified explicitly** (CLI argument / manifest field), otherwise `parse_failed`;
  - `.global gnd` only declares scope; it does not make `gnd` equal `0`;
  - `vdd/vss` are never folded; a separate `role` hint (supply/ground/bias/io + confidence) is for layout only.
- Subcircuits: local nets get instance scope; port identity = instance path + port name; cross-level connections come only from instance port binding (`X1.OUT` and `X2.OUT` are never merged because of the same name); undefined subcircuit → `parse_failed`.
- Unexpanded `.include/.lib` that could affect devices/nets → `parse_failed`.
- MOS polarity cannot be inferred → `polarity: unknown`, neutral four-terminal symbol; "connectivity preserved" and "symbol determinable" are reported separately.
- Required cases (few but precise): `.global gnd` only; `gnd=0` under an explicit dialect; independent VSS; two instances with same-name ports bound to different parent nets; missing definition.

**B. Geometry and SVG conventions** (`docs/geometry_conventions.md` with Yaohui, locked by drawn examples)
- Shared integer grid; shared symbol library (symbol + position + rotation/mirror → pin anchor coordinates).
- Connection rules: first collect all segments at each coordinate and merge collinear continuous segments, then decide:
  - endpoints meeting → connected; a T-junction must have a junction dot, otherwise `ambiguous_t`;
  - crossing: dot → connected, no dot → not connected — regardless of whether segments are split at that point;
  - collinear overlap → `overlap_wire`; a pin/label anchor on a crossing point → error.
- Label merging: only nets that are global by dialect rule or netlist declaration (node `0`, nets declared with `.global`) merge across scopes; nets that merely look like supplies (e.g. `vdd`) but are not global stay in their hierarchical scope. `role` only selects the symbol; it never changes scope.
- The SVG connection layer may contain only **straight-segment** primitives (`<line>`, or `<path>` with only M/L), each with an `id`; junction dots are `<circle>`; symbol pin anchors can be computed from the symbol library.

**C. Minimal verifier (moved up to M1)**
- IR level: union-find reconstruction → device-set check → exact pin-partition comparison (open/short/wrong_pin) → external port identity.
- SVG level: read the **full segment** of each connection primitive after `transform` and match it one-to-one with IR segments; check extra primitives, visible junction dots, label text, pin anchors of known symbols, and that all wires, pins, dots and labels lie inside the `viewBox` (no clipping).
- Required to be correct only on the RC case and one MOS case.

**D. One real integration + minimal runner**
- Qian (structure/placement), Yaohui (routing + SVG) and I (parsing + verification) run one circuit end to end for real; Alessio confirms the verification report is usable as feedback, and we agree on the format and delivery date of his one Level 2 example.
- Meanwhile teammates develop their own modules in parallel against the v0 examples.
- Real integration passes → IR is frozen as v1; any later breaking change bumps the version and records the approver in the PR.
- Minimal runner: reads a two-line manifest, runs each item, saves results, continues after a single failure.

### M2 (weeks 1–2) Parser extension
- Hand-written, two layers: line/lexical layer (continuation lines, `*`/`;`/`$` comments, case, unit suffixes, `key=value`) → device layer.
- Extend devices and directives per the capability matrix; anything outside it gets a specific rejection reason.
- Tests: hand-written cases covering every item in the capability matrix, with expected outputs hand-labeled (AI drafts, you check each one); smoke test on the sample netlists (each either succeeds or gives a specific reason).
- On the day the public set is released: inventory the inputs (file count, formats) → run full parsing → failure-type statistics → fill the gaps.

### M3 (weeks 2–3) Verifier extension
- Richer diagnostics: error list (type/instance/pin/expected/actual/coordinates) + a text summary for the agent; interchangeable-pin whitelist (both ends of R/C/L; MOS D/S not swapped by default).
- `verify_report.json`: `ir_status`, `svg_status` (each `pass/fail/unverifiable`), whole-circuit exact match, per-net match rate.
- **Equivalence tests** (must give identical results): a no-dot crossing drawn unsplit / one line split / both lines split.
- **Fault tests** (must be detected): deleted wire, moved pin, added short, swapped external labels, missing junction dot, SVG middle path wrong with endpoints unchanged, wrong pin after mirroring, deleted SVG dot, shrunken `viewBox` causing clipping. Report case count, expectation and pass rate per class; zero false positives on correct cases.

### M4 (weeks 3–4) Accept/reject + fallback + agent integration
- Fix `configs/acceptance.yaml` before formal runs (confirmed in a PR by me, Yaohui and Alessio); look at rejection reasons on the dev set before choosing thresholds.
- L1: verification passes → hard metrics (device overlap, wire through symbol, label overlap) do not increase → fewer crossings is accepted; on a tie compare wire length, bends, area.
- L2: judged on explicit style goals (symmetry, alignment, signal flow, supply orientation), with a cap on readability regression relative to the accepted L1 layout.
- Compare against the most recent accepted layout, and also record the difference from the baseline.
- Record stop states separately: `connectivity_fail` / `metric_reject` / `normal_stop`. A normal stop returns the best verified result; N consecutive verification failures fall back to the baseline.
- **Delivery recovery chain:** final candidate SVG fails → last result that passed both checks → baseline that passed both checks → mark as failed; the manifest records the actual delivery source.
- Interfaces: `verify(netlist, layout, svg=None) -> report`, `accept(candidate, last_ok, baseline, stage) -> decision`.

### M5 (weeks 3–5) Evaluation framework + submission package
- `python -m eval.run --manifest <csv> --config <yaml>`: exception isolation and timeouts; per circuit, save every stage's JSON, SVG, logs, run time, tokens/cost, model name, prompt version, and raw API output where allowed.
- **Manifest fields per circuit:** `circuit, svg_generated, svg_path, ir_status, svg_status, delivered_from (final/last_ok/baseline/none), failure_reason`. Generated-but-failed figures keep their path and are marked. `svg_path` and `ir_status`/`svg_status` always refer to **the same delivered file**; on fallback, record the delivered figure and put the failed candidate's path and reason in that circuit's stage log. Official totals use the delivered figures; fallback rate is reported separately.
- Metrics (reported separately, with denominators stated):
  - generation rate = circuits with an SVG / all circuits;
  - whole-circuit connectivity preservation = IR pass / all circuits;
  - dual-check pass rate = IR pass and SVG pass / all circuits;
  - per-net match rate: computed only on comparable original nets, with coverage and the number of non-comparable circuits (e.g. `parse_failed`);
  - fallback rate; improvement rate in two paired stages, `baseline→L1` and `L1→L2`, each with valid pair count, coverage and the fraction actually improved over the full set;
  - readability metrics as absolute differences; cases with a zero baseline listed separately.
- Choose example cases stratified by complexity × failure type.
- Level 2: receive Alessio's example, check the before/after figures, references and results write-up, and package it.
- Reproducibility: archive inputs, configs, dependency versions and model outputs; `python -m eval.report <run_dir>` recomputes all tables without calling an API.

### M6 (last 1–2 weeks) README + report
- Start the README with the first runnable command in M1 and keep it updated.
- Report: the "Parsing & Verification" and "Evaluation" sections + contribution statement, in my own words.

---

## 4. Dataset collaboration (with Qian)
- List fields: source, citation (book and page / paper figure number), whether a reference schematic exists, who entered it, who checked it.
- Cross-set de-duplication (hash of the normalized connectivity graph), so the test set is never used to tune prompts/rules/weights.
- "Unseen sources" can only guarantee "not used during project development", not that the LLM never saw them in pre-training; say so honestly in the report.
- Before the public set is released, Analog Canvas results are pre-runs only, not official results.

## 5. Background knowledge (in the order needed)
1. Real netlist formats: device lines, `.subckt` scope and port binding, `.global`, node 0, unit suffixes (M0). Reference: the circuit description chapter of the ngspice manual.
2. Device terminal semantics: four-terminal MOS and body, BJT, controlled sources; pin positions of NMOS/PMOS symbols after rotation/mirroring (M1).
3. Schematic drawing conventions: junction dots, T-junctions, crossings, net labels, supply symbols (M1).
4. Evaluation conventions of Schemato / EEschematic (M0).
5. Union-find, segment geometry, SVG coordinates and `transform` (M1, learn while implementing).
6. Basic analog structures: differential pair, current mirror, cascode, two-stage op-amp — enough to write test netlists and read results.
7. Python engineering (dataclass, jsonschema, pytest, argparse); Git branches + PRs.

## 6. Things only you can do
- **Communication and decisions:** dates, code location, IR approver, flattened-only first version, dialect choice, geometry conventions, acceptance rules, metric definitions, dataset list, who signs off the real integration, Level 2 hand-off date; if the public set is late, ask the instructor about interim submission/late-submission rules.
- **Accounts and data:** register on Analog Canvas; download the course data when released; apply for and keep your own API key, never commit it.
- **Manual labeling:** expected outputs for parser tests (AI drafts, you check each one).
- **Cross-review:** ask a teammate to spot-check hand-entered netlists, pin mappings, final figures and the submission list; review others' work in return.
- **Before formal runs:** dataset list (Qian), routing-metric config (Yaohui), agent config (Alessio), verification/acceptance config (you) — each owner confirms in a PR.
- **Human A/B ratings** (designed by Alessio; aggregate from a manual CSV first).
- Commit/PR under your own identity; write your report sections yourself; be able to explain every piece of code in your module.
- Final sign-off on the submission package.

## 7. Enhancements (only after the minimum is done)
- Typed graph isomorphism (VF2) as an extra diagnostic;
- Devices/dialects outside the capability matrix;
- Full stratified charts (complexity × dataset × stage);
- Automated A/B aggregation (rater agreement, correlation with the VLM);
- Numeric comparison with Schemato/EEschematic;
- Verification of hierarchical (non-flattened) schematics.

## 8. Risks and fallbacks
- Tight deadline: stick to the Section 1 scope; defer everything in Section 7.
- Late data: pre-run on the Analog Canvas subset; rerun with one command when the data arrives.
- Teammate delays: stubs keep standalone demos possible, but the report/PRs must say "not integrated with the real module".
- Conventions not agreed: if the M1-B geometry conventions are not settled, do not extend M3 diagnostics (the M1 minimal verifier still gets built).
