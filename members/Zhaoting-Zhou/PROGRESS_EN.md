# Progress Log — Zhaoting Zhou

Chinese version: [PROGRESS_CN.md](PROGRESS_CN.md). Plan: [plan/WORK_PLAN_EN.md](plan/WORK_PLAN_EN.md).

## Current stage: M1 (in progress; both M0 deliverables await my approval)

### Done
| Date | What |
|---|---|
| 2026-12-02 | Set up `code/` and the Python environment (networkx, jsonschema, pytest) |
| 2026-12-02 | Hand-written test circuit `rc_divider.sp` and expected output `rc_divider.expected.json` (checked by hand) |
| 2026-12-02 | Minimal parser: flat netlists (R/C/L/V/I) → `netlist.json`; anything out of scope is rejected with an error, never silently dropped; 22 tests pass; reviewed and passed by Codex |
| 2026-12-02 | Downloaded 12 sample netlists from Analog Canvas into `code/tests/data/samples/` |
| 2026-12-02 | M0: surveyed the 12 samples; drafted dialect notes and the v1 capability matrix in `code/docs/netlist_dialects.md` (awaiting my approval) |
| 2026-12-02 | M0: read the Schemato evaluation section and EEschematic's connectivity/evaluation method; wrote reading notes `code/docs/eval_reading_notes.md` (metric definitions, denominators, what is not stated, 9 proposals for us; awaiting my approval) |
| 2026-12-02 | M1-A: IR v0 draft (`ir_version` 0.2): spec `code/docs/ir_schema.md`, JSON Schema `code/schemas/netlist.schema.json`, checker `python -m ir` (schema + 10 cross-reference rules), hand-written hierarchical example; parser now writes 0.2 (with value parsing); 57 tests pass; §8 decided as proposed |
| 2026-12-02 | M1-A: parser adds net `role` hints in `code/parser/roles.py` (from the net name and whether it is a top port, with confidence; never affects connectivity; rules in `ir_schema.md` §4.4); example updated; 79 tests pass |
| 2026-12-02 | M1-C: minimal verifier, IR layer, `code/verify/` (`python -m verify`): rebuilds connectivity by union-find from geometry and visible text only (T needs a dot, crossings without a dot don't connect, split or not gives the same result, collinear overlap is an error), then compares exactly with the IR (open/short/wrong_pin, R/C/L ends interchangeable, labels and external ports); RC and CMOS-inverter samples pass, every fault caught; 115 tests pass. Layout input format is provisional until M1-B; SVG layer not started. Spec `code/docs/verifier.md` |

### Decided
- Weekly team sync: Wednesdays at noon
- I approve IR format changes
- First version outputs flattened schematics only (tentative)
- The 0 V current-sense source stays an ordinary vsource for now; the nets on either side are not merged
- Top cell is auto-detected (the subckt nobody instantiates); `--top` is only a manual override
- IR v0 (§8): `nets` is an object `{pins, role}`; `role` filled by the parser in M1 from port names and connections, with confidence; 4-pin sky130 npn substrate pin is `s`; `ports` keeps the top cell's port order; net-name collisions fail, never renamed

### To do
- Agree with the team: shared code in a root `src/` or in each member's folder
- 2 open points left in the capability matrix: whether to add `M`/`Q`/`E`/`G`/`H` early; sky130 pin orders (I am checking)
- Review the 9 proposals in §4 of the reading notes and decide which go into our metric definitions
- Discuss with Alessio whether LLM stages get repeated trials
- At the Wednesday sync, ask teammates which device fields layout still needs (before freezing 1.0)
- Agree M1-B with Yaohui: real layout/SVG format, how pin anchors are computed, the 3 points in `verifier.md` §7

### Findings
- Schemato's GED score does not say how the graph is built or whether device-type/pin labels are used; without labels GED = 1 does not prove correct connectivity. EEschematic wires straight from the netlist and does not say how "correctness" is checked. Our exact comparison is stricter than both, so the numbers are not directly comparable
- Analog Canvas netlists write MOS/BJT as `X` subcircuit instances (sky130 models), wrap the whole circuit in `.subckt`, may use `+`/`-` in node names, and use `Ω` in values. To handle in M0's dialect notes.

## Next
M1-B (geometry and SVG conventions with Yaohui) → replace the provisional layout loader and build the SVG layer; M1-D (one real end-to-end run + minimal runner).
