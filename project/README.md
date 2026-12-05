# Netlist-to-schematic: agents, stand-ins and data (team 4, EECE 7398)

A SPICE netlist in, a readable schematic out, along the proposal's 8 stages. Deterministic code reads,
places, routes, measures and verifies; agents (code-only or Claude) only propose edits, and code gates
decide what is kept. The status report, `data/status_report.docx`, describes every stage, algorithm,
rule and result.

## Install

    pip install -r requirements.txt
    pip install pytest        # only to run tests/

Claude as an agent (optional) needs Claude Code installed and signed in (`claude` on the PATH); it runs
on your own account. Everything else runs without it.

## Run the whole system on the 20-circuit prototyping set

    python scripts/check_l1.py              # stages 1-8 with the code-only L1 and L2 agents (~5 min)
                                            # -> data/l1_check_proto20.json, runs/l1_check_proto20/
    python scripts/check_l1_claude.py       # Claude as the L1 agent (20 sessions on your Claude account)
    python scripts/check_verify.py          # stage 6 check: read-back vs typed graph match
    python scripts/make_l1_page.py          # -> data/l1_check_proto20.html
    python scripts/make_l1_claude_page.py   # -> data/l1_claude_proto20.html
    python scripts/make_l1_summary.py       # -> data/l1_summary.html
    python scripts/make_status_report.py    # -> data/status_report.docx

`python scripts/check_l1.py --all` runs all 189 circuits (~30 min); `--old-settings` runs L1 without
stage 4's hints, stage 6's shorts-first order and crowding, for comparison.

One netlist through the formal flow (2026-12-03: 0.2 truth -> adapter -> stages -> final acceptance):

    python -m netlist_ir parse IN.sp -o netlist.json          # Zhaoting's parser: the 0.2 connectivity truth
    python -m netlist_ir adapt netlist.json -o netlist.ir.json  # -> agents/ir.py Netlist (refuses what v1 cannot draw)
    python -m acceptance netlist.json layout.json [--svg drawing.svg] -o report.json   # final check, both layers
    python scripts/integration_ir_half.py                     # SHARED_WORK item 4, first half (ag-1605 + samples)

or from Python, `agents.pipeline.run_from_spice` (see its docstring).

When `run_from_spice` renders a `.svg` through its `picture` argument and no explicit `svg` was supplied,
the report checks that exact generated SVG as well as the exported layout. Inspect both statuses; a
generated picture is not automatically an accepted drawing.

For the opt-in Schemdraw dual-verified delivery and isolated batch commands,
see [中文实现与剩余工作说明](实现与剩余工作_CN.md). The tools keep failure
reports, never select a drawing unless both layers pass, and do not imply that
development samples are a held-out evaluation.
For the opt-in, label-based fallback on congested circuits, see
[复杂电路布线优化说明](复杂电路布线优化_CN.md).
For the Claude L1/L2 integration, prerequisites and limitations, see
[模型对接与验证说明](模型对接与验证_CN.md).
For an English, step-by-step live model test on another computer, see
[Model testing guide](MODEL_TESTING_EN.md).
The formal single-circuit and batch delivery scripts now default to the Claude L1/L2 mode;
use `--optimize` for rule agents or `--no-optimize` for the baseline. Model calls may send circuit
data and consume account usage. Model failure falls back only to a dual-verified baseline and is
reported in the manifest. See the linked integration note before running, especially for batch runs.

The old stand-in reader stays for the dataset scripts:

    python -m agents.spice data/verified93/spice/ag-142.sp -o netlist.json

## Tests

    python -m pytest tests                  # or run each file: python tests/test_verify.py

## Layout

    agents/            the pipeline: spice.py (stage 1), graph/ (2), place/ (3), loop/ (4: router, metrics,
                       evaluation; and the L2 loop), l1/ (5), verify/ (6), critic/ refiner/ judge/ (7),
                       dsl/ (the edit language), rubric/ (R1-R15, SYM/GRP), ir.py (netlist/structure/layout JSON)
    netlist_ir/        the 0.2 truth: parser.py (SPICE -> netlist.json), check.py, roles.py, adapter.py (-> agents/ir.py)
    acceptance/        final acceptance check, report 0.2: IR layer (layout) + SVG layer (svg.py); convert.py
    agents/junctions.py  the one shared junction-dot rule (router, renderer, Layout-layer checks)
    agents/export.py   export step: a net's overlapping collinear wire pieces merged
    docs/contracts/    the agreed formats: ir_schema.md, netlist_dialects.md, verifier.md
    change_logs/       detailed change logs and reports (per piece of work)
    scripts/           runs, pages, the report, dataset builders
    tests/             unit and integration tests (no model calls)
    data/verified93    93 human-made circuits (netlist + textbook figure), SPICE in spice/
    data/razavi_cmos96 96 circuits from Razavi's CMOS book
    data/subsets/      proto20.json (the 20-circuit set) and proto20/ (the same as a dataset folder)
    gallery-download/entries/   the 189 gallery entries the datasets point to
    data/*.html        the latest review pages (self-contained)
    data/PROGRESS.md   the work log; DEVELOPMENT_PLAN.md the plan and status per stage
