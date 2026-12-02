# Progress Log — Zhaoting Zhou

Chinese version: [PROGRESS_CN.md](PROGRESS_CN.md). Plan: [plan/WORK_PLAN_EN.md](plan/WORK_PLAN_EN.md).

## Current stage: M0 (in progress)

### Done
| Date | What |
|---|---|
| 2026-12-02 | Set up `code/` and the Python environment (networkx, jsonschema, pytest) |
| 2026-12-02 | Hand-written test circuit `rc_divider.sp` and expected output `rc_divider.expected.json` (checked by hand) |
| 2026-12-02 | Minimal parser: flat netlists (R/C/L/V/I) → `netlist.json`; anything out of scope is rejected with an error, never silently dropped; 22 tests pass; reviewed and passed by Codex |
| 2026-12-02 | Downloaded 12 sample netlists from Analog Canvas into `code/tests/data/samples/` |
| 2026-12-02 | M0: surveyed the 12 samples; drafted dialect notes and the v1 capability matrix in `code/docs/netlist_dialects.md` (awaiting my approval) |

### Decided
- Weekly team sync: Wednesdays at noon
- I approve IR format changes
- First version outputs flattened schematics only (tentative)
- The 0 V current-sense source stays an ordinary vsource for now; the nets on either side are not merged
- Top cell is auto-detected (the subckt nobody instantiates); `--top` is only a manual override

### To do
- Agree with the team: shared code in a root `src/` or in each member's folder
- 2 open points left in the capability matrix: whether to add `M`/`Q`/`E`/`G`/`H` early; sky130 pin orders (I am checking)

### Findings
- Analog Canvas netlists write MOS/BJT as `X` subcircuit instances (sky130 models), wrap the whole circuit in `.subckt`, may use `+`/`-` in node names, and use `Ω` in values. To handle in M0's dialect notes.

## Next: rest of M0
Read the Schemato evaluation section and EEschematic's connectivity check; write reading notes (metric definitions, how they count).
