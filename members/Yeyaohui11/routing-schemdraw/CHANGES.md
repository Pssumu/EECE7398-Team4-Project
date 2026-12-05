# Yaohui's changes and current results

## Local named supply symbols (2026-12-05)

- Add optional local T-shaped supply symbols with names, clearance checks, independent ground/supply fallbacks and dual IR/actual-SVG acceptance. Existing verification reads the name and leader; the T-bar is artwork.
- The reference-inspired example produces two VDD and two ground symbols, with 6/6 nets passing and no warnings; it is one test, not a general benchmark. See `project-integration/docs/LOCAL_SUPPLY_SYMBOLS.md` for limitations and use.

## Local ground symbols (2026-12-05)

- Opt-in named ground symbols at visible pins, with conservative clearance checks and fallback to the original rail. The shared delivery path independently verifies the resulting IR and actual SVG. SVG acceptance reads the visible net name and leader; the ground bars are artwork rather than a newly recognized SVG schema kind.
- Reference-inspired test: two local symbols, 6/6 nets passing in both layers; two VDD rail endpoint warnings remain. See `project-integration/docs/LOCAL_GROUND_SYMBOLS.md` for usage and limitations.

## Shared project integration (2026-12-03)

- `formal_svg.py` and `SchemdrawEnv(formal_svg=True)` produce a Schemdraw SVG
  with the shared project's grid, IDs, roles and junction rule; the original
  experimental renderer remains available. Two-terminal symbols use explicit
  angle and length so their displayed pins reach the intended anchors.
- The shared `run_from_spice` now checks the SVG it actually generated when no
  separate SVG was supplied. This is a final-acceptance change, not a claim
  that every routing candidate is valid.
- Both shared reference layouts pass the current layout and SVG checks.
  Real inputs `ag-1605` and `ag-1635` pass both checks (13/13 and 15/15 nets);
  each report retains four dangling rail-end warnings. One bounded L1/L2 run
  on `ag-1605` accepted no edits and is not evidence of improvement.
- `tapx4d26wf` is rejected before final acceptance because the drawn junctions
  would connect different nets. See `figures/formal-integration/` for the
  pictures, reports, reproduction script and failure record. These are not a
  held-out benchmark; team review and broader evaluation remain necessary.

## Changes

- `circuitviz/alessio.py`: adapter for Alessio's `Env` interface with Schemdraw
  SVG/PNG rendering. Uses the team's placement, pin, wire, rail and port data;
  makes T junctions visible and rejects dots that would visually join two nets.
- `circuitviz/optimized_router.py`: experimental deterministic multi-order
  router, adapted from Alessio's `MockEnv.route` and maze implementation.
  Rejects candidates with new verification differences or worse hard metrics;
  keeps the original result when no acceptable candidate improves it. The
  existing verifier is not independent of this selection process.
- `circuitviz/quality.py`: experimental metrics that merge same-net collinear
  segments, count actual changes of direction, estimate full area, and place
  labels using conservative font-size estimates. Its definitions differ from the
  current team metrics and need agreement before use in a final evaluation.
- `tests/` and `examples/alessio/`: unit/integration tests, standalone demos,
  a fixed-placement benchmark and a small L1 A/B smoke test. The old standalone
  prototype remains in `core.py` / `render.py`.

## Measured results (team commit `0daa6e9`)

On proto20's **initial placements**, without L1/L2, applying the same new metric
implementation to both routes:

| Measure | Existing route | Experimental route |
|---|---:|---:|
| Crossings | 118 | 115 |
| Different-net contacts | 8 | 6 |
| Bends | 303 | 293 |
| Exact layout matches under existing verifier | 17/20 | 18/20 |

Four circuits changed on the reported route metrics. ag-1006's initial layout
went from two reported shorts to zero. These are initial-placement results, not
proof of a complete pipeline or correctness of the SVG; other short reports
remain. Original crossing numbers reported elsewhere used different definitions.

In an additional 4-circuit L1 smoke test (one iteration, up to three candidates),
three circuits had fewer crossings; ag-734 had one short reported in both. For
ag-1006 the original pipeline also fixed the short within that L1 iteration.
The experimental version was slower; for ag-1006 it took approximately 3.71 s
versus 0.37 s in one run. ag-983 had fewer crossings but more bends.

Reproduction scripts and per-circuit data are in `examples/alessio/` and
`results/`. The label-clash comparison in the CSV uses the new text-placement
estimates on both routing outputs; `legacy_label_clashes` additionally reports
the original text positions with the new estimate. Font estimates are not a
pixel-level SVG measurement.

## Retest on the refreshed repository

Retested on `aad9d70` after the team repository was recloned. All 17 tests passed;
the fixed-placement proto20 comparison reproduced the same totals shown above.
The intervening upstream change adds or reorganizes project documentation and
does not alter the agent interfaces.

## Before replacing the default

1. Agree on the shared IR and independent geometric/SVG validation with Zhaoting,
   including hidden MOS body pins, crossings and junctions.
2. Align metric and text conventions with Alessio's recommendations and gates.
3. Evaluate the full L1/L2 pipeline on more circuits with independent metrics,
   runtime measurements and human inspection. Investigate the remaining shorts.

## Generated drawing examples

The `figures/` directory contains our generated standalone differential pair,
Alessio-interface five-transistor OTA and pipeline examples, and before/after
`ag-142` pictures in SVG/PNG. These supplement the runnable scripts and metrics;
they do not change the team's default renderer or demonstrate final SVG
connectivity verification.

## Team review package (current)

Strict four-terminal mode now rejects hidden MOS body pins during layout
verification, so the existing L1/L2 gates cannot accept that edit. An explicit
regression test attempts an otherwise higher-scoring hidden-body edit. SVG
elements have repeatable identifiers for locating visible objects; identifiers
alone are not evidence of connectivity. A shared hand-built fixture exercises
Zhaoting's current geometry checker, but its SVG layer remains unverifiable.

The optional unified findings and L1 recommendations use the same hard-metric
geometry. Their definitions and weights remain a proposal, not team defaults.
The review package also contains an explicitly marked failed drawing,
same-renderer L1/L2 examples, a report draft, candidate source links and a
generator for an internal blind pilot. See `review-material/STATUS_CN.md` for
the task-by-task status. A locked independent test set, real parser-to-SVG
integration, independent SVG verification and human ratings remain outstanding.

## Further routing and drawing work

- `circuitviz/label_repair.py`: opt-in tool for replacing a shorting wire with
  connected same-net labels, with layout-level verification and hard-metric
  guards. The default router does not edit labels. Redundant new labels are
  removed only when the existing verifier reports no new issues.
- `circuitviz/quality.py` and `alessio.py`: net labels use a visible anchor dot
  and a clearance-checked leader to their text; floating labels and ambiguous
  leaders fail instead of producing misleading pictures. The renderer warns if
  an undrawn MOS body belongs to a net distinct from its source.
- `optimized_router.py`: avoids a duplicate maze search on fallback paths.
- Added tests and an opt-in 20-case benchmark. In fixed initial placements, the
  current layout verifier reports exact matches 18/20 to 20/20 and shorts 3 to
  0; these figures **do not validate hidden body pins or the final SVG** and
  are not a claim about complete L1/L2 optimization. See
  [ROUTING_RENDERING_REVIEW.md](ROUTING_RENDERING_REVIEW.md).

## Four-terminal MOS support for the current team plan

Added `prepare_mos_bodies()` (works on a copy), an optional strict renderer that
rejects missing/hidden MOS body pins, a four-terminal example and regression
checks. The source pins are shown before routing; the route protocol still edits
wires only. The example checks the existing verifier's `exact` result before
writing its SVG. In the proto20 initial-layout test, with all MOS bodies visible,
the existing layout verifier reports 17/20 exact before optional label repair
and 19/20 after; **one short remains**. This result is separate from the relaxed
body-hidden 20/20 check. Final SVG verification is still not implemented.
