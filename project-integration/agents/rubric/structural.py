"""
Structural correctness: the symmetry and grouping a schematic shows say something about the circuit,
so they are part of correctness, not style. A drawing that scatters a matched pair or mixes two
stages misrepresents the design even with every wire right: the drawing is how a reader sees which
devices are matched (offset, CMRR; Razavi's half-circuit analysis reads the symmetric drawing, book
p. 113) and which devices form a stage.

They are constraints that may never get worse (agents/loop/gate.py), not a pass/fail verdict: the
textbooks themselves break every item below in some figures (Allen & Holberg stagger differential
pairs over two rows with both gates on one side; cross-coupled pairs are drawn with crossed halves),
so requiring zero would call textbook figures wrong (docs/PROGRESS.md, step P).

    check(netlist, layout, structure) -> CheckResult  (same type as the rubric checks)

SYM  symmetry of matched structures. For every symmetry group (a differential pair and the pairs
     hanging off its two drains: loads, cascodes; agents/rubric/structure_lite.py):
       - each matched pair on one row (the two counterparts side by side);
       - the half circuits are not crossed: every pair has its first-half device on the same side
         as the differential pair's first-half device;
       - the differential pair drawn as mirror images (gates on opposite sides).
GRP  grouping. Each stage occupies its own region of the drawing: no transistor of another stage,
     and no auxiliary (bias, start-up) transistor, sits inside it. A stage's region is the box
     around its transistors' channel lines; when every stage is centred on the axis (fully
     differential circuits, drawn outward from the middle), each half of a stage is its own region.

What is NOT here, because it is a drawing habit rather than a statement about the circuit (it
stays in the rubric score): gates of the differential pair facing outward and the tail centred
below the pair (R4), stages ordered left to right (R5), bias circuitry all on one side (R7), and
devices on one bias line sharing a row (R11).

`faults(n, layout, s)` = violated items per check ({"SYM": k, "GRP": m}); the gate never lets
either grow. The matched pairs and stages come from the structure analysis (the stand-in
structure_lite until Qian's arrives), so its mistakes show up here too: it reads a Schmitt trigger
with unequal loads (ag-650) as a matched pair, and splits a cascode mirror across a resistor (ag-983).
"""
from __future__ import annotations

import statistics

from agents.ir import BlockKind, Layout, Netlist, Structure
from agents.rubric.checks import CHECKS as RUBRIC_CHECKS
from agents.rubric.checks import CheckResult, _Geo, _result, aux_devices
from agents.rubric.structure_lite import CHANNEL


def _sign(v: float) -> int:
    return (v > 0) - (v < 0)


def sym_matched(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    g = _Geo(n, layout)
    if s is None:
        return _result("SYM", 0, 0, [])
    diff = {frozenset(b.devices) for b in s.blocks if b.kind is BlockKind.DIFF_PAIR}
    passed = items = 0
    bad = []
    for grp in s.symmetry:
        pairs = [p for p in grp.pairs if p[0] in g.pl and p[1] in g.pl]
        if not pairs:
            continue
        a0, b0 = pairs[0]
        ref = _sign(g.channel_x(a0) - g.channel_x(b0))
        for k, (a, b) in enumerate(pairs):
            items += 1
            if g.y(a) == g.y(b):
                passed += 1
            else:
                bad.append(([a, b], f"matched pair {a}/{b} not on one row"))
            if k and ref:
                items += 1
                if _sign(g.channel_x(a) - g.channel_x(b)) == ref:
                    passed += 1
                else:
                    bad.append(([a, b, a0, b0], f"half circuits crossed: {a} is not on the side of {a0}"))
            if frozenset((a, b)) in diff:
                items += 1
                if g.gate_side(a) and g.gate_side(a) == -g.gate_side(b):
                    passed += 1
                else:
                    bad.append(([a, b], f"differential pair {a}/{b} not drawn as mirror images"))
    return _result("SYM", passed, items, bad)


def stage_regions(n: Netlist, layout: Layout, s: Structure) -> list[tuple[int, list[str], tuple]]:
    """(stage number, transistors, box (x0, y0, x1, y1) of their channel lines) per region."""
    g = _Geo(n, layout)
    stages = [(st.order + 1, [i for i in st.devices if i in g.pl and g.dev[i].type in CHANNEL])
              for st in sorted(s.stages, key=lambda st: st.order)]
    stages = [(k, ids) for k, ids in stages if ids]
    if not stages:
        return []
    lo, hi, axis = g.extent()
    centred = len(stages) >= 2 and all(
        abs(statistics.mean(g.channel_x(i) for i in ids) - axis) <= 0.1 * (hi - lo) for _, ids in stages)
    parts = []
    for k, ids in stages:
        if centred:                         # left half, devices on the axis, right half
            for half in ([i for i in ids if g.channel_x(i) < axis - 1],
                         [i for i in ids if abs(g.channel_x(i) - axis) <= 1],
                         [i for i in ids if g.channel_x(i) > axis + 1]):
                if half:
                    parts.append((k, half))
        else:
            parts.append((k, ids))
    return [(k, ids, (min(map(g.channel_x, ids)), min(map(g.y, ids)),
                      max(map(g.channel_x, ids)), max(map(g.y, ids)))) for k, ids in parts]


def _inside(x: float, y: float, box: tuple) -> bool:
    """Strictly between the box's columns and within its rows (one row of devices is a region too)."""
    x0, y0, x1, y1 = box
    return (x0 < x < x1 and y0 <= y <= y1) or (x0 == x1 == x and y0 < y < y1)


def grp_regions(n: Netlist, layout: Layout, s: Structure | None = None) -> CheckResult:
    g = _Geo(n, layout)
    if s is None or not s.stages:
        return _result("GRP", 0, 0, [])
    regions = stage_regions(n, layout, s)
    if not regions:
        return _result("GRP", 0, 0, [])
    owner = {i: k for k, ids, _ in regions for i in ids}
    aux = [i for i in aux_devices(n, s, g) if g.dev[i].type in CHANNEL]
    passed = items = 0
    bad = []
    for i in [*owner, *aux]:
        mine = owner.get(i)                 # None = auxiliary
        items += 1
        hit = next((k for k, ids, box in regions if k != mine and _inside(g.channel_x(i), g.y(i), box)), None)
        if hit is None:
            passed += 1
        else:
            what = f"stage {mine}" if mine else "auxiliary"
            bad.append(([i, *next(ids for k, ids, _ in regions if k == hit)],
                        f"{i} ({what}) sits inside stage {hit}"))
    return _result("GRP", passed, items, bad)


DEFINITIONS = {   # for the model prompts; the same rules as the checks above, plus what only judgement can tell
    "SYM": "Correctness. Each matched pair (the differential pair and the pairs hanging off its drains) drawn "
           "side by side on one row, the two half circuits not swapped left/right, the differential pair drawn as "
           "mirror images. Textbooks (Allen & Holberg) sometimes stagger a differential pair over two rows to avoid "
           "crossings: still a SYM problem, but say it is a textbook choice. In a cross-coupled pair, which half sits "
           "on which side is a drawing choice (its drains or gates cross): do not report crossed halves there. Pass "
           "switches, and two devices with different values (R1 = 20k vs R2 = 10k), are not matched pairs.",
    "GRP": "Correctness. Each stage occupies its own region of the drawing, with no transistor of another stage and "
           "no bias device inside it; a fully differential circuit may split a stage into two mirrored halves. The "
           "automatic stage grouping can be wrong: judge by what the circuit does (a cascode load belongs to its stage).",
}
CHECKS = {"SYM": sym_matched, "GRP": grp_regions}
KIND = {"SYM": "symmetry", "GRP": "grouping"}
ALL_CHECKS = {**RUBRIC_CHECKS, **CHECKS}          # rubric conventions + structural correctness


def check_all(n: Netlist, layout: Layout, s: Structure | None) -> dict[str, CheckResult]:
    return {cid: fn(n, layout, s) for cid, fn in CHECKS.items()}


def faults(n: Netlist, layout: Layout, s: Structure | None) -> dict[str, int]:
    """Violated items per structural check, e.g. {"SYM": 0, "GRP": 1}."""
    return {cid: len(r.violations) for cid, r in check_all(n, layout, s).items()}
