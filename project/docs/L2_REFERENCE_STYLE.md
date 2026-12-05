# L2 readability: reference-inspired candidate selection

The provided image suggests compact, vertically aligned current-source / transistor branches, short orthogonal connections, readable labels and clear power/ground symbols. The test fixture is an explicitly written, image-inspired netlist, not a claim that the image uniquely specifies the original circuit.

## What changed

- For each critique, L2 compares up to `max_candidates` edits that pass the existing verification and acceptance gates. It ranks eligible layouts by fewer structural faults, higher rubric score, then fewer crossings, shorter wire, fewer bends and smaller area. The default `LoopConfig(pick="best")` selects the highest-ranked option; `pick="first"` restores the previous behavior. Existing candidate limits still apply; the change may require more routing and evaluation work.
- R6/R13 descriptions and the critic/refiner prompts now emphasize compact connected branches, series current sources, short paths, separation and readability. R6/R13 scoring algorithms and the electrical acceptance gates are unchanged; prompts do not implement renderer features. Prompt changes result in new model cache keys.
- Candidate logs still record each evaluated decision. A `chosen` event identifies the candidate actually selected; `accepted` in a per-candidate decision means it passed the gate, not necessarily that it was selected.
- The fixture `tests/data/netlist_ir/l2_reference_style.sp` and `tests/test_l2_reference_style.py` verify branch selection and check the actual generated SVG against the reference netlist.

## Observed results and limits

On one reference-inspired test circuit, using the same L1 layout and rule-based optimizer, the old first-accepted behavior produced wire length 136, 1 crossing and 4 bends; the new selection produced length 112, 1 crossing and 4 bends (layout grid units). Rubric score changed from 0.9391 to 0.9917. Both IR and generated SVG passed connectivity against the 6-net fixture; both reported four power-rail endpoint warnings. These are measurements for this fixture, not an average or a guarantee for other circuits.

A separate live Claude L2 smoke test successfully made two uncached calls, but its two proposed edit batches failed the existing safety gates and no edit was accepted. The output retained the initial 0.9071 score; IR and SVG both passed (6/6 nets), with four power-rail warnings. In this case a `LABELIZE` attempt left an external port label floating, while another proposed edit added a crossing. These failures are not proof that model-based optimization improved; safely handling port-label leads remains an integration issue.

The current renderer still uses long power/ground rails, existing symbol styles and text sizing. Neither L2 prompt changes nor candidate selection generates the local VDD/ground symbols and bold labels shown in the image. Branch position can also differ because placement, routing, structural grouping and the input netlist constrain it. Further visual matching needs renderer/geometry support and acceptance tests for those symbols.

## Reproduce

From either `project/` or `project-integration/`, install its documented dependencies and run:

```sh
python -m pytest tests/test_l2_reference_style.py tests/test_l2_feedback.py
python -m pytest tests
```

`test_l2_reference_style.py` compares `pick="first"` and `pick="best"` on identical input through the formal Schemdraw environment and checks both IR and SVG. For end-to-end rule mode, see `scripts/deliver_schematic.py --help`; model mode requires the configured model backend and credentials.
