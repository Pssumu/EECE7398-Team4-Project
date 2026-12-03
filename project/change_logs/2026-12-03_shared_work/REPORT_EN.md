# Change report: SHARED_WORK items 1–5 (the parts that do not wait for Yaohui)

- Date: 2026-12-03
- Done by: Claude (Claude Code) at Zhaoting's request; independent review by Codex (section 6).
- Readers: Zhaoting, Yaohui, Alessio.
- Step-by-step log (Chinese): [LOG_CN.md](LOG_CN.md). Chinese report: [REPORT_CN.md](REPORT_CN.md).
- Scope: `project/` only. Nothing under `members/` was changed (not Alessio's original, not Yaohui's files,
  not Zhaoting's shared fixtures). Committed through a PR, merged after Zhaoting's review.

## 1. Summary

| # | Item | What was done | Status now |
|---|---|---|---|
| 1 | IR final form | Parser extended to the v1 device set; adapter 0.2 → `ir.py`; all 8 Alessio update points; 2 new checks in the 0.2 checker | Every rule has code and tests; the 1.0 freeze waits for item 4's second half |
| 2 | Geometry and SVG convention | Shared junction rule; Layout layer: a T needs a dot; SVG-layer verifier (Z3) | The 5 decided points are implemented; the open points wait for Wednesday with Yaohui |
| 3 | Shared fixtures | The parser and the adapter regenerate the truth and the 0.1 file identically; both layers give the expected results | Waiting for Yaohui's review of `layout.json`, the location and the font |
| 4 | Real end-to-end run | First half: ag-1605 from SPICE to the IR-layer check, 13/13 nets exact | Second half waits for Yaohui's Y3 |
| 5 | Interface | (a) report 0.2 brought into project, with the SVG-layer fields | (b) deferred to before Z5, as decided |

Tests: `project/` had 108; now **431**, all passing (`cd project && python -m pytest tests`), including 115 regression tests added over Codex's six review rounds (section 6).

## 2. New code (all in `project/`)

| Where | What |
|---|---|
| `netlist_ir/parser.py` | SPICE → 0.2 truth. Zhaoting's parser, extended: `.subckt` flattening, sky130 `XM/XQ`, `M/Q/D/J/F`, `.global`, `.model`, top-cell detection; anything unsupported fails with a reason code |
| `netlist_ir/check.py` | 0.2 checker (schema + R1–R10), new: R6 `0` + `gnd`, R8 control source in the same scope |
| `netlist_ir/adapter.py` | 0.2 → `agents/ir.py` Netlist, for the downstream stages only; refuses whole circuits v1 cannot draw |
| `acceptance/` | Final acceptance (report 0.2): IR layer (Zhaoting's verifier) + **new SVG layer** `svg.py` + `convert.py` (Layout → verifier input) |
| `agents/junctions.py` | The one junction-dot rule, shared by router, renderer and Layout-layer checks |
| `agents/export.py` | Export step: a net's overlapping collinear pieces merged (allowed by item 3 decision 8) |
| `agents/pipeline.py` `run_from_spice` | Formal flow: 0.2 parse → adapt → stages → export → acceptance against the **original 0.2** document |
| `scripts/integration_ir_half.py` | Item 4, first half; results in `runs/integration_ir/` |
| `data/gallery_known_issues.json` | 13 gallery drawings that disagree with their original netlist |
| `docs/contracts/` | project copies of `ir_schema.md`, `netlist_dialects.md`, `verifier.md`, each with a note on what differs |

## 3. Changes to Alessio's code (the project copy)

| Update point | File | Now |
|---|---|---|
| 1 | `agents/pipeline.py` | The formal entry does not use `spice.py`; acceptance is against 0.2 |
| 2 | `agents/spice.py`, `rubric/structure_lite.py` | A subckt-local `vdd/vss` is no longer merged with the top by name; `rails()` uses only `supply_nets/ground_nets` (filled by the adapter from role hints) |
| 3 | `agents/spice.py` | An undefined subckt is an error, not a black box |
| 4 | `agents/spice.py` | A BJT substrate is an error, not hidden in `params` |
| 5 | `agents/ir.py` | `load_json` checks the version, field types, point lengths, missing and unknown fields |
| 6 | `agents/verify/extract.py` | Ports and name tags must touch a wire, rail or pin; external ports must be written |
| 7 | `data/gallery_known_issues.json` | 13 circuits listed; `tests/test_loop.py` requires each to fail for its listed reason |
| 8 | `extract.py`, `match.py`, `place/initial.py` | Body rule B + M1: a hidden body is put back on its default rail and compared; M1 draws all bodies; `typed_match` compares bodies |
| item 2 | `extract.py` | A T joins only with a dot; an undotted T between different nets is still reported as a short, so the gates are not looser |

Impact check: after the fix round, proto20 is **identical to before any change** (17/20 exact, 20/20 ok, every
per-circuit figure the same; in the first round ag-983 went from 2 to 3 shorts, and the arm-based rule brings it
back to 2).

## 4. Results

- `hier_example.sp` and both fixtures' `netlist.sp`: the parser's output is **identical** to the hand-written
  0.2 files; the adapter's output is **identical** to the hand-written `netlist.ir.json`.
- All 12 Analog Canvas samples parse; all 189 project dataset netlists parse and adapt.
- All 8 fixture cases give **the results in `expected_verify.json` on both layers** (the SVG layer used to be skipped).
- `convert.to_geometry` rebuilds the fixtures' `geometry.json` exactly from `layout.json`, so the project's
  shared junction rule agrees with Yaohui's `_junctions`.
- Item 4, first half (MockEnv stand-in router):

| Circuit | Result |
|---|---|
| **ag-1605** (main pick: `.subckt`, `X1 opamp` instance, `.global VDD`, 15 four-pin MOS, 2 pnp) | **IR pass, 13/13 nets** |
| ag-1635, amsnet-749, amsnet-771, ar-3919, dtdv69ap92, kcenscf4hr, pazc8qrrzy | IR pass |
| ar-3999, i2n-1040, i2n-236 | Refused by the adapter as the rules say (4-pin npn, JFET, CCCS) |
| tapx4d26wf (32 devices) | **Fail**: 14/24 nets (13/24 before the fix round); shorts and undotted crossings from the stand-in router on a large circuit |

  Before the export step, ag-1605, ag-1635 and kcenscf4hr also failed, because the stand-in router leaves
  same-net collinear overlaps.

## 5. Decisions and actions needed

**Zhaoting to confirm** (implementation choices I made):
1. R/C/L without a value: now a warning `value_missing` instead of an error (none of the 189 dataset
   netlists have values). A node that looks like a value (e.g. `1k`) is still an error.
2. A top port that touches no device: dropped from `ports` with a warning `unused_port` (tapx4d26wf's `c2b`).
3. `M` and `Q` lines are supported (dialect doc §5, open point 3); polarity from `.model`, else the model
   name, else `unknown`, which the adapter refuses. A diode without `.model` gets `model_not_defined`.
4. ag-1605 as the item 4 circuit.
5. The export step `agents/export.py` in the formal flow (it does nothing once Yaohui's router merges by itself).
6. One fix in the fixtures (your file, not changed): `five_t_ota/bad_pin_misaligned/expected_verify.json`
   writes the pin as `"D"`; the report uses the 0.2 lower-case `"d"`.
7. Whether to update the status table and log in `SHARED_WORK_CN.md` (not touched: only `project/` was changed).
8. Codex's 4 questions for confirmation (section 6). Questions 1 and 3 are points 1 and 3 above. Question 2: a
   top port that touches no device is dropped from `ports`; should 0.2 keep the original interface and its
   order separately? Question 4 is for Yaohui (point 7 above).
9. R15 scoring changed: no more Razavi "contrast" bonus; it now uses rule B + M1, like placement and
   acceptance. This changes Alessio's rubric scores. Do you agree?
10. Whether to commit (nothing is committed yet).
11. ~~Whether to fix Codex round 2's 14 findings~~ → **decided**: fix them, finding 5 option A (keep the two Layout trade-offs); see section 6, round 3.

**Yaohui**: he answered in section 2 of `YAOHUI_ALIGN_CN.md` (commit `1ae1efc`). His answers are implemented
as first-version candidates; he should confirm them with the fixtures before they are frozen.
1. Coordinate tolerance: all transforms applied first, then `1e-6`. **Implemented**; an unreadable transform is
   unverifiable.
2. Font: DejaVu Sans, measured as the glyph ink box with matplotlib's `TextPath`. **Implemented**, recorded in
   `metrics.svg.text_measure`: `DejaVuSans.ttf` from matplotlib, Version 2.35, matplotlib 3.11.2. He should
   confirm this font file and this way of measuring.
3. A label or port on an undotted crossing is refused. **Implemented.**
4. Id encoding. **Implemented** in `acceptance/convert.py` (`enc` and `dec`); his renderer must use the same rule.
5. A same-net crossing in the middle of both wires gets a dot. **Done** in `project/agents/junctions.py`; his
   `_junctions` needs the same change, or can call the project function.
6. Label leaders marked `data-kind="label-leader"`. **Implemented.** He also asked us to agree how to treat a
   leader that overlaps its own net, a device outline, another leader or text, and what spacing to allow; that
   is still open. For now a leader that touches a wire, pin or dot of another piece is an error, and the text
   must be within 1 grid of the leader's end.
7. My own choices, not yet confirmed with him:
   - the pin anchor is the lead's outer end (the end farther from the symbol's centre), and the inner end must
     touch the symbol;
   - a label's anchor is its `<circle>` marker or the start of its leader;
   - rail and port text must be within 1 grid;
   - SVG features the checker cannot judge (`clip-path`, `<use>`, curved wires, and so on) make the SVG layer
     unverifiable.

**Yaohui, new in round 3** (provisional defaults, from Codex's open questions):
- Text that names no font or only `sans-serif` is measured as DejaVu Sans with the warning `font_assumed`. Should SVGs be required to say `font-family="DejaVu Sans"`? The fixtures say `sans-serif`.
- Which DejaVu Sans file and version to fix? Currently matplotlib's Version 2.35.
- What may a label leader touch, and is the 1-grid text spacing a formal gate?
- Font weight, italics, letter spacing and baseline shifts are `font_unmeasurable`.

**Alessio**:
1. Leave out, or report apart, the 13 circuits in `data/gallery_known_issues.json` when evaluating against
   the gallery (10 with an extra ground `0` in the drawing, ag-1072's bodies, ports drawn off their wire in
   ag-413 and ag-1108).
2. His `agents/verify` now needs a dot at a T, ports that touch their net, and compares bodies; the L1/L2
   gates are a little stricter.

## 6. Codex review

**Round 1** (run_id `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`): needs changes. Codex
reported 14 findings (7 high, 6 medium, 1 low) and asked 4 questions, listed in section 5, point 8.

| # | Finding | Fix |
|---|---|---|
| 1–3, 13 | The parser silently splits or merges nets: case-only spellings, a port written `0`, a name collision two levels deep, ambiguous `Q` lines and `OFF`. Values such as `2e`, `2e999` and `1e-999` are misread | All refused, or read as not a number |
| 4 | The SVG layer counts hidden, moved or clipped elements as drawn | SVG layer rewritten: transforms, styles, visibility; unsupported features make it unverifiable |
| 5 | Pin, rail-text and label anchors can drift from the picture | Outer-end pin anchors that must touch the symbol; text-distance checks; label-leader checks |
| 6 | A port drawn on a wire that reaches no device passes | Both layers require a port to reach a pin of its net |
| 7 | Splitting a wire changes how a T or a crossing reads | Both layers now decide by arms |
| 8 | A net reached only by implied bodies is not compared | It gets its own piece and is compared |
| 9 | R15 still uses the old body rule | Rule B + M1 |
| 10 | Two wrong dots hide each other | All are taken out together, then each is judged |
| 11 | The CLI treats input errors as crashes, and `data-grid=0` divides by zero | Reported as unverifiable, exit code 2 |
| 12 | The formal flow renders the layout from before export | It renders the exported layout |
| 14 | The tests are weak | 40 new regression tests |

The fix for each finding is in [LOG_CN.md](LOG_CN.md), section 15. After the fixes:
- 356 tests pass;
- all 189 dataset netlists and all 12 samples parse;
- proto20 is identical to before any change;
- the shared fixtures still give the expected results on both layers.

**Round 2 (re-review)**: verdict **changes needed** (run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`).
- Round-1 findings: **6 resolved** (1, 2, 8, 9, 10, 12), **8 partly resolved** (3, 4, 5, 6, 7, 11, 13, 14).
- 14 findings this round (7 high, 5 medium, 2 low). The main ones:
  - SVG segment-ID collisions can read two separate wires as one net.
  - Some invisible styling still passes: `!important`, `stroke-dasharray`, a zero-size root, invalid path commands.
  - A pin counts as touching its symbol whenever it is inside the device's overall box.
  - On the Layout layer, a port drawn only as a floating rail is not caught.
  - Codex judges the two Layout trade-offs to break decision 2: a Wire's own segments always join, and a pin joins a single straight line.
  - The SVG layer does not check same-net crossings that have no dot.
  - The parser wrongly rejects BJTs with numeric model names, and top-level `.subckt` ports that share a `.global` name.
  - The coordinate tolerance is applied in grid units, not root user units.
  - Undeclared fonts are measured as DejaVu Sans.
  - Inputs such as `devices: null` or `1e999` crash.
  - Two rails of one net get the same ID.
  - Some tests do not assert enough.
- Whether to do a round 3 is for Zhaoting to decide (section 5, item 11). Codex's 2 open questions go to Yaohui: what label leaders may touch and whether the text-spacing check is a formal gate; which DejaVu Sans file to fix.

**Round 3 fixes** (Zhaoting: fix them; finding 5 option A). Each change is listed in [LOG_CN.md](LOG_CN.md) section 16.
- SVG layer:
  - every segment gets its own internal key, so ID collisions no longer merge nets, and every id in the document must be unique;
  - `!important`, dashes, a zero-size root and invalid path data are no longer let through;
  - clipping is checked for every painted element in the document, miter corners included;
  - a pin must touch the shapes actually drawn for its symbol;
  - a label may have only one leader, and rail text that could belong to more than one piece is an error;
  - the coordinate tolerance is in root units, and `data-grid` must match the Layout grid (`grid_mismatch`);
  - an unconfirmed font gives the warning `font_assumed`, and glyph-changing styles give `font_unmeasurable`.
- Both layers: two lines of the same net crossing without a dot give `missing_junction`, even when the net is connected elsewhere.
- Layout gate:
  - named rails must reach a pin of their net;
  - under option A the two trade-offs stay, but a pin on the middle of another net's line is always reported as a short.
- Parser:
  - BJT lines with numeric model names: each reading is judged on its own;
  - the top subckt may expose a `.global` net as a port;
  - underflow is judged on the exact decimal text;
  - both micro signs are accepted.
- Robustness: `devices: null` and the like give `layout_unreadable`; SVG overflow or a decoding error gives `svg_unreadable`, and the IR layer is still judged.
- Several rails of one net get unique ids (`rail--NET--k`).
- Results:
  - **393 tests pass** (37 new);
  - 189 datasets and 12 samples parse;
  - proto20 is identical to before;
  - item 4's first half is unchanged;
  - the fixtures still match on both layers.

**Round 3 (re-review)**: verdict **changes needed** (run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`).
- Round-2 findings: **4 resolved** (1, 7, 8, 13), 10 partly resolved. Finding 5 was reviewed as option A, and the two trade-offs were accepted.
- 11 new findings (4 high, 6 medium, 1 low). The main ones:
  - More unusual SVG markup still passes: a `0%` viewport, a later override of `!important`, a transparent rgba stroke, a double comma in path data, the CSS `font` shorthand.
  - Rounded rectangles and implicitly closed filled paths are judged wrongly.
  - The hidden-body exemption is too broad, so the rail check misses a case; a pin at a collinear joint is checked on one side only.
  - The same-net crossing check runs before swappable pins are normalised.
  - The miter expansion causes false clip errors, and the new test locks one in.
  - A label's circle marker and leader start are compared in grid units.
  - Two inputs still crash: extra numbers after `Z`, and a missing matplotlib. `1e-1000027` still reads as 0.
  - Test coverage is still short.
- Whether to do a round 4 is for Zhaoting to decide.

**Round 4 fixes** (Zhaoting: fix them, with a whitelist for the SVG). Each change is listed in [LOG_CN.md](LOG_CN.md) section 17.
- The SVG layer accepts only a whitelisted subset of elements, attributes and syntax, listed at the top of `acceptance/svg.py` and in `docs/contracts/verifier.md`. Anything else is unverifiable; unusual markup is no longer interpreted case by case. **Yaohui's renderer must draw within this whitelist.**
- Path data follows the strict grammar.
- Filled open paths count their implied closure.
- The painted extent is computed exactly, which fixes the false clip errors.
- A label's circle marker and leader start are compared in root units.
- A missing matplotlib gives `font_unmeasurable`.
- Layout gate:
  - the hidden-body exemption applies only when every pin of the net is an implied body;
  - a pin at a collinear joint is checked against both sides.
- The same-net crossing check normalises swappable pins first.
- Underflow is judged exactly on the decimal text.
- Results:
  - **415 tests pass** (22 new);
  - 189 datasets and 12 samples parse;
  - proto20 is identical to before;
  - item 4's first half is unchanged;
  - the fixtures still match on both layers.

**Round 4 (re-review, serious bugs only)**: verdict **changes needed**, not yet deliverable as the first version (run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`). 5 findings, all high:
1. Visible wires and dots outside any `data-kind` group are left out of connectivity, so a real short on the picture can pass.
2. The SVG layer maps nmos/pmos and npn/pnp to one type each, so a device of the wrong polarity passes.
3. The extra-dot check does not use the swappable-pin reading, so a legally reversed resistor gives a false `extra_junction`.
4. When an external port reaches only hidden bodies (for example `VSS`), placement draws nothing for it but final acceptance reports `missing_port_label`. The formal flow's own layout fails its own acceptance.
5. Path data may omit the leading `M`, and the checker then invents a wire from the origin that a browser would not draw.
Codex also reran placement, routing, export and IR acceptance of ag-1605 read-only from existing outputs: 13/13 nets match.

**Round 5 fixes** (Zhaoting: fix them, finding 4 option A). Each change is listed in [LOG_CN.md](LOG_CN.md) section 18.
- A visible element with no electrical role that touches the circuit makes the SVG layer unverifiable, so a short drawn that way can no longer escape the check.
- The SVG device polarity (nmos/pmos, npn/pnp) is checked against the netlist.
- The extra-dot check on crossings normalises swappable pins first.
- An external port reached only by implied bodies (for example `VSS`) needs no label, the same rule as the Layout gate. The formal flow now passes on such a circuit.
- Path data must start with `M`.
- Results: **421 tests pass**; proto20 is identical to before; item 4's first half is unchanged; the fixtures still match on both layers.

**Round 5 (re-review, serious bugs only)**: verdict **changes needed** (run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`). Finding 4 (option A), the path start and explicit polarity are now as intended. 4 new findings, all high:
1. In a wire group, a line marked `label-leader` is skipped by the wire reader yet counted as read by the role check, so it can hide a short.
2. The extra-dot check removes the dots before working out which resistors are reversed. When the dot is the only path, a legal drawing gets a false `extra_junction`.
3. With `data-type` set to `mosfet`, to an unknown value, or left out, the polarity is not checked and the drawing passes.
4. An empty `<polygon points="">`, or an empty stroked `<polyline>`, crashes acceptance (CLI exit 3), and the IR result is lost.

**Round 6 fixes** (the plan was discussed with Codex first; Codex agreed and suggested 3 changes, all adopted). Each change is listed in [LOG_CN.md](LOG_CN.md) section 19.
- The role check now relies on the elements the readers actually used. Each element has one role: data-kind groups cannot be nested, and `label-leader` is allowed only inside a label group.
- The extra-dot check works out reversed resistors from the complete drawing.
- Each device has one device group, and its type must be checkable, polarity included.
- Empty geometry no longer crashes.
- Results: **431 tests pass**; proto20 is identical to before; item 4's first half is unchanged; the fixtures still match on both layers.

**Round 6 (acceptance)**: verdict **changes needed** (run `20261203-060657-验收-project-里按-shared_work-完成的改动-2026-12-02a933`). All 4 counterexamples from the previous round are fixed, and Codex agrees with counting a rejected label's leader as read. 2 new high findings:
1. A label leader is compared only with the outer end of another net's pin, not with the whole lead. A leader ending on the middle of such a lead is missed, and a reader may attach the label to the wrong device.
2. Reversed resistors are inferred one device at a time. When a whole chain is reversed, a legal circuit gets an open and a short; the comparison logic is shared by both layers.

## 7. Known issues (left for later; Zhaoting, 2026-12-03)

Codex's round-7 acceptance left 2 findings. Zhaoting decided to commit the shared part without fixing them first.
1. **A label leader touching the body of another net's pin lead.** `acceptance/svg.py` compares the leader only with the **outer end** of another net's pin. A leader ending on the middle of that lead is not reported as `leader_touches_net`. This affects how readable the SVG is, not the connectivity result.
   Fix: keep every visible pin lead and test the leader for contact with the whole segment.
2. **A whole chain of resistors drawn reversed.** `acceptance/compare.py` decides one R/C/L at a time whether it is reversed, looking only at its neighbours' original pin names. When a whole chain is reversed, a legal circuit gets an open and a short, on both layers. Our own flow draws by pin name, so it never produces this.
   Fix: repeat the inference until nothing changes, or decide the reversals together.

Other known limits:
- tapx4d26wf (32 devices) fails with the stand-in router (14/24 nets); it needs the real router.
- On the SVG layer, the tolerance, the font, the outer-end pin anchor, the label leaders and the whitelist are first-version candidates until Yaohui confirms them (section 5).

## 8. Next steps

1. After the PR is merged, each person goes on as described in [SUMMARY_EN.md](SUMMARY_EN.md).
2. Yaohui checks his points in section 5 against the fixtures (tolerance, font, anchors, leaders, whitelist); then they are frozen.
3. On Wednesday, settle with Yaohui the remaining item-2 rules, the fixture location and the font. After his Y3 changes, run item 4's second half (routing, SchemdrawEnv rendering, SVG layer). When both halves pass, freeze IR 1.0 and report 1.0.
