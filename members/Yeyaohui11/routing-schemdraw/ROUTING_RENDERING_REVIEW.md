# Routing and rendering review

## Findings addressed

- The `ag-734` and `ag-983` initial layouts reported shorts where a wire ran
  through a pin of another net. The maze search could not find an acceptable
  clean route under the existing placement and hard constraints.
- Network labels were drawn as text near an anchor without an explicit visible
  connection to it; a label placed farther away could be mistaken for another
  net. The renderer now draws a checked leader and anchor dot, and refuses to
  render a detached label or a leader that would visibly cross another net.
- A fallback path could cause the same maze search to be run twice. That
  duplicate search has been removed without changing the default output on the
  tested initial layouts.

## Optional repair and comparison

`repair_shorts_with_labels` is a separate opt-in tool, because it changes layout
labels, whereas the team's `Env.route` contract normally changes wires only.
For each candidate it identifies actual same-net attachment points, replaces one
problematic wire with labels, removes redundant newly added labels, and keeps the
change only when the current layout verifier reports fewer distinct shorted net
pairs and no new mismatch, and no hard readability metric worsens. It stops if
no valid candidate exists; callers must check the result.

On the 20 proto20 **initial layouts**, same inputs and evaluation, before/after
this optional step:

| Measure | Existing optimized route | With label repair |
|---|---:|---:|
| Exact matches (existing layout verifier) | 18/20 | 20/20 |
| Reported shorts | 3 | 0 |
| Crossings | 115 | 105 |
| Different-net contacts | 6 | 0 |
| Estimated text clashes | 0 | 0 |

The two changed cases were `ag-734` and `ag-983`; eight labels were added in
total. All 20 repaired or unchanged layouts rendered to SVG in this check.
These numbers use the same layout verifier as candidate selection and do **not**
independently establish ground-truth correctness or final SVG fidelity. They
also do not include an L1/L2 run or independent test-set evaluation. Net-label
leaders are checked by this renderer but are not part of the layout verifier's
wire geometry. Full per-case data: [results/label_repair.csv](results/label_repair.csv).

Examples: [ag-734 SVG](figures/comparison/ag-734-label-repair.svg) and
[ag-983 SVG](figures/comparison/ag-983-label-repair.svg). They may still have
unverified body terminals and other visual problems.

In three warm, sequential runs on one machine, routing 20 initial layouts without
the optional label step had median time 2.862 s before and 2.065 s after removing
the duplicate maze search. The routed wire data, metrics, and layout-verifier
results matched across the same 20 cases. This is a small local measurement, not
a performance guarantee.

## Remaining work

1. Coordinate with Zhaoting on independent reconstruction of the final SVG,
   including the visible label leader and junction semantics. Alessio's verifier
   skips hidden MOS body pins; the renderer now warns when a hidden B net differs
   from the source. The warning does not repair or independently verify that pin.
2. Run full L1/L2 experiments and a separate held-out test set; compare both the
   number of labels and human readability, not just crossing count. Replacing
   wires with names changes the visual style and needs team agreement.
3. Large circuits still have many crossings, and labels alone do not improve
   placement. Work with the structure/placement owner and evaluate supply rails,
   symmetry and signal flow jointly.
4. Text boxes are font-size estimates rather than measured browser glyph bounds;
   component body outlines and drawn terminal leads are not fully captured in
   readability metrics. Test browser/PDF rendering and automatic collision checks.
5. The modified metrics and Alessio's existing recommendation function still have
   different conventions. Align them before using these results as L1 gate input.
6. `SUBCKT` and other unsupported symbols remain explicit errors. If no safe
   repair exists the original flawed layout remains; callers must inspect
   `exact`, `shorts`, warnings, and the per-attempt diagnostics.

## Four-terminal requirement from the updated team work split

The team plan requires all MOS body terminals to be shown and verified in the
first version. The earlier 18/20 → 20/20 experiment above used Alessio's relaxed
hidden-body convention and **must not be presented as satisfying this requirement**.

`prepare_mos_bodies()` now copies the input layout, requires D/G/S/B, and marks
all MOS body terminals visible before routing. `SchemdrawEnv(require_mos_bodies=True)`
refuses to render missing or hidden MOS body pins. The strict renderer alone is
not an exact-connectivity check; the provided example also requires the existing
layout verifier's `exact=True` before generating an SVG.

With all MOS bodies visible, on the same proto20 initial layouts:

| Measure | Before optional label repair | After optional label repair |
|---|---:|---:|
| Existing layout verifier exact match | 17/20 | 19/20 |
| Reported shorts | 5 | 1 |
| Crossings | 195 | 183 |
| Different-net contacts | 14 | 8 |
| Estimated text clashes | 0 | 0 |

All 20 layouts could be rendered in the rendering-only check; rendering a layout
is not proof it passed connectivity. Seven labels were added in three cases.
The remaining short is in `ag-1006`. These are layout-verifier results on a
small test set, not an independent final SVG check. Data:
[results/four_terminal_repair.csv](results/four_terminal_repair.csv).

A five-transistor example with visible body pins is available in
[SVG](figures/ota/five_t_ota_four_terminal.svg) and
[PNG](figures/ota/five_t_ota_four_terminal.png). The revised `ag-734`
four-terminal [SVG](figures/comparison/ag-734-four-terminal-label-repair.svg)
uses the optional labels. Agreement on SVG element IDs, a shared geometry
fixture, and independent SVG verification is still required with Zhaoting.
