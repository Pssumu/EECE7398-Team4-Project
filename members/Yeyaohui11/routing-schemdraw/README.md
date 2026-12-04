# Experimental routing and Schemdraw adapter — Yaohui Ye

**Shared-project update (2026-12-03):** `project/` now contains its own parser,
shared junction rule and final SVG verifier. `SchemdrawEnv(formal_svg=True)` is
an opt-in SVG renderer for that interface; see
[integration results](review-material/PROJECT_INTEGRATION_CN.md). The older
sections below describe the earlier prototype and remain useful for its legacy
examples; their statements that the team SVG verifier does not exist are no
longer current. The formal renderer has not replaced the team default.

This is my routing, readability and rendering prototype for the team project. It
implements Alessio's `Env` protocol using `Netlist` and `Layout` from
`members/alemarefanim/agents`. **It is experimental and not wired into the team
default pipeline.** It was developed against team commit `0daa6e9` and retested
on `aad9d70`; the intervening commit changes project documents, not the agent API.

For the changes, measurements and known risks, see [CHANGES.md](CHANGES.md).
The candidate router adapts Alessio's `MockEnv.route` and uses his maze router,
layout objects and verification implementation; their ownership remains with him
and the team. My code selects among alternatives, provides new metric estimates,
and renders with Schemdraw. Verification is Alessio's current layout-level
verifier, not Zhaoting's independent checker or final SVG verification.

## Setup

From this directory, with Python 3.11 or later:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-integration.txt
export TEAM_CODE="$(cd ../../alemarefanim && pwd)"
export PYTHONPATH="$TEAM_CODE:$PWD"
export PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
```

The `TEAM_CODE` path points at the sibling `members/alemarefanim/` directory;
adjust it if the project is relocated. The environment stays local and should
not be committed.

For the current shared-project interface instead, from this directory:

```bash
export TEAM_CODE="$(cd ../../../project && pwd)"
export PYTHONPATH="$TEAM_CODE:$PWD"
python -m unittest discover -s tests -v
python examples/alessio/run_formal_integration.py --optimize --out result/formal-ag1605
```

The output directory must be empty. The script writes the source truth, adapted
netlist, exported layout, Schemdraw SVG, acceptance report and run metadata. A
failure before acceptance is recorded in `failure.json`; it does not count as a
passed image. The optional optimization is a bounded, rule-based smoke run.
The experimental formal SVG uses the shared B + M1 layout and verifier; the
legacy `require_mos_bodies=True` option remains available when every MOS body
must be drawn. SVG and PNG are different renderer paths; validate the exact SVG
you plan to deliver. Current SVG acceptance has documented limitations.

For congested circuits the shared delivery CLI also supports an **opt-in**
`--recover-congestion` fallback. It can widen placement and replace some wires
with same-name net labels, then checks both the layout and the actual SVG. See
`project/复杂电路布线优化_CN.md` for reproduction, metrics and readability
tradeoffs; it is not the default router or a held-out benchmark.

```bash
python -m unittest discover -s tests -v
python examples/alessio/run_five_t_ota.py
python examples/alessio/run_pipeline.py
python examples/alessio/benchmark.py "$TEAM_CODE/data/subsets/proto20/spice" --out result/comparison
python examples/alessio/l1_ab.py "$TEAM_CODE/data/subsets/proto20/spice" --out result/l1_smoke.csv
```

The last two commands evaluate the fixed proto20 set. The L1 comparison is a
small smoke test: one iteration and up to three candidates, with no L2 and no
model calls. Scripts write only to this directory's output paths, not the team
member's directory.

The earlier standalone prototype also remains available:

```bash
python -m circuitviz examples/differential_pair.json --out result/standalone
```

## Integrating with the experimental pipeline

```python
from circuitviz.alessio import SchemdrawEnv
from agents.pipeline import run_pipeline

env = SchemdrawEnv()
result = run_pipeline(netlist, env, picture='result.svg')
print(env.verify(netlist, result.layout))
print(env.last_route_report)
```

`route` preserves the original router as a baseline and evaluates alternative
net orders; it only accepts a candidate when verification and each hard metric
are no worse. `metrics` uses this prototype's geometry and text estimates;
`verify` delegates to Alessio's verifier; `render` writes `.svg` or `.png`.
`ok` alone does not prove exact connectivity: inspect `exact` and `shorts`.
A failed baseline may still be returned when no better candidate is found.

Limitations: final SVG is not independently verified; the team's MOS body-pin
visibility convention needs agreement; the optional unified recommendations
still require team agreement and are not the default; text bounds are estimates;
unsupported symbols raise errors. Seven alternative orders also increase runtime.
Do not treat this as a drop-in production replacement before team review.

## Included example drawings

- [Standalone differential-pair SVG](figures/standalone/schematic.svg), with its
  [routing data](figures/standalone/routes.json) and [metrics](figures/standalone/metrics.json).
- Five-transistor OTA in [SVG](figures/ota/five_t_ota.svg) and
  [PNG](figures/ota/five_t_ota.png); the [pipeline SVG](figures/ota/pipeline.svg)
  is from a limited L1/L2 smoke run.
- Circuit `ag-142` with the original router: [SVG](figures/comparison/ag-142-before.svg)
  / [PNG](figures/comparison/ag-142-before.png); with the experimental router:
  [SVG](figures/comparison/ag-142-after.svg) / [PNG](figures/comparison/ag-142-after.png).

These drawings are generated examples, not independently verified final
schematics. See the test conditions and caveats in [CHANGES.md](CHANGES.md).

## Optional short repair with explicit net labels

The ordinary `Env.route` still changes wires only. For a separate, explicitly
opted-in presentation edit, `repair_shorts_with_labels` can replace a problematic
wire with same-net labels on its surviving attachments. It first checks the
existing layout verifier and rejects candidates with new connection problems or
worse hard metrics. It returns a new layout and a list of changes; it does not
mutate the input. Check `env.verify(n, fixed).exact` and `.shorts` after calling
it, as it may leave a short unresolved.

```python
from circuitviz.label_repair import repair_shorts_with_labels
fixed, changes = repair_shorts_with_labels(netlist, routed_layout)
```

Example and 20-case benchmark:

```bash
python examples/alessio/repair_shorts.py "$TEAM_CODE/data/subsets/proto20/spice/ag-734.sp"
python examples/alessio/benchmark_label_repair.py "$TEAM_CODE/data/subsets/proto20/spice" --out result/label-benchmark --render
```

See [routing and rendering review](ROUTING_RENDERING_REVIEW.md), including the
experimental results, measured tradeoffs and remaining verification gaps.

## Four-terminal MOS mode

The team's current first-version plan requires MOS body pins to be shown and
verified. Prepare them explicitly **before** routing, then use the strict renderer:

```python
from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
layout = prepare_mos_bodies(netlist, layout)  # copy; raises if D/G/S/B is missing
v = SchemdrawEnv(require_mos_bodies=True)
routed = v.route(netlist, layout)
verdict = v.verify(netlist, routed)  # inspect exact and shorts
v.render(netlist, routed, 'result.svg')
```

`require_mos_bodies=True` refuses to render a MOS with a missing or hidden body;
it also rejects such candidates in the layout verifier used by L1/L2 gates. It
does **not** itself check the final SVG or guarantee that routing passed.
The example script requires an exact layout match before writing an SVG:

```bash
python examples/alessio/render_four_terminal.py
python examples/alessio/render_four_terminal.py --spice "$TEAM_CODE/data/subsets/proto20/spice/ag-734.sp" --repair-short-labels
python examples/alessio/benchmark_label_repair.py "$TEAM_CODE/data/subsets/proto20/spice" --four-terminal --render
```

The optional `--repair-short-labels` explicitly changes presentation labels and
should only be used when permitted by the team workflow. See the updated
[review](ROUTING_RENDERING_REVIEW.md) for the four-terminal results and gaps.

## Work for team review

- [Geometry contract draft](GEOMETRY_CONTRACT_DRAFT.md) and
  [shared fixture and fault cases](examples/shared_fixture/README.md) are for
  discussion with Zhaoting, not an approved SVG validation contract.
- [Metric contract draft](METRIC_CONTRACT_DRAFT.md) documents the optional
  `circuitviz.recommend.recommend` function, whose findings share the geometry
  counted by `circuitviz.quality.metrics`. The team defaults are unchanged.
- [Example drawings](figures/delivery-draft/README.md),
  [Chinese task status](review-material/STATUS_CN.md), and
  [English report draft](review-material/REPORT_DRAFT_EN.md) state the current
  verification limits and the remaining joint work.
- `examples/alessio/make_blind_pilot.py` builds an internal A/B pilot from
  previously used circuits; keep its answer key separate from the shared
  images. It is not an independent evaluation.
