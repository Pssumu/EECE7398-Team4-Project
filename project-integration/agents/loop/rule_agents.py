"""
Rule-based critic and refiner: the loop's agents before the language models of plan step 5, and the
code-only search baseline (B3) afterwards.

RuleCritic   every structural fault (SYM, GRP: symmetry and grouping, part of correctness) and
             every rubric code-check violation becomes a Critique (rule, devices/nets, message).
             Structural faults come first; rubric ones follow, ranked by rule weight x how far
             the rule is from perfect.
RuleRefiner  turns one critique into candidate edit batches (the JSON a model would send), computed
             from the current layout only - no knowledge of an "original". The gate picks among them.
             R3 (whole drawing mirrored), R12 (wiring) and R13 (whole-drawing spacing) get no local
             edits: the vision critic and the router handle those.
"""
from __future__ import annotations

from agents.dsl import EditError, apply_one
from agents.dsl.geometry import channel_x
from agents.ir import BlockKind, DeviceType, Layout, NetRole, Netlist, Structure, bbox, pin_position
from agents.loop.interfaces import Critique
from agents.rubric.checks import _Geo, port_roles
from agents.rubric.l2_rules import L2_PORT_STYLE, l2_score_all, load_l2_rules
from agents.rubric.structural import check_all as structural_checks
from agents.rubric.structural import stage_regions
from agents.rubric.structure_lite import MOS, body_shown, rails


class RuleCritic:
    def __init__(self) -> None:
        self.rules = load_l2_rules()           # L2 rules: rubric.yaml + agents/rubric/l2_rules.yaml
        self.weights = {r["id"]: float(r.get("weight", 1.0)) for r in self.rules}

    def critique(self, n: Netlist, layout: Layout, s: Structure | None) -> list[Critique]:
        results, _ = l2_score_all(n, layout, s, self.rules)
        out = []
        for cid, r in structural_checks(n, layout, s).items():   # correctness before style
            out += [Critique(cid, list(t), msg, 2.0 + (1 - (r.score or 0))) for t, msg in r.violations]
        k = len(out)                                             # structural critiques come first in out
        for cid, r in results.items():
            if r.score is None or r.score >= 1:
                continue
            sev = self.weights.get(cid, 1.0) * (1 - r.score)
            out += [Critique(cid, list(t), msg, sev) for t, msg in r.violations]
        from agents.rubric.l2_auto_rules import auto_rules_enabled
        if auto_rules_enabled():     # learned-rule experiment (docs/L2_AUTO_RULES.md): SYM/GRP always first
            return sorted(out[:k], key=lambda c: -c.severity) + sorted(out[k:], key=lambda c: -c.severity)
        return sorted(out, key=lambda c: -c.severity)


class RuleRefiner:
    def propose(self, c: Critique, n: Netlist, layout: Layout, s: Structure | None) -> list[list[dict]]:
        from agents.rubric.l2_auto_rules import auto_propose, is_auto_id, load_auto_rules
        if is_auto_id(c.rule):           # a learned rule (experiment only; baseline ids are never A<n>)
            rule = next((r for r in load_auto_rules() if r["id"] == c.rule), None)
            return auto_propose(rule, c, n, layout, s) if rule else []
        fn = getattr(self, f"_{c.rule.lower()}", None)
        return fn(c, n, layout, s) if fn else []

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _pl(layout, i):
        return next(p for p in layout.placements if p.device == i)

    @staticmethod
    def _cx(n, layout, i):
        return channel_x(RuleRefiner._pl(layout, i), n.device(i).type)

    # ---------------------------------------------------------------- per rule
    def _r1(self, c, n, layout, s):
        """Supply symbols above the parts, ground symbols below. All misplaced supply and ground
        nets in one batch first: fixing one alone can land it on the other (a swapped pair)."""
        supply, ground = rails(n)
        types = {d.id: d.type for d in n.devices}
        boxes = [bbox(p, types[p.device]) for p in layout.placements if p.device in types]
        top, bottom = min(b[1] for b in boxes), max(b[3] for b in boxes)

        def moves(net):
            edits = []
            for kind, items in (("label", layout.labels), ("port", layout.ports), ("rail", layout.rails)):
                ys = [x.y for x in items if x.net == net]
                if not ys:
                    continue
                dy = (top - 2 - max(ys)) if net in supply else (bottom + 2 - min(ys))
                if (net in supply and max(ys) > top) or (net in ground and dy > 0):
                    edits.append({"op": "MOVE", "items": [f"{kind}:{net}"], "dx": 0, "dy": dy})
            return edits
        together = [e for net in sorted(supply | ground) for e in moves(net)]
        alone = moves(c.targets[0])
        return [b for b in (together, alone) if b and (b is together or b != together)]

    def _r5_move_back(self, n, layout, s):
        """Move each stage that sits right of (or inside) the next one back to its left."""
        stages = [[i for i in st.devices if any(p.device == i for p in layout.placements)]
                  for st in sorted(s.stages, key=lambda st: st.order)]
        types = {d.id: d.type for d in n.devices}
        ext = lambda ids: (min(bbox(self._pl(layout, i), types[i])[0] for i in ids),
                           max(bbox(self._pl(layout, i), types[i])[2] for i in ids))
        for k in range(len(stages) - 1):
            if stages[k] and stages[k + 1]:
                (a0, a1), (b0, _) = ext(stages[k]), ext(stages[k + 1])
                if a1 + 2 > b0:
                    return [{"op": "MOVE", "items": stages[k], "dx": b0 - 4 - a1, "dy": 0}]
        return []

    def _r2(self, c, n, layout, s):
        if len(c.targets) == 1:
            d = c.targets[0]
            cands = [{"op": "FLIP", "device": d, "direction": "vertical"},
                     {"op": "ROTATE", "device": d, "degrees": 90}, {"op": "ROTATE", "device": d, "degrees": 270},
                     {"op": "ROTATE", "device": d, "degrees": 180}]
            good = []
            for e in cands:                    # keep the ones that leave the device upright
                try:
                    p = self._pl(apply_one(e, n, layout, s), d)
                except EditError:
                    continue
                t = n.device(d).type
                (dx, dy), (sx, sy) = pin_position(p, t, "D"), pin_position(p, t, "S")
                if dx == sx and ((sy > dy) if t is DeviceType.NMOS else (sy < dy)):
                    good.append([e])
            return good
        up, down = c.targets[:2]
        pu, pd = self._pl(layout, up), self._pl(layout, down)
        cands = []
        if n.device(up).type == n.device(down).type:
            cands.append([{"op": "SWAP", "a": up, "b": down}])
        cands.append([{"op": "MOVE", "items": [up], "dx": 0, "dy": pd.y - pu.y - 6}])
        cands.append([{"op": "MOVE", "items": [down], "dx": 0, "dy": pu.y - pd.y + 6}])
        return cands

    def _r4(self, c, n, layout, s):
        if "outward" in c.message:
            a, b = c.targets[:2]
            return [[{"op": "MIRROR", "a": a, "b": b, "gates": "outward"}]]
        grp = next((g for g in (s.symmetry if s else []) if any(set(p) <= set(c.targets) for p in g.pairs)
                    or set(c.targets) & set(g.on_axis)), None)
        if grp is None:
            return []
        a0, b0 = grp.pairs[0]
        axis = (self._cx(n, layout, a0) + self._cx(n, layout, b0)) / 2
        if "tail" in c.message:
            t = c.targets[0]
            pt = self._pl(layout, t)
            ya, yb = self._pl(layout, a0).y, self._pl(layout, b0).y
            dy = (min(0, min(ya, yb) - 6 - pt.y) if "above" in c.message
                  else max(0, max(ya, yb) + 6 - pt.y))
            return [[{"op": "MOVE", "items": [t], "dx": round(axis - self._cx(n, layout, t)), "dy": dy}]]
        a, b = c.targets[:2]
        mid = (self._cx(n, layout, a) + self._cx(n, layout, b)) / 2
        return [[{"op": "MOVE", "items": [a, b], "dx": round(axis - mid), "dy": 0}]]

    def _r5(self, c, n, layout, s):
        if not s or len(s.stages) < 2:
            return []
        back = self._r5_move_back(n, layout, s)
        repack = [{"op": "ORDER_STAGES", "order": [st.id for st in sorted(s.stages, key=lambda st: st.order)]}]
        return [b for b in (back, repack) if b]

    def _r6(self, c, n, layout, s):
        a, b = c.targets[:2]
        return [[{"op": "ALIGN", "devices": [a, b], "axis": "column", "ref": a}],
                [{"op": "ALIGN", "devices": [b, a], "axis": "column", "ref": b}],
                [{"op": "STACK", "devices": [a, b]}], [{"op": "STACK", "devices": [b, a]}]]

    def _r7(self, c, n, layout, s):
        side = "right" if "on the right" in c.message else "left"
        other = "left" if side == "right" else "right"
        return [[{"op": "PLACE_BIAS", "side": side}], [{"op": "PLACE_BIAS", "side": other}]]

    def _sym(self, c, n, layout, s):
        """Matched pair off its row / halves crossed / differential pair not mirrored."""
        a, b = c.targets[:2]
        if "crossed" in c.message:
            return [[{"op": "SWAP", "a": a, "b": b}]]
        if "mirror" in c.message:
            return [[{"op": "MIRROR", "a": a, "b": b, "gates": "outward"}],
                    [{"op": "MIRROR", "a": a, "b": b, "gates": "keep"}],
                    [{"op": "FLIP", "device": b, "direction": "horizontal"}]]
        return [[{"op": "ALIGN", "devices": [a, b], "axis": "row", "ref": a}],
                [{"op": "ALIGN", "devices": [b, a], "axis": "row", "ref": b}],
                [{"op": "MIRROR", "a": a, "b": b, "gates": "keep"}]]

    def _grp(self, c, n, layout, s):
        """A device inside another stage's region: move it out to the nearer side, or move the
        bias group / re-pack the stages."""
        i = c.targets[0]
        if "(auxiliary)" in c.message:
            return [[{"op": "PLACE_BIAS", "side": "left"}], [{"op": "PLACE_BIAS", "side": "right"}]]
        box = next((box for k, ids, box in stage_regions(n, layout, s) if set(ids) <= set(c.targets[1:])), None)
        cands = []
        if box:
            x = _Geo(n, layout).channel_x(i)
            out = sorted(((box[0] - 4 - x), (box[2] + 4 - x)), key=abs)
            cands += [[{"op": "MOVE", "items": [i], "dx": round(dx), "dy": 0}] for dx in out]
        back = self._r5_move_back(n, layout, s)
        repack = [{"op": "ORDER_STAGES", "order": [st.id for st in sorted(s.stages, key=lambda st: st.order)]}]
        return cands + [b for b in (back, repack) if b]

    def _r9(self, c, n, layout, s):
        return [[{"op": "NAME", "net": c.targets[0]}]]

    def _r11(self, c, n, layout, s):
        i, others = c.targets[0], c.targets[1:]
        if not others:
            return []
        return [[{"op": "ALIGN", "devices": [others[0], i], "axis": "row", "ref": others[0]}],
                [{"op": "ALIGN", "devices": [i, *others], "axis": "row", "ref": i}]]

    def _r14(self, c, n, layout, s):
        """The L2 target style of the port's role (L2_PORT_STYLE: the Razavi house style, clocks
        filled), the same map the L2 R14 check scores; no proposal for a role it does not list."""
        net = c.targets[0]
        want = L2_PORT_STYLE.get(port_roles(n, s).get(net))
        return [[{"op": "SET_PORT_STYLE", "net": net, "style": want.value}]] if want else []

    def _r15(self, c, n, layout, s):
        d = n.device(c.targets[0])
        if d.type not in MOS or "B" not in d.pins:
            return []
        supply, ground = rails(n)
        # rule B + M1, the same rule as the R15 check and acceptance (2026-12-06: the old test only
        # asked "on a rail?" and hid bodies the check wants drawn when there are several ground nets)
        return [[{"op": "SHOW_BODY", "device": d.id, "show": body_shown(d, supply, ground)}]]
