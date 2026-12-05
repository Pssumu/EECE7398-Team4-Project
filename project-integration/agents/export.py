"""Export step after routing: merge a net's collinear overlapping wire pieces.

members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 3 decision 8: v1 refuses a positive-length
collinear overlap in the final product (wires and rails), and "the router may merge a net's
duplicate pieces before export". The stand-in router (MockEnv.route) leaves such overlaps, so the
formal flow (agents/pipeline.run_from_spice) runs this step before the final acceptance check.

Only same-net pieces on one line that share more than a point are merged (their union is drawn
once); pieces that only touch end to end are kept as they are, and nothing else changes, so the
connectivity read from the drawing is the same.
"""
from __future__ import annotations

import copy

from agents.ir import Layout, Wire


def _merge(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    out: list[list[int]] = []
    for lo, hi in sorted(intervals):
        if out and lo < out[-1][1]:                      # overlap of positive length
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return [(a, b) for a, b in out]


def merge_overlaps(layout: Layout) -> tuple[Layout, int]:
    """(layout with every net's overlapping collinear pieces merged, number of overlaps removed).
    Wires of nets without an overlap are returned unchanged."""
    out = copy.deepcopy(layout)
    by_net: dict[str, list[Wire]] = {}
    for w in out.wires:
        by_net.setdefault(w.net, []).append(w)
    wires: list[Wire] = []
    removed = 0
    for net, ws in by_net.items():
        horiz: dict[int, list] = {}
        vert: dict[int, list] = {}
        other = []
        for w in ws:
            for a, b in zip(w.points, w.points[1:]):
                if a == b:
                    continue
                if a[1] == b[1]:
                    horiz.setdefault(a[1], []).append((min(a[0], b[0]), max(a[0], b[0])))
                elif a[0] == b[0]:
                    vert.setdefault(a[0], []).append((min(a[1], b[1]), max(a[1], b[1])))
                else:
                    other.append((a, b))                 # diagonal: left as it is
        merged_h = {y: _merge(iv) for y, iv in horiz.items()}
        merged_v = {x: _merge(iv) for x, iv in vert.items()}
        found = sum(_overlaps(v) for v in [*horiz.values(), *vert.values()])
        if not found:
            wires.extend(ws)                             # nothing to merge: keep the router's wires
            continue
        removed += found
        for y, ivs in sorted(merged_h.items()):
            wires += [Wire(net, [(a, y), (b, y)]) for a, b in _split(ivs, horiz[y])]
        for x, ivs in sorted(merged_v.items()):
            wires += [Wire(net, [(x, a), (x, b)]) for a, b in _split(ivs, vert[x])]
        wires += [Wire(net, [a, b]) for a, b in other]
    out.wires = wires
    return out, removed


def _overlaps(intervals) -> int:
    """Number of pairs of pieces on one line that share more than a point."""
    iv = sorted(intervals)
    return sum(1 for i, (lo, hi) in enumerate(iv) for lo2, hi2 in iv[i + 1:] if min(hi, hi2) - max(lo, lo2) > 0)


def _split(merged, original):
    """Merged intervals, cut again at the original pieces' ends that touch end to end only
    (so a corner or a T point stays a wire end, as the router drew it)."""
    ends = sorted({p for lo, hi in original for p in (lo, hi)})
    out = []
    for lo, hi in merged:
        cuts = [lo] + [p for p in ends if lo < p < hi] + [hi]
        out += [(a, b) for a, b in zip(cuts, cuts[1:]) if a != b]
    return out
