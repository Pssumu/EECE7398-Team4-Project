# Netlist-to-schematic: agents, stand-ins and data (team 4, EECE 7398)

A SPICE netlist in, a readable schematic out, along the proposal's 8 stages. Deterministic code reads,
places, routes, measures and verifies; agents (code-only or Claude) only propose edits, and code gates
decide what is kept. The status report, `data/status_report.docx`, describes every stage, algorithm,
rule and result.

## Install

    pip install -r requirements.txt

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

One netlist on its own:

    python -m agents.spice data/verified93/spice/ag-142.sp -o netlist.json

or from Python, `agents.pipeline.run_pipeline` (see its docstring).

## Tests

    python -m pytest tests                  # or run each file: python tests/test_verify.py

## Layout

    agents/            the pipeline: spice.py (stage 1), graph/ (2), place/ (3), loop/ (4: router, metrics,
                       evaluation; and the L2 loop), l1/ (5), verify/ (6), critic/ refiner/ judge/ (7),
                       dsl/ (the edit language), rubric/ (R1-R15, SYM/GRP), ir.py (netlist/structure/layout JSON)
    scripts/           runs, pages, the report, dataset builders
    tests/             unit and integration tests (no model calls)
    data/verified93    93 human-made circuits (netlist + textbook figure), SPICE in spice/
    data/razavi_cmos96 96 circuits from Razavi's CMOS book
    data/subsets/      proto20.json (the 20-circuit set) and proto20/ (the same as a dataset folder)
    gallery-download/entries/   the 189 gallery entries the datasets point to
    data/*.html        the latest review pages (self-contained)
    data/PROGRESS.md   the work log; DEVELOPMENT_PLAN.md the plan and status per stage
