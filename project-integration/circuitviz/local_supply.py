"""Opt-in local, named supply symbols with conservative clearance checks."""
from __future__ import annotations

import copy
from agents.ir import NetLabel
from agents.loop.mocks import _boxes, visible_pins
from agents.rubric.structure_lite import rails
from circuitviz.formal_svg import unnamed_ground
from circuitviz.local_ground import _bounds as ground_bounds, regions_clear
from circuitviz.quality import _text_size


def _bounds(net, x, y):
    width, _ = _text_size(net)
    return (x-.9, y-2.1, x+max(1.8, .95+width*.55/.7), y-.2)


def local_supply_candidate(n, layout, ground_points=frozenset()):
    """Make a whole supply net local only when every visible terminal is clear.

    External supply ports, pre-existing labels, and non-upward facing pins keep
    their original rails. Both IR and the actual SVG still need acceptance.
    """
    supplies, _ = rails(n)
    visible = visible_pins(n, layout)
    boxes = dict(_boxes(n, layout))
    out = copy.deepcopy(layout)
    points = set()
    for net in sorted(supplies):
        pins = visible.get(net, [])
        if not pins or not any(r.net == net for r in layout.rails):
            continue
        if any(p.net == net for p in layout.ports) or any(lb.net == net for lb in layout.labels):
            continue
        if len({pos for _, _, pos in pins}) != len(pins):
            continue
        if any(pos[1] > boxes[dev][1] for dev, _, pos in pins):
            continue
        out.rails = [r for r in out.rails if r.net != net]
        out.wires = [w for w in out.wires if w.net != net]
        out.labels.extend(NetLabel(net, *pos) for _, _, pos in pins)
        points.update((net, *pos) for _, _, pos in pins)
    if not points:
        return None, frozenset()
    regions = [_bounds(net, x, y) for net, x, y in sorted(points)]
    named = not unnamed_ground(n)
    reserved = [ground_bounds(net, x, y, named) for net, x, y in ground_points]
    if not regions_clear(n, out, points, regions, reserved, ground_points=ground_points):
        return None, frozenset()
    if ground_points and not regions_clear(n, out, ground_points, reserved, regions, ground_points=ground_points):
        return None, frozenset()
    return out, frozenset(points)
