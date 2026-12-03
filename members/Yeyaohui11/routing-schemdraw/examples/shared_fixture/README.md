# Proposed shared geometry fixture — pending joint review

This hand-authored circuit contains one resistor and one four-terminal NMOS,
with a three-way OUT junction at `(1, 1)`. It is an integration fixture, **not a
held-out circuit or a benchmark**. `fixture.sp` and `truth.ir-v0.2.json` were
written by hand; Zhaoting's current parser is not claimed to parse the MOS line.

- `team-netlist.json`, `team-layout.json`: Alessio-format inputs.
- `truth.ir-v0.2.json`: manually specified Zhaoting-format netlist truth.
- `geometry.0.1-draft.json`: proposed matching geometry for his provisional
  loader, including all four MOS pin anchors and drawn connection dots.
- `fixture.svg`: Schemdraw output with visible semantic element IDs.
- `fault-missing-dot.geometry.json`, `fault-missing-dot.svg`: independently
  remove the T-junction at `(1,1)` from each representation.
- `fault-cropped-viewbox.svg`: deliberately crops the viewBox.
- `actual-good-report.json`: existing Zhaoting layout checker reports IR `pass`,
  4/4 matching nets, two rail-end warnings, and SVG `unverifiable`.
- `actual-missing-dot-report.json`: existing checker reports IR `fail`,
  `ambiguous_t` at `(1,1)` and SVG `unverifiable`.

The SVG fault files are **expected future failure cases**, not tests already
caught by the current SVG verifier: that layer is not implemented. Current tests
only prove the intended visible element or viewBox was changed. The layout
fixture, including its conversion from team format, still needs Zhaoting's review.

Recreate all authored fixture artifacts from this directory's parent:

```bash
python examples/shared_fixture/generate.py
```
