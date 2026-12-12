# Netlist-to-schematic: agents, stand-ins and data (team 4, EECE 7398)

A SPICE netlist in, a readable schematic out, along the proposal's 8 stages. Deterministic code reads,
places, routes, measures and verifies; agents (code-only or Claude) only propose edits, and code gates
decide what is kept. The status report, `results/status_report.docx`, describes every stage, algorithm,
rule and result.

Project source, routing/rendering, tests, shared fixtures and the historical comparison baselines live
inside this folder. The single-circuit, batch, fixture and parser-comparison paths do not import project
code from sibling repository folders. See [the change record](docs/项目整合修改记录_CN.md) and
[integration notes](docs/YAOHUI_INTEGRATION_CN.md). Python and the third-party libraries in
`requirements.txt` are installed separately; live Claude mode additionally needs Claude Code and account
access, and the optional dataset download scripts need network access.

**Project map:** [docs/STRUCTURE.md](docs/STRUCTURE.md) (中文：[docs/STRUCTURE_CN.md](docs/STRUCTURE_CN.md)) lists where the code, workflow, results, reports and
documents are, and what is kept outside the repository. Start there.

## Install

    pip install -r requirements.txt
    pip install pytest        # only to run tests/

Claude as an agent (optional) needs Claude Code installed and signed in (`claude` on the PATH); it runs
on your own account. Everything else runs without it.

## Run the whole system on the 20-circuit prototyping set

    python scripts/pipeline/check_l1.py              # stages 1-8 with the code-only L1 and L2 agents (~5 min)
                                            # -> results/l1_check_proto20.json, results/runs/l1_check_proto20/
    python scripts/pipeline/check_l1_claude.py       # Claude as the L1 agent (20 sessions on your Claude account)
    python scripts/pipeline/check_verify.py          # stage 6 check: read-back vs typed graph match
    python scripts/reports/make_l1_page.py          # -> results/l1_check_proto20.html
    python scripts/reports/make_l1_claude_page.py   # -> results/l1_claude_proto20.html
    python scripts/reports/make_l1_summary.py       # -> results/l1_summary.html
    python scripts/reports/make_status_report.py    # -> results/status_report.docx

`python scripts/pipeline/check_l1.py --all` runs all 189 circuits (~30 min); `--old-settings` runs L1 without
stage 4's hints, stage 6's shorts-first order and crowding, for comparison.

One netlist through the formal flow (2026-12-03: 0.2 truth -> adapter -> stages -> final acceptance):

    python -m netlist_ir parse IN.sp -o netlist.json          # Zhaoting's parser: the 0.2 connectivity truth
    python -m netlist_ir adapt netlist.json -o netlist.ir.json  # -> agents/ir.py Netlist (refuses what v1 cannot draw)
    python -m acceptance netlist.json layout.json [--svg drawing.svg] -o report.json   # final check, both layers
    python scripts/pipeline/integration_ir_half.py                     # SHARED_WORK item 4, first half (ag-1605 + samples)

or from Python, `agents.pipeline.run_from_spice` (see its docstring).

When `run_from_spice` renders a `.svg` through its `picture` argument and no explicit `svg` was supplied,
the report checks that exact generated SVG as well as the exported layout. Inspect both statuses; a
generated picture is not automatically an accepted drawing.

For the opt-in Schemdraw dual-verified delivery and isolated batch commands,
see [中文实现与剩余工作说明](docs/实现与剩余工作_CN.md). The tools keep failure
reports, never select a drawing unless both layers pass, and do not imply that
development samples are a held-out evaluation.
For the opt-in, label-based fallback on congested circuits, see
[复杂电路布线优化说明](docs/复杂电路布线优化_CN.md).
For the Claude L1/L2 integration, prerequisites and limitations, see
[模型对接与验证说明](docs/模型对接与验证_CN.md).
For an English, step-by-step live model test on another computer, see
[Model testing guide](docs/MODEL_TESTING_EN.md).
The formal single-circuit and batch delivery scripts now default to the Claude L1/L2 mode;
use `--optimize` for rule agents or `--no-optimize` for the baseline. Model calls may send circuit
data and consume account usage. Model failure falls back only to a dual-verified baseline and is
reported in the manifest. See the linked integration note before running, especially for batch runs.

The old stand-in reader stays for the dataset scripts:

    python -m agents.spice datasets/verified93/spice/ag-142.sp -o netlist.json

## L2 baseline (2026-12-07)

The current L2 is the **base implementation (human made)**: the frozen L2 v1 rules plus the textbook
drawing changes. Rules, their origin and every change: [L2 rules (EN)](docs/L2_RULES_EN.md) /
[L2 规则（中文）](docs/L2_RULES_CN.md); full discussion: [docs/L2_RULES_DISCUSSION_CN.md](docs/L2_RULES_DISCUSSION_CN.md).
Results: `results/runs/l2_baseline_2026-12-07/` (dev 189 and random10) and `results/runs/final-2026-12-07/`
(held-out test set).

    PYTHONHASHSEED=0 python scripts/delivery/deliver_schematic.py IN.sp --out DIR --optimize --recover-congestion
                     # rule agents; --model for Claude L1/L2 (add --judge for the L2 tie-breaking judge)
    python scripts/pipeline/final_eval.py run --code . --mode rule --out OUT   # needs TEAM4_FINAL_EVAL (test set)
    python scripts/pipeline/final_eval.py score OUT --report REPORT.json

- Rules: `agents/rubric/rubric.yaml` (R1-R15, read by L1 and L2) and `agents/rubric/l2_rules.yaml` (L2 only,
  merged by id; loaded by `agents/rubric/l2_rules.py`, which also holds L2's check registry). Both files are
  hash-frozen in `datasets/subsets/final_eval_freeze.json`.
- Data split (frozen 2026-12-06): `datasets/subsets/l2_rule_split.json` - development 189, test 56 (final
  evaluation only; `agents/llm/split_guard.py` keeps test ids out of model prompts), rule pool 401 (textbook
  figures the rules are induced from). Figures and netlist caches stay local (`datasets/rule_pool/figures/`,
  `datasets/sources/`, git-ignored).
- Delivery defaults: compact placement first (`--compact`), textbook ground symbols (`--local-ground`) and
  short supply rails (`--short-rails`), each falling back when acceptance fails.

## L2 learned rules (experiment, off by default)

A second, separate experiment: L2 rules learned automatically from rule-pool textbook figures, in
`agents/rubric/l2_auto_rules.yaml`, beside the baseline rules, which stay unchanged. Off unless switched on
(`TEAM4_L2_AUTO_RULES=on` or `=<file>`; `final_eval.py run --auto-rules on`). Compare both on the same
circuits with `scripts/pipeline/compare_l2_experiments.py`. Design, hooks and results:
[docs/L2_AUTO_RULES.md](docs/L2_AUTO_RULES.md); results in `results/runs/l2_auto_rules_2026-12-08/`
(no measurable similarity gain over the baseline in rule mode).

## Tests

    python -m pytest tests                  # or run each file: python tests/test_verify.py

## Layout

Reorganised 2026-12-04 (copy `project-integration/`; the team's `project/` keeps the old layout):
inputs in `datasets/`, outputs in `results/`, documents in `docs/`, scripts grouped by purpose.
Old -> new: `data/<set>` -> `datasets/<set>`, `data/<output>` -> `results/<output>`, `runs/` -> `results/runs/`,
`gallery-download/` -> `datasets/gallery-download/`, `fixtures/` -> `tests/fixtures/`, `data/PROGRESS.md`,
`DEVELOPMENT_PLAN.md`, the guides and `change_logs/` -> `docs/`, `scripts/X.py` -> `scripts/<group>/X.py`.
The historical records (`CHANGELOG.md`, `docs/PROGRESS.md`, `docs/change_logs/`, files under `results/`) keep
the paths of their time.

    README.md  CHANGELOG.md  requirements.txt
    agents/            the pipeline: spice.py (stage 1), graph/ (2), place/ (3), loop/ (4: router, metrics,
                       evaluation; and the L2 loop), l1/ (5), verify/ (6), critic/ refiner/ judge/ (7),
                       dsl/ (the edit language), rubric/ (R1-R15, L2 rules l2_rules.yaml/.py, SYM/GRP; learned-rule experiment
                       l2_auto_rules.yaml/.py), ir.py (netlist/structure/layout JSON),
                       junctions.py (the one shared junction-dot rule), export.py, delivery.py (stage chain),
                       pipeline.py, formal_support.py, eval/ (metrics, reports, subsets), llm/ (Claude CLI)
    circuitviz/        Schemdraw routing, metrics, formal SVG rendering and local power symbols
    legacy/            historical parser / verifier snapshots for isolated regression only
    netlist_ir/        the 0.2 truth: parser.py (SPICE -> netlist.json), check.py, roles.py, adapter.py
    acceptance/        final acceptance, report 0.2: IR layer + SVG layer (svg.py), delivery.py, acceptance.yaml
    scripts/
      pipeline/        run the stages on a subset: check_l1, check_l1_claude, check_verify,
                       check_text_clearance, ab_l1_variants, integration_ir_half, diff_parsers;
                       final_eval (test-set evaluation), compare_l2_experiments (baseline vs learned rules)
      l2_auto/         learn_rules: the learned-rule loop (select / run / status / prune)
      delivery/        formal drawings: deliver_schematic (one circuit), batch_schematics, run_batch (locked batch)
      reports/         pages and documents from the results: make_l1_page, make_l1_claude_page,
                       make_l1_summary, make_status_report, make_methods_report, report_figs, make_repo_bundle
      datasets/        build the datasets: select_verified_set, select_validation_set, fetch_originals,
                       to_spice, make_subset, make_subset_folder
      claude_account.py  sign-in status / login for the Claude agents
    tests/             unit and integration tests (no model calls); data/ (parser samples), fixtures/ (five_t_ota)
    datasets/          inputs
      verified93/        93 human-made circuits (netlist + textbook figure), SPICE in spice/
      razavi_cmos96/     96 circuits from Razavi's CMOS book
      subsets/           proto20.json (the 20-circuit set) and proto20/ (the same as a dataset folder),
                         l2_rule_split.json (development / test / rule pool), final_eval_freeze.json
                         (baseline freezes), l2_auto_freeze.json (learned-rule experiment freezes)
      rule_pool/         L2 rule learning: candidate audit, pilot, induction/ (24 figures), checks/,
                         auto_rules_ledger.json (rule-pool circuits the learned-rule loop used, never reused)
                         (figures/ and pairs/ stay local)
      gallery-download/  entries/: the 189 gallery entries the datasets point to
      SOURCES.md  gallery_known_issues.json
    results/           outputs: review pages (*.html, self-contained), their JSON, status_report.docx, report_figs/
      runs/              one folder per run (pictures, sessions), llm_cache/ (Claude sessions, replayed for free),
                         repro_2026-12-04_l1_claude_proto20/ and ..._run2/ (two L1 reproductions of Alessio's
                         result; llm_cache/ holds run 2's sessions, run 1's are in its folder's llm_cache/),
                         final-2026-12-07/ (L2 test-set evaluation), l2_baseline_2026-12-07/ (L2 baseline),
                         l2_auto_rules_2026-12-08/ (learned-rule batches 1-3 and test rounds 1-3)
    docs/              STRUCTURE.md / STRUCTURE_CN.md (project map), L2_RULES_EN.md / L2_RULES_CN.md (L2 rules and changes),
                       L2_RULES_DISCUSSION_CN.md, L2_AUTO_RULES.md (learned-rule experiment),
                       DEVELOPMENT_PLAN.md (plan and status per stage), PROGRESS.md (work log),
                       MODEL_TESTING_EN.md and the three Chinese guides, contracts/ (agreed formats),
                       change_logs/ (detailed logs per piece of work)

Scripts are run from this folder (`python scripts/pipeline/check_l1.py`); each finds the project root itself.
Formal delivery, shared-fixture tests and historical parser comparison use the local code and fixture
snapshots in this folder. `legacy/PROVENANCE.json` records the source versions; `legacy/` is only for
historical tests and is not the production parser or verifier.
