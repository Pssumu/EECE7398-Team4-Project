"""
Code-only L1 agent: the baseline the model agent is compared with (as RuleRefiner is for L2).

It works in passes. The first iteration of a pass calls stage 3's column ordering (REORDER,
agents/place/order.py) on every scope of the drawing: barycentric sweeps, and each exchange of two
neighbouring columns (the deterministic method first, as Alessio asked on 2026-12-02). Then each
iteration takes the most severe recommendation not yet tried in this pass and lists small local
edits around what is involved (at most `per_problem`); the L1 gate keeps the best one that helps. When every recommendation has been tried, a new pass starts if the layout
changed during this one; otherwise it has nothing more to propose and the loop stops. It sees the
current layout only, never a reference drawing.

What is involved: the devices named, the devices with a pin on a named net (not supply or ground),
the ports of the named nets, and the stages those devices are in. Candidates, in this order:
  ports      moved by 2 or 4 units in each direction
  devices    moved by 1 or 2 units in each direction
  pairs      a device of a matched pair with its partner: mirrored sideways, or together up or down
             (the pair stays symmetric, on one row)
  stages     a whole stage with the ports only it uses, moved up or down by 1 or 2 units, or
             sideways by 2 or 4 units (the stage keeps its own arrangement)
  flips      a device turned left-right
plus, for an overlap, moving either device clear of the other, for a name in the way, its owner
nudged by one or two units, and for a long wire, the net's port brought next to its nearest pin.
"""
from __future__ import annotations

import json

from agents.dsl.geometry import channel_x
from agents.ir import SYMBOLS, Layout, Netlist, Structure, bbox, pin_position
from agents.l1.loop import L1View
from agents.place.order import scopes
from agents.rubric.structure_lite import rails

STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2))
PORT_STEPS = ((0, 2), (0, -2), (2, 0), (-2, 0), (0, 4), (0, -4), (4, 0), (-4, 0))
STAGE_STEPS = ((0, 1), (0, -1), (0, 2), (0, -2), (2, 0), (-2, 0), (4, 0), (-4, 0))
MAX_SWAPS = 8          # neighbouring-column exchanges tried per scope


class RuleL1Agent:
    def __init__(self, per_problem: int = 60) -> None:
        self.per_problem = per_problem
        self._pass_start, self._tried = None, set()

    def propose(self, n: Netlist, layout: Layout, s: Structure | None, view: L1View) -> list[list[dict]]:
        key = json.dumps([[p.device, p.x, p.y, p.rotation, str(p.mirror)] for p in layout.placements] +
                         [[q.net, q.x, q.y] for q in layout.ports] + [[r.net, r.y] for r in layout.rails])
        self.n, self.layout, self.s = n, layout, s
        self.pl = {p.device: p for p in layout.placements}
        self.dev = {d.id: d for d in n.devices}
        self.partner = {}
        for g in (s.symmetry if s else []):
            for a, b in g.pairs:
                if a in self.pl and b in self.pl:
                    self.partner[a], self.partner[b] = b, a
        self.stage_of = {i: st.id for st in (s.stages if s else []) for i in st.devices if i in self.pl}
        if self._pass_start is None:
            self._pass_start = key
        batch = self._next(view)
        if batch or key == self._pass_start:
            return batch
        self._pass_start, self._tried = key, set()          # the layout changed in this pass: another pass
        return self._next(view)

    def _next(self, view: L1View) -> list[list[dict]]:
        if "reorder" not in self._tried:                  # stage 3's ordering, once per pass
            self._tried.add("reorder")
            out = []
            for scope, k in scopes(self.n, self.layout, self.s):
                out.append([{"op": "REORDER", "scope": scope}])
                out += [[{"op": "REORDER", "scope": scope, "swap": i}] for i in range(min(k - 1, MAX_SWAPS))]
            if out:
                return out[:self.per_problem]
        for c in view.recommendations:
            ident = (c.rule, tuple(c.targets))
            if ident in self._tried:
                continue
            self._tried.add(ident)
            out, seen = [], set()
            for batch in getattr(self, f"_{c.rule.split('.', 1)[1]}")(c.targets):
                k = json.dumps(batch, sort_keys=True)
                if k not in seen:
                    seen.add(k)
                    out.append(batch)
            if out:
                return out[:self.per_problem]
        return []

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _move(items, dx: int, dy: int) -> list[dict]:
        return [{"op": "MOVE", "items": list(items) if not isinstance(items, str) else [items], "dx": dx, "dy": dy}]

    def _on_net(self, net: str) -> list[str]:
        supply, ground = rails(self.n)
        if net in supply | ground:
            return []
        return [d.id for d in self.n.devices if d.id in self.pl and net in d.pins.values()]

    def _port_moves(self, net: str) -> list[list[dict]]:
        if not any(p.net == net for p in self.layout.ports):
            return []
        return [self._move(f"port:{net}", dx, dy) for dx, dy in PORT_STEPS]

    def _device_moves(self, d: str) -> list[list[dict]]:
        return [self._move(d, dx, dy) for dx, dy in STEPS]

    def _pair_moves(self, d: str) -> list[list[dict]]:
        if d not in self.partner:
            return []
        p = self.partner[d]
        sign = 1 if channel_x(self.pl[d], self.dev[d].type) >= channel_x(self.pl[p], self.dev[p].type) else -1
        out = [[{"op": "MOVE", "items": [d], "dx": sign * k, "dy": 0},
                {"op": "MOVE", "items": [p], "dx": -sign * k, "dy": 0}] for k in (1, -1, 2, -2)]
        return out + [self._move([d, p], 0, dy) for dy in (1, -1, 2, -2)]

    def _stage_moves(self, sid: str) -> list[list[dict]]:
        members = [i for i, k in self.stage_of.items() if k == sid]
        if len(members) == len(self.pl):
            return []                                        # the whole drawing: nothing changes
        own = set(members)
        ports = [f"port:{p.net}" for p in self.layout.ports
                 if all(d.id in own for d in self.n.devices if p.net in d.pins.values())]
        return [self._move(members + ports, dx, dy) for dx, dy in STAGE_STEPS]

    def _flip(self, d: str) -> list[list[dict]]:
        flip = {"op": "FLIP", "device": d, "direction": "horizontal"}
        # turned in place its channel line moves 2 units; with a move back it stays on its column
        return [[flip]] + [[flip, {"op": "MOVE", "items": [d], "dx": dx, "dy": 0}] for dx in (2, -2)]

    def _around(self, devices: list[str], nets: list[str]) -> list[list[dict]]:
        devs = list(dict.fromkeys(devices + [d for net in nets for d in self._on_net(net)]))
        devs = [d for d in devs if d in self.pl]
        out = [b for net in nets for b in self._port_moves(net)]
        out += [b for d in devs for b in self._device_moves(d)]
        out += [b for d in devs for b in self._pair_moves(d)]
        out += [b for sid in dict.fromkeys(self.stage_of[d] for d in devs if d in self.stage_of)
                for b in self._stage_moves(sid)]
        out += [b for d in devs for b in self._flip(d)]
        return out

    # ---------------------------------------------------------------- per kind
    def _overlap(self, t):
        a, b = t[:2]
        ba, bb = (bbox(self.pl[i], self.dev[i].type) for i in (a, b))
        right, left = ba[2] - bb[0] + 1, bb[2] - ba[0] + 1
        down, up = ba[3] - bb[1] + 1, bb[3] - ba[1] + 1
        clear = [self._move(b, right, 0), self._move(b, -left, 0), self._move(a, -right, 0), self._move(a, left, 0),
                 self._move(b, 0, down), self._move(b, 0, -up)]
        return clear + self._around([a, b], [])

    def _through(self, t):
        d, net = t[:2]
        return self._around([d], [net])

    def _crossing(self, t):
        return self._around([], list(t[:2]))

    _contact = _crossing

    def _label(self, t):
        net = t[0]
        out = []
        for kind, items in (("port", self.layout.ports), ("label", self.layout.labels)):
            if any(x.net == net for x in items):
                out += [self._move(f"{kind}:{net}", dx, dy) for dx, dy in STEPS]
        return out

    def _text(self, t):
        owner = t[0]
        if owner in self.pl:
            return self._device_moves(owner)
        out = []
        for kind, items in (("port", self.layout.ports), ("label", self.layout.labels), ("rail", self.layout.rails)):
            if any(x.net == owner for x in items):
                steps = ((0, 1), (0, -1), (0, 2), (0, -2)) if kind == "rail" else STEPS
                out += [self._move(f"{kind}:{owner}", dx, dy) for dx, dy in steps]
        return out

    def _long(self, t):
        net = t[0]
        ports = [p for p in self.layout.ports if p.net == net]
        pins = [pin_position(self.pl[d.id], d.type, pin) for d in self.n.devices if d.id in self.pl
                for pin, m in d.pins.items() if m == net and pin in SYMBOLS[d.type].pins]
        out = []
        for p in ports[:1]:
            if pins:
                x, y = min(pins, key=lambda q: abs(q[0] - p.x) + abs(q[1] - p.y))
                for dx in (3, -3):
                    if (x + dx - p.x, y - p.y) != (0, 0):
                        out.append(self._move(f"port:{net}", x + dx - p.x, y - p.y))
        return out + self._around([], [net])

    def _jog(self, t):
        """Line up the two parts a jogging wire joins: one of them (alone, with its row or column, and
        with the rail its row ends on) moves by the small offset between their pins."""
        net, da, db = t[:3]
        out = []
        for mover, fixed in ((db, da), (da, db)):
            if mover not in self.pl or fixed not in self.pl:
                continue
            pm = [pin_position(self.pl[mover], self.dev[mover].type, pin) for pin, m in self.dev[mover].pins.items()
                  if m == net and pin in SYMBOLS[self.dev[mover].type].pins]
            pf = [pin_position(self.pl[fixed], self.dev[fixed].type, pin) for pin, m in self.dev[fixed].pins.items()
                  if m == net and pin in SYMBOLS[self.dev[fixed].type].pins]
            if not pm or not pf:
                continue
            (xm, ym), (xf, yf) = min(((a, b) for a in pm for b in pf),
                                     key=lambda ab: min(abs(ab[0][0] - ab[1][0]), abs(ab[0][1] - ab[1][1])))
            dx, dy = xf - xm, yf - ym
            if abs(dx) <= abs(dy):
                shift, mates = (dx, 0), [i for i, q in self.pl.items()
                                         if channel_x(q, self.dev[i].type) == channel_x(self.pl[mover], self.dev[mover].type)]
            else:
                shift, mates = (0, dy), [i for i, q in self.pl.items() if q.y == self.pl[mover].y]
            if shift == (0, 0):
                continue
            out.append(self._move(mover, *shift))
            if len(mates) > 1:
                out.append(self._move(mates, *shift))
            supply, ground = rails(self.n)
            on = {m for i in mates for m in self.dev[i].pins.values()} & (supply | ground)
            rails_ = [f"rail:{r.net}" for r in self.layout.rails if r.net in on]
            if rails_ and shift[1]:
                out.append(self._move(mates + rails_, *shift))
        return out

    # ---------------------------------------------------------------- stage 4's heuristics (evaluate.py)
    def _congestion(self, t):
        """A crowded tile: move the parts next to it, or the ports of the nets through it."""
        devs = [i for i in t if i in self.pl]
        nets = [i for i in t if i not in self.pl]
        return self._around(devs, nets)

    def _detour(self, t):
        """A net that takes a long way round: as for a long wire (its port next to its pins)."""
        return self._long(t)

    def _symmetry(self, t):
        """A matched pair off its row or off its group's axis: the pair moved together onto the axis,
        or its halves mirrored (as in _pair_moves)."""
        a, b = t[:2]
        out = []
        if a in self.pl and b in self.pl and self.s is not None:
            grp = next((g for g in self.s.symmetry if (a, b) in [tuple(p) for p in g.pairs]
                        or (b, a) in [tuple(p) for p in g.pairs]), None)
            if grp is not None:
                p0 = next(p for p in grp.pairs if p[0] in self.pl and p[1] in self.pl)
                cx = lambda i: channel_x(self.pl[i], self.dev[i].type)  # noqa: E731
                shift = round((cx(p0[0]) + cx(p0[1])) / 2 - (cx(a) + cx(b)) / 2)
                if shift:
                    out.append(self._move([a, b], shift, 0))
        return out + self._pair_moves(a) + self._around([a, b], [])

    def _grouping(self, t):
        """A device inside another stage's region, or two stages overlapping: the device or its
        stage moved out."""
        out = self._device_moves(t[0]) if t[0] in self.pl else []
        for sid in dict.fromkeys(self.stage_of[d] for d in t if d in self.stage_of):
            out += self._stage_moves(sid)
        return out

    # ---------------------------------------------------------------- stage 6's shorts (loop.short_recs)
    def _short(self, t):
        """A wire over another net's pin, or two nets touching: the part the verifier names moved on
        its own, with its whole row (up or down, with the rails the row sits on) or its whole column
        (sideways), so the grid is kept; then the usual moves around the devices and nets."""
        devs = [i for i in t if i in self.pl]
        nets = [i for i in t if i not in self.pl]
        supply, ground = rails(self.n)
        out = []
        for d in devs:
            out += self._device_moves(d)
            row = [i for i, q in self.pl.items() if q.y == self.pl[d].y]
            col = [i for i, q in self.pl.items()
                   if channel_x(q, self.dev[i].type) == channel_x(self.pl[d], self.dev[d].type)]
            if len(row) > 1:
                on = {m for i in row for m in self.dev[i].pins.values()} & (supply | ground)
                rails_ = [f"rail:{r.net}" for r in self.layout.rails if r.net in on]
                for dy in (1, -1, 2, -2):
                    out.append(self._move(row, 0, dy))
                    if rails_:
                        out.append(self._move(row + rails_, 0, dy))
            if len(col) > 1:
                out += [self._move(col, dx, 0) for dx in (1, -1, 2, -2)]
        return out + self._around(devs, nets)
