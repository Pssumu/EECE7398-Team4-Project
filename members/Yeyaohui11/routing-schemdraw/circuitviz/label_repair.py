"""Optional, verifier-gated repair of shorts using same-net labels.

Unlike Env.route, this tool deliberately changes layout.labels. The caller must
opt in, since labels are placement/presentation edits in the team protocol.
"""
from __future__ import annotations
import copy
from itertools import combinations

from agents.ir import NetLabel
from agents.loop.mocks import MockEnv, _on, visible_pins
from circuitviz.quality import metrics

_HARD = ('through_symbols', 'device_overlaps', 'net_contacts', 'label_clashes', 'text_clashes', 'crossings')


def _issues(verdict):
    """Represent a multi-net short as pairs to detect newly shorted net pairs."""
    shorts = set()
    other = set()
    for m in verdict.mismatches:
        if m.kind == 'short':
            shorts.update(combinations(sorted(set(m.nets)), 2))
        else:
            other.add((m.kind, tuple(sorted(m.nets)), tuple(sorted(m.pins))))
    return shorts, other


def _anchors(n, layout, index):
    wire = layout.wires[index]
    segs = list(zip(wire.points, wire.points[1:]))
    on_wire = lambda point: any(_on(point, a, b) for a, b in segs)
    points = {p for _, _, p in visible_pins(n, layout).get(wire.net, []) if on_wire(p)}
    points.update((p.x, p.y) for p in [*layout.ports, *layout.labels]
                  if p.net == wire.net and on_wire((p.x, p.y)))
    for j, other in enumerate(layout.wires):
        if j == index or other.net != wire.net:
            continue
        # The other wire can attach in the middle of this one, or vice versa.
        points.update(p for p in other.points if on_wire(p))
        points.update(p for p in wire.points
                      if any(_on(p, a, b) for a, b in zip(other.points, other.points[1:])))
    for rail in layout.rails:
        if rail.net != wire.net:
            continue
        rail_a, rail_b = (rail.x_min, rail.y), (rail.x_max, rail.y)
        points.update(p for p in (rail_a, rail_b) if on_wire(p))
        points.update(p for p in wire.points if _on(p, rail_a, rail_b))
        for a, b in segs:
            if a[0] == b[0] and min(a[1], b[1]) <= rail.y <= max(a[1], b[1]) and rail.x_min <= a[0] <= rail.x_max:
                points.add((a[0], rail.y))
    return sorted(points)


def repair_shorts_with_labels(n, layout, *, backend=None, max_replacements=3):
    """Replace problematic whole wires with labels only if verification improves.

    Returns (new_layout, change_records). Never mutates the caller's layout. A
    visible wire is removed only if two or more actual attachments are named;
    verifier mismatches and hard metric counts may not get worse. This is a
    layout-level heuristic, not independent SVG or hidden-bulk validation.
    """
    if type(max_replacements) is not int or max_replacements < 0:
        raise ValueError('max_replacements must be a non-negative integer')
    backend = backend or MockEnv()
    current = copy.deepcopy(layout)
    changes = []
    for _ in range(max_replacements):
        before_v, before_m = backend.verify(n, current), metrics(n, current)
        old_shorts, old_other = _issues(before_v)
        if not old_shorts:
            break
        points = {m.where for m in before_v.mismatches if m.kind == 'short' and m.where is not None}
        best = None
        for i, wire in enumerate(current.wires):
            if not any(_on(p, a, b) for p in points for a, b in zip(wire.points, wire.points[1:])):
                continue
            anchors = _anchors(n, current, i)
            if len(anchors) < 2:
                continue
            candidate = copy.deepcopy(current)
            del candidate.wires[i]
            added = []
            for x, y in anchors:
                if not any(t.net == wire.net and (t.x, t.y) == (x, y) for t in candidate.labels):
                    candidate.labels.append(NetLabel(wire.net, x, y))
                    added.append((x, y))
            cv = backend.verify(n, candidate)
            # A remaining same-net path can make some proposed labels redundant.
            # Remove only new labels and retain the removal only if the existing
            # verifier reports exactly the same issues and no new diagnostics.
            for anchor in added[:]:
                trial = copy.deepcopy(candidate)
                idx = next(j for j, t in enumerate(trial.labels)
                           if t.net == wire.net and (t.x, t.y) == anchor)
                del trial.labels[idx]
                tv = backend.verify(n, trial)
                if (_issues(tv) == _issues(cv) and (not cv.exact or tv.exact)
                        and (not cv.ok or tv.ok)
                        and set(tv.differences).issubset(set(cv.differences))):
                    candidate, cv = trial, tv
                    added.remove(anchor)
            shorts, other = _issues(cv)
            if not shorts < old_shorts or not other.issubset(old_other) or (before_v.ok and not cv.ok):
                continue
            # Preserve other non-mismatch validation errors from the backend.
            old_misc = set(before_v.differences) - {m.text() for m in before_v.mismatches}
            new_misc = set(cv.differences) - {m.text() for m in cv.mismatches}
            if not new_misc.issubset(old_misc):
                continue
            cm = metrics(n, candidate)
            if any(cm[k] > before_m[k] for k in _HARD):
                continue
            rank = (len(shorts), len(other), cm['net_contacts'], cm['crossings'],
                    cm['text_clashes'], len(added), cm['wire_length'])
            if best is None or rank < best[0]:
                best = (rank, candidate, {'net': wire.net, 'removed_wire': list(wire.points),
                                          'label_anchors': added, 'short_pairs_before': len(old_shorts),
                                          'short_pairs_after': len(shorts)})
        if best is None:
            break
        current = best[1]
        changes.append(best[2])
    return current, changes
