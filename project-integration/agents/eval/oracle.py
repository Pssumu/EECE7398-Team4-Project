"""
Oracle repairs: given an original layout and a copy broken by agents/eval/perturb.py, write the edits
(as the JSON a model would send) that undo the break. Used to show that the edit language can
express every repair the rubric asks for, and later (plan step 6) as the upper bound for recovery.

    oracle_edits("R2", netlist, original, broken, structure) -> [{"op": "FLIP", ...}]
"""
from __future__ import annotations

from agents.ir import BlockKind, Layout, Netlist, Structure
from agents.rubric.checks import _Geo, row_groups, series_edges
from agents.rubric.structure_lite import rails


def _changed(a: Layout, b: Layout):
    pa, pb = {p.device: p for p in a.placements}, {p.device: p for p in b.placements}
    return [(pa[i], pb[i]) for i in pa if i in pb and pa[i] != pb[i]]


def oracle_edits(rule: str, n: Netlist, original: Layout, broken: Layout, s: Structure) -> list[dict]:
    changed = _changed(original, broken)
    if rule == "R1":
        supply, ground = rails(n)
        edits = []
        for kind, items_o, items_b in (("label", original.labels, broken.labels), ("port", original.ports, broken.ports),
                                       ("rail", original.rails, broken.rails)):
            for net in sorted({x.net for x in items_o if x.net in supply | ground}):
                ys_o = [x.y for x in items_o if x.net == net]
                ys_b = [x.y for x in items_b if x.net == net]
                target = min(ys_o) if net in supply else max(ys_o)
                if ys_b and ys_b[0] != target:
                    edits.append({"op": "MOVE", "items": [f"{kind}:{net}"], "dx": 0, "dy": target - ys_b[0]})
        return edits
    if rule == "R2":
        return [{"op": "FLIP", "device": b.device, "direction": "vertical"} for _, b in changed]
    if rule == "R4":
        diff = [bl.devices for bl in s.blocks if bl.kind is BlockKind.DIFF_PAIR]
        moved = {b.device for _, b in changed}
        for pair in diff:
            if moved & set(pair):     # the break mirrored one device in place: flip it back (exact inverse;
                # MIRROR would keep its shifted channel line and move the pair's axis, ag-640)
                return [{"op": "FLIP", "device": d, "direction": "horizontal"} for d in sorted(moved & set(pair))]
        return [{"op": "MOVE", "items": [b.device], "dx": a.x - b.x, "dy": a.y - b.y} for a, b in changed]
    if rule == "R5":
        return [{"op": "ORDER_STAGES", "order": [st.id for st in sorted(s.stages, key=lambda st: st.order)]}]
    if rule == "R6":
        moved = {b.device for _, b in changed}
        for net, a, pa, b, pb in series_edges(n):
            if b in moved:
                return [{"op": "ALIGN", "devices": [a, b], "axis": "column", "ref": a}]
            if a in moved:
                return [{"op": "ALIGN", "devices": [b, a], "axis": "column", "ref": b}]
        return []
    if rule == "R7":
        g = _Geo(n, original)
        core = [i for st in s.stages for i in st.devices if i in g.pl]
        aux = [i for i in s.bias_devices if i in g.pl]
        left = sum(g.channel_x(i) < min(map(g.channel_x, core)) for i in aux)
        return [{"op": "PLACE_BIAS", "side": "left" if left * 2 >= len(aux) else "right"}]
    if rule == "R9":
        gone = sorted({lb.net for lb in original.labels} - {lb.net for lb in broken.labels})
        return [{"op": "NAME", "net": net} for net in gone]
    if rule == "R11":
        moved = {b.device for _, b in changed}
        for grp in row_groups(n, s):
            if moved & set(grp):
                ref = next(i for i in grp if i not in moved)
                return [{"op": "ALIGN", "devices": [ref, *[i for i in grp if i != ref]], "axis": "row", "ref": ref}]
        return []
    if rule in ("SYM", "GRP"):                 # the moved device back where it was
        return [{"op": "MOVE", "items": [b.device], "dx": a.x - b.x, "dy": a.y - b.y} for a, b in changed]
    if rule == "R14":
        style_o = {p.net: p.style for p in original.ports}
        return [{"op": "SET_PORT_STYLE", "net": p.net, "style": style_o[p.net].value}
                for p in broken.ports if style_o.get(p.net) and p.style != style_o[p.net]][:1]
    if rule == "R15":
        return [{"op": "SHOW_BODY", "device": b.device, "show": a.show_body} for a, b in changed
                if a.show_body != b.show_body]
    return []


REPAIRABLE = ("R1", "R2", "R4", "R5", "R6", "R7", "R9", "R11", "R14", "R15", "SYM", "GRP")
# Not repairable by local edits, by design: R3 (the whole drawing mirrored), R12 (wires belong to the
# router), R13 (the whole drawing spread out).
