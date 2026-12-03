"""Rebuild connectivity from layout geometry (union-find).

Rules (work plan M1-B draft; docs/verifier.md section 3):
- Every place where something can connect is a "candidate point": wire
  endpoints, junction dots, pin anchors, label anchors. Wires crossing anywhere
  else never connect (a connection always needs one of these at the point).
- At a point P, each wire passing through P's interior gives 2 arms, each wire
  ending at P gives 1 arm, each pin anchored at P gives 1 arm.
  * junction dot at P: everything at P is connected;
  * degree <= 2 (end-to-end, corner, straight split, pin on a wire end): connected;
  * degree 3 or more without a dot: arms in opposite directions continue (a wire
    passing straight through stays one wire, split or not); nothing else joins.
    Degree 3 is `ambiguous_t` (the branch is cut);
  * degree 4, only wire arms, two straight pairs, no dot: a crossing; each
    straight pair continues, the two pairs do not connect. A pin or label
    there is an error;
  * anything else without a dot: `ambiguous_point`.
  Because a wire that is split at P and a wire that is not give the same arms,
  "unsplit / one split / both split" crossings and T's give the same result
  (Codex review 2026-12-03, finding 7).
- Collinear wires overlapping in more than one point: `overlap_wire`.
- Labels attach to whatever is at their anchor; labels with the same text are
  one net (the drawing is flattened, so the whole sheet is one scope).
"""
from __future__ import annotations

from collections import defaultdict
from math import gcd

from .layout import Layout, Point, Wire


class _DSU:
    def __init__(self):
        self.parent: dict = {}

    def add(self, x):
        self.parent.setdefault(x, x)

    def find(self, x):
        self.add(x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _dir(a: Point, b: Point) -> tuple[int, int]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    g = gcd(abs(dx), abs(dy)) or 1
    return (dx // g, dy // g)


def _on_segment(p: Point, w: Wire) -> bool:
    (x1, y1), (x2, y2) = w.a, w.b
    if (x2 - x1) * (p[1] - y1) - (y2 - y1) * (p[0] - x1) != 0:
        return False
    return min(x1, x2) <= p[0] <= max(x1, x2) and min(y1, y2) <= p[1] <= max(y1, y2)


def _collinear_overlap(u: Wire, v: Wire) -> bool:
    """True if u and v lie on one line and share more than a single point."""
    ux, uy = u.b[0] - u.a[0], u.b[1] - u.a[1]
    for q in (v.a, v.b):
        if ux * (q[1] - u.a[1]) - uy * (q[0] - u.a[0]) != 0:
            return False

    def t(q):  # position along u's direction
        return q[0] * ux + q[1] * uy

    lo_u, hi_u = sorted((t(u.a), t(u.b)))
    lo_v, hi_v = sorted((t(v.a), t(v.b)))
    return min(hi_u, hi_v) - max(lo_u, lo_v) > 0


def _err(kind, at=None, **kw):
    e = {"type": kind, **kw}
    if at is not None:
        e["at"] = list(at)
    return e


def rebuild(layout: Layout):
    """Return (groups, errors, warnings).

    groups: list of {"pins": set[(dev, pin)], "labels": set[str], "wires": set[str]}
    """
    errors: list[dict] = []
    warnings: list[dict] = []
    dsu = _DSU()

    good_wires = []
    for w in layout.wires:
        if w.a == w.b:
            errors.append(_err("zero_length_wire", w.a, wire=w.id, message=f"wire {w.id} has zero length"))
        else:
            good_wires.append(w)
            dsu.add(("w", w.id))

    pins_at: dict[Point, list] = defaultdict(list)
    for dev, d in layout.devices.items():
        for pin, at in d["pins"].items():
            dsu.add(("p", dev, pin))
            pins_at[at].append((dev, pin))
    labels_at: dict[Point, list[int]] = defaultdict(list)
    for i, lab in enumerate(layout.labels):
        dsu.add(("l", i))
        labels_at[lab.at].append(i)

    # overlapping collinear wires: report, and read them as one wire
    for i, u in enumerate(good_wires):
        for v in good_wires[i + 1:]:
            if _collinear_overlap(u, v):
                errors.append(_err("overlap_wire", wire=u.id, other=v.id,
                                   message=f"wires {u.id} and {v.id} overlap"))
                dsu.union(("w", u.id), ("w", v.id))

    candidates = set(pins_at) | set(labels_at) | set(layout.junctions)
    for w in good_wires:
        candidates.update((w.a, w.b))

    attached_labels: set[int] = set()
    used_junction: set[Point] = set()
    for p in sorted(candidates):
        arms = []  # (direction, node)
        for w in good_wires:
            if p == w.a:
                arms.append((_dir(w.a, w.b), ("w", w.id)))
            elif p == w.b:
                arms.append((_dir(w.b, w.a), ("w", w.id)))
            elif _on_segment(p, w):
                d = _dir(w.a, w.b)
                arms.append((d, ("w", w.id)))
                arms.append(((-d[0], -d[1]), ("w", w.id)))
        pins = [("p", dev, pin) for dev, pin in pins_at.get(p, [])]
        labels = [("l", i) for i in labels_at.get(p, [])]
        things = [n for _, n in arms] + pins
        degree = len(arms) + len(pins)

        if p in layout.junctions:
            if not things:
                errors.append(_err("floating_junction", p, message="junction dot not on any wire or pin"))
                continue
            used_junction.add(p)
            if degree <= 2:
                warnings.append(_err("redundant_junction", p, message="junction dot where only two arms meet"))
            for n in things[1:] + labels:
                dsu.union(things[0], n)
            attached_labels.update(i for _, i in labels)
            continue

        if degree == 0:
            continue  # label only: reported as floating below
        if degree <= 2:
            for n in things[1:] + labels:
                dsu.union(things[0], n)
            attached_labels.update(i for _, i in labels)
            if degree == 1 and not pins and not labels:
                warnings.append(_err("dangling_wire_end", p, wire=arms[0][1][1],
                                     message=f"wire {arms[0][1][1]} ends on nothing"))
            continue
        # No dot and 3+ arms: a wire passing straight through stays one wire whether or not it is
        # split there (item 2: splitting a straight wire changes nothing), so opposite arms are
        # joined; the other arms (the branch of a T, a pin) are not.
        by_dir: dict = {}
        for d, n in arms:
            by_dir.setdefault(d, []).append(n)
        for d, ns in by_dir.items():
            for n in ns[1:]:
                dsu.union(ns[0], n)
            opp = by_dir.get((-d[0], -d[1]))
            if opp:
                dsu.union(ns[0], opp[0])
        if degree == 3:
            errors.append(_err("ambiguous_t", p, message="three arms meet without a junction dot"))
            continue
        straight = degree == 4 and not pins and _two_straight_pairs([d for d, _ in arms])
        if straight:
            by_dir = {d: n for d, n in arms}
            for d, n in arms:
                dsu.union(n, by_dir[(-d[0], -d[1])])
            if labels:
                errors.append(_err("label_at_crossing", p, message="label anchored on a wire crossing"))
            continue
        if pins:
            errors.append(_err("pin_at_crossing", p, pins=[list(x[1:]) for x in pins],
                               message="pin anchored where wires cross without a dot"))
        else:
            errors.append(_err("ambiguous_point", p, message=f"{degree} arms meet without a junction dot"))

    for i, lab in enumerate(layout.labels):
        if i not in attached_labels and not any(e.get("at") == list(lab.at) for e in errors):
            errors.append(_err("floating_label", lab.at, label=lab.text,
                               message=f"label {lab.text!r} is not on a wire or pin"))

    # same label text = same net (flattened sheet: one scope)
    first_by_text: dict[str, int] = {}
    for i, lab in enumerate(layout.labels):
        if i in attached_labels:
            if lab.text in first_by_text:
                dsu.union(("l", first_by_text[lab.text]), ("l", i))
            else:
                first_by_text[lab.text] = i

    comps: dict = defaultdict(lambda: {"pins": set(), "labels": set(), "wires": set()})
    for node in list(dsu.parent):
        g = comps[dsu.find(node)]
        if node[0] == "p":
            g["pins"].add((node[1], node[2]))
        elif node[0] == "w":
            g["wires"].add(node[1])
        elif node[1] in attached_labels:
            g["labels"].add(layout.labels[node[1]].text)
    groups = []
    for g in comps.values():
        if not g["pins"] and not g["labels"] and not g["wires"]:
            continue
        if not g["pins"] and g["wires"] and not g["labels"]:
            errors.append(_err("floating_wire", wires=sorted(g["wires"]),
                               message=f"wires {sorted(g['wires'])} touch no pin or label"))
        groups.append(g)
    return groups, errors, warnings


def _two_straight_pairs(dirs) -> bool:
    if len(dirs) != 4 or len(set(dirs)) != 4:
        return False
    return all((-d[0], -d[1]) in dirs for d in dirs)


def plain_crossings(layout: Layout) -> dict:
    """Undotted plain crossings: points where exactly 4 straight wire arms meet (two straight lines,
    split there or not, including two wires crossing in their middles), with no dot and no pin.
    point -> (ids of the horizontal line's wires, ids of the vertical line's wires)."""
    wires = [w for w in layout.wires if w.a != w.b]
    pins = {at for d in layout.devices.values() for at in d["pins"].values()}
    horiz = [w for w in wires if w.a[1] == w.b[1]]
    vert = [w for w in wires if w.a[0] == w.b[0]]
    points = {p for w in wires for p in (w.a, w.b)}
    for h in horiz:
        for v in vert:
            x, y = v.a[0], h.a[1]
            if min(h.a[0], h.b[0]) <= x <= max(h.a[0], h.b[0]) and min(v.a[1], v.b[1]) <= y <= max(v.a[1], v.b[1]):
                points.add((x, y))
    out = {}
    for p in sorted(points - set(layout.junctions) - pins):
        arms = []
        for w in wires:
            if p == w.a:
                arms.append((_dir(w.a, w.b), w.id))
            elif p == w.b:
                arms.append((_dir(w.b, w.a), w.id))
            elif _on_segment(p, w):
                d = _dir(w.a, w.b)
                arms += [(d, w.id), ((-d[0], -d[1]), w.id)]
        if len(arms) == 4 and {d for d, _ in arms} == {(1, 0), (-1, 0), (0, 1), (0, -1)}:
            out[p] = ({i for d, i in arms if d[1] == 0}, {i for d, i in arms if d[0] == 0})
    return out

