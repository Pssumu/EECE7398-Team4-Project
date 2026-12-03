# SHARED_WORK summary: what the shared part does, and what each of us does next

- Date: 2026-12-03
- Readers: Zhaoting, Yaohui, Alessio
- Scope: the parts of items 1–5 in `members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md` that did not need Yaohui to confirm first. All code is in `project/`; nobody's `members/` files were changed.
- Details:
  - change report: [REPORT_EN.md](REPORT_EN.md)
  - change log: [LOG_CN.md](LOG_CN.md)
  - Chinese version: [SUMMARY_CN.md](SUMMARY_CN.md)

## 1. In one line

`project/` now has one complete formal flow:

SPICE → 0.2 truth → adapter → Alessio's placement and routing → export → final acceptance on two layers (IR and SVG)

The real circuit ag-1605 matches 13/13 nets exactly on the IR layer, and all 431 tests pass. Codex reviewed the work independently in 7 rounds; 2 known issues of limited effect remain (section 5).

## 2. Status of the five items

| # | Item | Done | Still to do |
|---|---|---|---|
| 1 | IR final form | <ul><li>Parser `netlist_ir/parser.py` covers the v1 device set: `.subckt` flattening, sky130 `XM/XQ`, `M/Q/D`, `.global`, `.model`. Unsupported syntax gives a reason code.</li><li>Checker `netlist_ir/check.py`.</li><li>Adapter `netlist_ir/adapter.py`, from 0.2 to `agents/ir.py`.</li><li>All 8 update points in Alessio's code are done.</li></ul> | Freeze IR 1.0 after item 4's second half passes |
| 2 | Geometry and SVG conventions | <ul><li>One junction rule, `agents/junctions.py`, shared by routing, rendering and acceptance.</li><li>A T needs a dot, and so do two same-net wires crossing.</li><li>SVG verifier `acceptance/svg.py`, which reads only a whitelisted subset.</li></ul> | Remaining rules and the font baseline, with Yaohui on Wednesday |
| 3 | Shared fixtures | Truth regenerated with the parser and adapter; identical to the hand-written version. All 8 cases give the expected result on both layers | Yaohui reviews `layout.json`; decide where the fixtures live |
| 4 | Real end-to-end run | First half: ag-1605 from SPICE to IR acceptance, 13/13. Of 12 samples, 8 pass, 3 are refused by rule, and tapx4d26wf fails because of the stand-in router | Second half: Yaohui's routing and `SchemdrawEnv` rendering, then SVG acceptance |
| 5 | Interface between us | (a) Report 0.2: each layer is `pass / fail / unverifiable`, and every diff carries `layer`, `severity` and `stage` | (b) Moved to before Z5, as decided |

## 3. What you can use now

| To do this | Use |
|---|---|
| SPICE → 0.2 truth | `from netlist_ir import parse_file`, then `parse_file(path, top=None)` |
| 0.2 → the downstream Netlist | `from netlist_ir.adapter import to_netlist` (raises `AdapterError` for circuits v1 cannot draw) |
| Run the whole formal flow | `agents.pipeline.run_from_spice(path, env)`: returns the truth, each stage's result, the exported layout and the acceptance report |
| Final acceptance (command line) | `python -m acceptance netlist.json layout.json [--svg drawing.svg] -o report.json`; `layout.json` may be an `agents/ir.py` Layout or the verifier's own format |
| Exit codes | 0 = pass, 1 = a layer fails, 2 = cannot be judged (including unreadable input), 3 = the verifier itself crashed |
| Place junction dots | `agents.junctions.junctions(netlist, layout)`. **Routing and rendering must both use it** rather than computing dots themselves |
| Item 4, first half | `python scripts/integration_ir_half.py [PATH.spi]` |
| Tests | `cd project && python -m pytest tests` |

The rule documents are in `project/docs/contracts/`:
- `ir_schema.md`: the 0.2 format;
- `netlist_dialects.md`: the supported SPICE syntax;
- `verifier.md`: the report format, the diff kinds and the SVG whitelist.

## 4. Conventions everyone follows

1. **Acceptance compares against the original 0.2 truth only**, never against the adapter's converted Netlist.
2. **Connectivity comes from geometry and the names written on the drawing only.** The `net` field that wires carry is never read.
3. **Junction dots**: on one net, a point where 3 or more arms meet gets a dot (a T or a 4-way meeting). Two same-net wires crossing in their middles also get a dot. Different nets never get a dot from each other.
4. **MOS body (B + M1)**: a body may be left undrawn only if it sits on the default rail (NMOS on the one ground net, PMOS on the one supply net). If the circuit has more than one ground or supply net, every body must be drawn. An external port reached only by hidden bodies needs no label.
5. **SVG output** (Yaohui's renderer must follow this):
   - every electrical element goes in a `<g data-kind="wire|rail|pin|junction|port|label|device">`, and every id is unique in the document; the id encoding is `enc` in `acceptance/convert.py`;
   - a device group's `data-type` states the polarity (`nmos`, `pmos`, `npn`, `pnp`, and so on);
   - use only the whitelisted elements, attributes and syntax (the full list is at the top of `acceptance/svg.py`); anything else is judged unverifiable;
   - coordinates are grid × `data-grid`, y pointing down; text is measured in DejaVu Sans.
6. **Every commit that touches `project/`** adds an entry at the top of `project/CHANGELOG.md`.

## 5. Known issues (left for later)

1. A label leader is compared only with the outer end of another net's pin, so a leader ending on the middle of that lead is not reported. This affects only how readable the SVG is.
2. When a whole chain of resistors is drawn reversed, the comparison wrongly reports an open and a short. Our own flow draws by pin name, so it never produces this.
3. tapx4d26wf fails with the stand-in router; it needs the real router.
4. On the SVG layer, the tolerance, the font, the outer-end pin anchor, the label leaders and the whitelist are first-version candidates until Yaohui confirms them with the fixtures.

The fixes are described in section 7 of [REPORT_EN.md](REPORT_EN.md).

## 6. Next steps for each of us

**Yaohui**
1. Check the SVG layer's candidate rules against the shared fixtures:
   - coordinate tolerance `1e-6` in root user units;
   - font DejaVu Sans (matplotlib's, Version 2.35). An SVG that says `sans-serif` gets the warning `font_assumed`; should `DejaVu Sans` be required?
   - pin anchor at the lead's outer end;
   - what a label leader may touch, and whether the 1-grid text spacing is a formal gate;
   - the whitelist.
2. Make the router and renderer place dots with `agents/junctions.py` (or add the same rule to your `_junctions`), and write SVGs as in section 4, point 5.
3. After Y3, run item 4's second half with Zhaoting: ag-1605 → routing → `SchemdrawEnv` rendering → `python -m acceptance ... --svg`.

**Alessio**
1. The changes to your code in `project/` are listed in section 3 of [REPORT_EN.md](REPORT_EN.md). The main ones:
   - the body rule B + M1;
   - ports must be connected;
   - a T needs a dot;
   - stricter `load_json` checks;
   - **R15 scoring changed**: the bonus for the contrast style is gone, so scoring agrees with placement and acceptance.
   The L1 and L2 gates are a little stricter than before.
2. When evaluating on the gallery, leave out (or report separately) the 13 circuits in `data/gallery_known_issues.json`.
3. The new formal entry point is `run_from_spice`. The old `agents/spice.py` stays only for the dataset scripts and the existing tests.

**Zhaoting**
1. Confirm the remaining points in section 5 of [REPORT_EN.md](REPORT_EN.md): the `value_missing` warning, `unused_port`, M/Q support, ag-1605 as the chosen circuit, the export step, `"D"` → `"d"` in a fixture, and R15.
2. Sync the status table in `SHARED_WORK_CN.md`.
3. On Wednesday, settle the remaining item-2 rules and the fixture location with Yaohui. When both halves of item 4 pass, freeze IR 1.0 and report 1.0.
4. When there is time, fix known issues 1 and 2 from section 5.
