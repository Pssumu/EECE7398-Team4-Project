# Shared-project integration examples (2026-12-03)

`ag-1605/` and `ag-1635/` each include the input truth, adapted netlist,
exported layout, actual Schemdraw SVG, PNG preview, acceptance report and run
metadata. The preview uses resvg with Matplotlib's DejaVu Sans; acceptance reads
`drawing.svg`, not the PNG. Both source circuits are repository development
samples, not independent held-out data.

| Input | IR layer | SVG layer | Other observations |
|---|---|---|---|
| ag-1605 | pass, 13/13 nets | pass, 13/13 nets | Four dangling rail-end warnings; bounded L1/L2 run accepted zero edits. |
| ag-1635 | pass, 15/15 nets | pass, 15/15 nets | Four dangling rail-end warnings; no L1/L2 run. |
| tapx4d26wf | not completed | not completed | Renderer rejected multiple junctions touching different nets before final acceptance; see `failure.json`. No successful drawing was produced. |

The verifier is the current shared `project/acceptance` implementation; see
its documented known limitations. Formal acceptance is not a human review of
readability or evidence of generalization to unseen circuits. Run the script
in `examples/alessio/run_formal_integration.py` with a new empty output
directory to reproduce; add `--optimize` for the bounded L1/L2 smoke run.

The separate `development-smoke-summary.json` records a 12-case, no-L1/L2
development smoke run: 8 passed both layers, 3 were explicitly rejected for
unsupported v1 devices and one failed on cross-net junctions. Reproduce it
with `examples/alessio/check_formal_samples.py --out NEW_EMPTY_DIRECTORY`.
