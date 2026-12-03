# Structure, placement and routing maintainer guide

Scope: understand and maintain existing stage 2–4 code; do not claim authorship of
Alessio's implementation. Details below describe the checked-out team version.

1. `agents/graph/typed_graph.py` builds a typed device/net graph; `blocks.py`
   and `analysis.py` match candidate blocks, mirrors and stage structure. The
   result is a `Structure` containing stage order, groups and symmetry hints.
   Recognizers are heuristic: a matched pair or stage can be misidentified.
2. `agents/place/initial.py` builds a deterministic placement plan then places
   symbols and ports on the grid. `place/order.py` can reorder columns to reduce
   crossings. Device orientation/anchors are defined by `agents/ir.py`, not by
   guessing from the rendered image. Geometry quality still depends on the plan.
3. `agents/loop/mocks.py` routes each net and uses `agents/loop/maze.py` for
   obstacle-aware Manhattan search. It handles wires, rails, ports and labels;
   candidate searches can fail and the fallback is not a proof of correctness.
   The opt-in candidate router in `circuitviz/optimized_router.py` tries more
   net orders and keeps acceptable candidates, while `label_repair.py` is an
   explicit separate label edit and may remain unable to remove a short.
4. `quality.py` produces the proposed deterministic L1 measurements;
   `recommend.py` derives issue advice from the same findings, plus upstream
   heuristics. `SchemdrawEnv` implements the experimental Env protocol. In
   strict mode its `verify` must reject a hidden MOS body before L2 can accept it.
5. Ownership and verification: `Env.verify` currently wraps Alessio's layout
   verifier; it is not Zhaoting's independent checker and is not an SVG check.
   Inspect `exact`, `shorts`, failure diagnostics and strict-body status; do not
   equate the historical `ok` flag with full electrical correctness.

On this checkout, 31 upstream tests across graph, structural checks, placement,
route ordering, evaluation and verification passed; one graph round-trip test
was deliberately deselected because its default writes into the other member's
`runs/` directory. This is a targeted offline check, not full team acceptance.
Additional local tests and a shared fixture are documented in the README.
