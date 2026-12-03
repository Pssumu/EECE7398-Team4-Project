# Illustrative figures — draft, not accepted output

`manifest.json` records source circuit, number of devices, layout verification,
shorts, and the explicitly `unverifiable` SVG status for each figure.

- `ota-success`: five-device, four-terminal MOS example; existing layout check
  passes, but SVG is not independently checked.
- `ag1006-not-accepted`: 23-device example after optional label repair; one short
  remains. A red banner marks this as a failed example; it must not be delivered
  as a correct circuit.
- `ag749-l1` / `ag749-l2`: a seven-device before/after example using the same
  strict four-terminal Schemdraw renderer. A bounded code-only L1/L2 run generated
  these; values in the manifest are rubric scores, not independent human ratings.

The `ag-749` pair is an illustrative tuned-proto20 example, not the private
A/B pilot and not a held-out experiment. All figures require team review.
