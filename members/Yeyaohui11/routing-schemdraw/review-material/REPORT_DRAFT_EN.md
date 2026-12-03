# Draft report section: routing and rendering

**Draft for team review; not a final experimental result.** Stage 2 structure
analysis, stage 3 placement, the baseline maze router and the L1/L2 agents were
implemented by Alessio. Yaohui's contribution is an experimental Env adapter,
multistart routing, label repair, an aligned metric/recommendation proposal,
Schemdraw rendering, four-terminal safeguards, fixtures, and validation scripts.

Given a placed layout, the baseline routes nets on a Manhattan grid. The
experimental adapter generates a small deterministic set of network orders and
accepts a candidate only if the existing layout verifier reports no new
connectivity issues and hard readability metrics do not worsen. An explicitly
opted-in postprocessing step can replace some shorting wires with same-name net
labels; it records the edits and rejects candidates that worsen verification or
hard metrics. It cannot guarantee a repair for every layout.

The renderer uses the team's pin-anchor geometry, Schemdraw symbols, rails,
ports, inferred junction dots and visible label leaders. The strict mode requires
four-terminal MOS symbols and rejects hidden bodies in the L1/L2 validation gate.
SVG IDs locate visible primitives; their presence is not evidence of electrical
correctness. The current team SVG verifier is not implemented.

On 20 **proto20 initial layouts**, with MOS bodies explicitly displayed, the
existing layout verifier reported 17/20 exact matches before optional label repair
and 19/20 after; reported shorts decreased from 5 to 1. The remaining failure is
`ag-1006`. The same verifier helps select candidates, so these are not independent
correctness measurements. The data was used during development; these are not
held-out results. The final SVG has not been independently validated.

Illustrations in `figures/delivery-draft/` include a five-transistor layout that
passes the existing layout check, a red-bannered `ag-1006` failure, and one
L1/L2 pair using the same renderer. The failure is not accepted output; no claim
is made that the L2 score represents independent human judgment. Two additional
randomized A/B pairs have been prepared as a private internal rating pilot; no
ratings or human preference conclusions are available yet.

Before final submission, the team must agree the IR, SVG geometry and metric
contract, independently verify the SVG and all MOS terminals, run a locked
independent test set and complete L1/L2 comparisons, and obtain human ratings.
The prototype does not yet satisfy those conditions.
