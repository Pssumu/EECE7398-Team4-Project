# L1 metric and recommendation alignment — draft

`circuitviz.metric_config.ISSUE_CONFIG` is the proposed single configuration
for the six hard metric names, recommendation kinds and weights. `quality.measure`
computes both numeric counts and corresponding findings from the same geometry;
`recommend.recommend` groups those findings by kind and affected names and
adds Alessio's existing heuristic hints. `symmetry_score` calls the same `SYM`
check used by the gate. Before returning recommendations, the adapter checks that
Alessio's `HARD_WEIGHT` values still match this configuration; it raises if not.

| Metric | Proposed meaning |
|---|---|
| `crossings` | distinct proper orthogonal crossings of different networks after same-net collinear merging |
| `net_contacts` | different networks touching at segment ends or sharing a collinear stretch |
| `through_symbols` | merged wire/rail segment through an open device bounding box |
| `device_overlaps` | pairs of overlapping device bounding boxes |
| `label_clashes` | distinct different-net port/label/pin collisions at a point |
| `text_clashes` | text boxes or label leaders failing conservative geometric clearance |
| `wire_length` | total merged same-net wire and rail lengths in grid units |
| `bends` | direction changes along each original polyline, excluding redundant collinear points |
| `area` | bounding area of wires, rails, device boxes and estimated text boxes |

**Limits:** counts use layout geometry, symbol bounding boxes and font estimates;
actual SVG glyphs, strokes and internal terminal leads need independent checks.
`SYM` uses the structure passed to the check, which itself can be wrong. These
are not the same definitions as Alessio's previous metrics. He and Zhaoting need
to review the definitions, baseline, score denominators and acceptance threshold
before freezing or comparing numbers. The default team pipeline has not been
replaced: to opt in pass `l1_recommend=circuitviz.recommend.recommend` and use
`SchemdrawEnv` as demonstrated by `examples/alessio/run_pipeline.py`.
