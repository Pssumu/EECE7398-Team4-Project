# Complex-circuit recovery example

`tapx4d26wf/` contains the generated Schemdraw SVG, a PNG preview, the exported
layout and 0.2 truth, and both the failed ordinary candidate's report and the
successful label-recovery report. The preview is for inspection; validation
reads `drawing.svg`. The original candidate had 14/24 IR nets matched and 77
errors; recovery passed both layers at 24/24, with two rail-end warnings.

The fallback is opt-in and produces a wide drawing with 46 net labels and 19
wire crossings. It needs human readability review and is not claimed to be
publication-ready. `manifest.csv` and `summary.json` report the 12 development
samples: 9 passed, with 3 rejected for unsupported v1 devices. The original 8
passing samples' SVG, layout and truth were unchanged compared with the
previous ordinary-flow run. This is not an independent test set.

`ag-1006/` is an additional proto20 development smoke test, not part of the 12
above: the current B + M1 ordinary path passes both layers with 21/21 nets and
four rail-end warnings, without invoking recovery. It is not directly
comparable to the older all-bodies-visible experiment.

Full method and reproduction: `project/复杂电路布线优化_CN.md`.
