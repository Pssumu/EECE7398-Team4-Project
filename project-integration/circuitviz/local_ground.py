"""Conservative, opt-in local ground symbols for the formal SVG delivery path.

A symbol is a named net label, so the existing IR and independent SVG reader
reconstruct its connection without introducing a new schema or trusting SVG IDs.
"""
from __future__ import annotations

import copy
from agents.ir import NetLabel
from agents.loop.mocks import _boxes, _segments, visible_pins
from agents.loop.text_place import _overlap, _seg_hits
from agents.rubric.structure_lite import rails
from circuitviz.formal_svg import text_layout, unnamed_ground
from circuitviz.quality import labels, net_label_leaders, _text_size


def _signature(layout):
    return frozenset((lb.net, lb.x, lb.y) for lb in layout.labels)


def _bounds(net, x, y, named=True):
    if not named:   # lead and three bars only (formal_svg GROUND_LEAD, GROUND_BARS), small clearance
        return (x-.9, y+.2, x+.9, y+1.9)
    width, _ = _text_size(net)
    # Includes the lead, three bars and net name, with a small visual clearance.
    return (x-.9, y+.2, x+max(1.8, .95+width*.55/.7), y+2.1)


def regions_clear(n, layout, points, regions, reserved=(), ground_points=frozenset()):
    """Conservative clearance against final text, wiring and symbol geometry. ground_points: the
    ground symbols of the same drawing (the points themselves when they are ground symbols)."""
    boxes = dict(_boxes(n, layout))
    placed = text_layout(n, layout, frozenset(ground_points))      # texts as render_svg places them
    texts, _ = labels(n, placed)
    names = {p[0] for p in points}
    other_texts = [t.box for t in texts if not (t.kind == 'net' and t.owner in names)]
    other_leaders = [(a, b) for net, a, b in net_label_leaders(placed, texts)
                     if (net, *a) not in points]
    for i, region in enumerate(regions):
        if any(_overlap(region, box) for box in boxes.values()):
            return False
        if any(_overlap(region, b) for b in [*other_texts, *regions[:i], *reserved]):
            return False
        if any(_seg_hits(a, b, region) for _, a, b in _segments(layout)):
            return False
        if any(_seg_hits(a, b, region) for a, b in other_leaders):
            return False
        if any(region[0] <= p.x <= region[2] and region[1] <= p.y <= region[3] for p in layout.ports):
            return False
    return True


def local_ground_candidate(n, layout):
    """Return (candidate, symbols) or (None, empty set) when placement is unsafe.

    Only convert a whole ground net: every visible pin must have a clear space
    below it, and external ground ports/existing labels are left to the normal
    renderer. No placement or signal wire is changed. The caller must still
    perform both original-netlist and actual-SVG acceptance before delivery.
    """
    _, grounds = rails(n)
    visible = visible_pins(n, layout)
    out = copy.deepcopy(layout)
    points = set()
    boxes = dict(_boxes(n, layout))
    for net in sorted(grounds):
        pins = visible.get(net, [])
        # one pin is enough: a textbook draws a ground symbol under a single grounded pin too
        if not pins or not any(r.net == net for r in layout.rails):
            continue
        if any(p.net == net for p in layout.ports) or any(lb.net == net for lb in layout.labels):
            continue
        if len({pos for _, _, pos in pins}) != len(pins):
            continue
        # Side-facing and upward-facing pins need a different symbol direction.
        if any(pos[1] < boxes[dev][3] for dev, _, pos in pins):
            continue
        out.rails = [r for r in out.rails if r.net != net]
        out.wires = [w for w in out.wires if w.net != net]
        out.labels.extend(NetLabel(net, *pos) for _, _, pos in pins)
        points.update((net, *pos) for _, _, pos in pins)
    if not points:
        return None, frozenset()
    named = not unnamed_ground(n)
    regions = [_bounds(net, x, y, named) for net, x, y in sorted(points)]
    if not regions_clear(n, out, points, regions, ground_points=points):
        return None, frozenset()
    return out, frozenset(points)


class GroundStyleEnv:
    """Render only registered candidates as local grounds; delegate all else."""
    def __init__(self, env):
        self.env = env
        self._registered = {}

    def register(self, layout, points, supply_points=frozenset()):
        self._registered[_signature(layout)] = (points, supply_points)

    def points_for(self, layout):
        points = self._registered.get(_signature(layout), (frozenset(), frozenset()))[0]
        if any(r.net in {point[0] for point in points} for r in layout.rails):
            return frozenset()
        return points

    def supply_points_for(self, layout):
        points = self._registered.get(_signature(layout), (frozenset(), frozenset()))[1]
        if any(r.net in {point[0] for point in points} for r in layout.rails):
            return frozenset()
        return points

    def render(self, n, layout, path):
        points = self.points_for(layout)
        supply_points = self.supply_points_for(layout)
        if (points or supply_points) and str(path).lower().endswith('.svg'):
            from circuitviz.formal_svg import render_svg
            return render_svg(n, layout, path, ground_symbols=points, supply_symbols=supply_points)
        return self.env.render(n, layout, path)

    def __getattr__(self, name):
        return getattr(self.env, name)
