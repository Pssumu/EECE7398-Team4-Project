"""
Grid maze router (Lee's algorithm, searched with A*), proposal stage 4: Manhattan paths on the
integer grid that never run through a symbol, along another net's wire, or over another net's pin,
port, name tag, wire end or bend. A crossing costs, a bend costs, length costs a little; wires leave
a pin outward (a symbol's outline is no corridor). MockEnv(router="maze") uses it for a connection
only when neither L shape is clean, so most connections stay as before and routing stays fast.

    grid = Grid(boxes, bounds)
    grid.add_path(net, points); grid.add_mark(net, point)
    path = grid.search(net, start, goals)       # corner points, or None when there is no way
"""
from __future__ import annotations

import heapq
from collections import defaultdict

W_LEN, W_BEND, W_CROSS = 0.1, 0.4, 1.0
WINDOW = 8           # first search this far around the two ends
MAX_POPS = (3000, 1500)   # steps a search may take in its window, then on the whole grid; beyond
                          # that it gives up and the router falls back to its detours
STEP = {0: (1, 0), 1: (-1, 0), 2: (0, 1), 3: (0, -1)}         # east, west, south, north (y grows down)
HORIZONTAL = (0, 1)


class Grid:
    def __init__(self, boxes, bounds: tuple[int, int, int, int]):
        self.x0, self.y0, self.x1, self.y1 = bounds
        self.blocked: set[tuple[int, int]] = set()             # symbols, outline included
        self.pins: set[tuple[int, int]] = set()
        for x0, y0, x1, y1 in boxes:
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    self.blocked.add((x, y))
        self.h = defaultdict(set)                                # cell -> nets running horizontally through it
        self.v = defaultdict(set)
        self.node = defaultdict(set)                             # cell -> nets with a pin, tag, end or bend there

    def add_mark(self, net: str, p) -> None:
        self.node[p].add(net)
        self.pins.add(p)

    def add_path(self, net: str, pts) -> None:
        pts = [tuple(p) for p in pts]
        for a, b in zip(pts, pts[1:]):
            if a == b:
                continue
            occ = self.h if a[1] == b[1] else self.v
            (ax, ay), (bx, by) = a, b
            for x in range(min(ax, bx), max(ax, bx) + 1):
                for y in range(min(ay, by), max(ay, by) + 1):
                    occ[(x, y)].add(net)
        for p in (pts[0], pts[-1], *pts[1:-1]):
            self.node[p].add(net)

    def _free(self, cell, net, ends, win) -> bool:
        if cell in ends:
            return True
        if not (win[0] <= cell[0] <= win[2] and win[1] <= cell[1] <= win[3]):
            return False
        if cell in self.blocked:
            return False
        return not (self.node.get(cell, set()) - {net})

    def search(self, net: str, start, goals) -> list[tuple[int, int]] | None:
        """Cheapest path from start to any goal cell, or None. Searched first in a window around the
        two ends (WINDOW units beyond them, the nearest goals only), then on the whole grid."""
        goals = {tuple(g) for g in goals}
        start = tuple(start)
        if not goals:
            return None
        full = (self.x0, self.y0, self.x1, self.y1)

        def exits(cell):                      # a pin left with no free neighbour cannot be reached
            return any(self._free((cell[0] + dx, cell[1] + dy), net, set(), full) for dx, dy in STEP.values())
        if not exits(start):
            return None
        goals = {g for g in goals if exits(g) or len(goals) > 4}
        if not goals:
            return None
        sx, sy = start
        near = {g for g in goals if abs(g[0] - sx) <= WINDOW} or goals
        xs, ys = [sx] + [g[0] for g in near], [sy] + [g[1] for g in near]
        win = (max(self.x0, min(xs) - WINDOW), max(self.y0, min(ys) - WINDOW),
               min(self.x1, max(xs) + WINDOW), min(self.y1, max(ys) + WINDOW))
        path = self._search(net, start, near, win, MAX_POPS[0])
        if path is None and (win != full or near != goals):
            path = self._search(net, start, goals, full, MAX_POPS[1])
        return path

    def _search(self, net, start, goals, win, cap) -> list[tuple[int, int]] | None:
        gl = sorted(goals)
        gx0, gx1 = min(g[0] for g in gl), max(g[0] for g in gl)
        gy0, gy1 = min(g[1] for g in gl), max(g[1] for g in gl)

        def h(x, y):                  # distance to the goals' bounding box, and a bend if off both lines
            dx, dy = max(gx0 - x, 0, x - gx1), max(gy0 - y, 0, y - gy1)
            return W_LEN * (dx + dy) + (W_BEND if dx and dy else 0.0)

        ends = goals | {start}
        best = {(start, 4): 0.0}
        heap = [(h(*start), 0.0, start, 4)]
        prev = {}
        pops = 0
        while heap:
            pops += 1
            if pops > cap:
                return None                                      # give up: the caller has a fallback
            f, g, cell, d = heapq.heappop(heap)
            if g > best.get((cell, d), float("inf")) + 1e-12:
                continue
            if cell in goals:
                return self._corners(start, cell, d, prev)
            for nd, (dx, dy) in STEP.items():
                if d != 4 and nd == {0: 1, 1: 0, 2: 3, 3: 2}[d]:
                    continue                                     # no going back
                nxt = (cell[0] + dx, cell[1] + dy)
                if not self._free(nxt, net, ends, win):
                    continue
                along, across = (self.h, self.v) if nd in HORIZONTAL else (self.v, self.h)
                if along.get(nxt, set()) - {net} and nxt not in goals:
                    continue                                     # would run on another net's wire
                cost = W_LEN
                if d != 4 and nd != d:
                    # a bend sits on this cell: it must not lie on another net's wire
                    if (self.h.get(cell, set()) | self.v.get(cell, set())) - {net}:
                        continue
                    cost += W_BEND
                if across.get(nxt, set()) - {net}:
                    cost += W_CROSS
                ng = g + cost
                if ng < best.get((nxt, nd), float("inf")) - 1e-12:
                    best[(nxt, nd)] = ng
                    prev[(nxt, nd)] = (cell, d)
                    heapq.heappush(heap, (ng + h(*nxt), ng, nxt, nd))
        return None

    @staticmethod
    def _corners(start, cell, d, prev) -> list[tuple[int, int]]:
        cells = [cell]
        state = (cell, d)
        while state in prev:
            state = prev[state]
            cells.append(state[0])
        cells.reverse()
        out = [cells[0]]
        for a, b, c in zip(cells, cells[1:], cells[2:]):
            if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                out.append(b)
        if cells[-1] != out[-1]:
            out.append(cells[-1])
        return out
