# Progress Log — Zhaoting Zhou

Chinese version: [PROGRESS_CN.md](PROGRESS_CN.md). Plan: [plan/WORK_PLAN_EN.md](plan/WORK_PLAN_EN.md).

## Current stage: start card (mostly done)

### Done
| Date | What |
|---|---|
| 2026-12-02 | Set up `code/` and the Python environment (networkx, jsonschema, pytest) |
| 2026-12-02 | Hand-written test circuit `rc_divider.sp` and expected output `rc_divider.expected.json` (checked by hand) |
| 2026-12-02 | Minimal parser: flat netlists (R/C/L/V/I) → `netlist.json`; anything out of scope is rejected with an error, never silently dropped; 22 tests pass; reviewed and passed by Codex |
| 2026-12-02 | Downloaded 12 sample netlists from Analog Canvas into `code/tests/data/samples/` |

### Decided
- Weekly team sync: Wednesdays at noon
- I approve IR format changes
- First version outputs flattened schematics only (tentative)

### To do
- Agree with the team: shared code in a root `src/` or in each member's folder

### Findings
- Analog Canvas netlists write MOS/BJT as `X` subcircuit instances (sky130 models), wrap the whole circuit in `.subckt`, may use `+`/`-` in node names, and use `Ω` in values. To handle in M0's dialect notes.

## Next: M0
Survey the sample netlists, write `docs/netlist_dialects.md`, and decide what the first version supports and rejects.
