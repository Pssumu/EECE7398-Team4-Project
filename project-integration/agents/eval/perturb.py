"""
Break a layout in one known way (for validating the rubric checks, and later for the
break-and-recover experiment, plan step 6). Every function returns a NEW Layout, or None when the
circuit has nothing to break that way. Only positions and orientations change, never connectivity.

    BREAKS["R2"](netlist, layout, structure) -> layout with one MOS upside down

Controls that must NOT change scores: `translate` (move everything), `mirror_drawing` for the
mirror-invariant rules (R4, R6, R7, R9, R11, R14, R15) and the structural checks (SYM, GRP).
"""
from __future__ import annotations

import copy

from agents.ir import BlockKind, DeviceType, Layout, Mirror, Netlist, Rail, Side, Structure, Wire
from agents.rubric.checks import _Geo, row_groups, series_edges
from agents.rubric.structure_lite import CHANNEL, MOS, rails, switches

from agents.dsl.geometry import FLIP_H, FLIP_V  # noqa: E402  (orientation algebra, shared)
from agents.dsl.geometry import transform_orientation as _orient  # noqa: E402


def _transform_all(layout: Layout, fx, fy, screen=None) -> Layout:
    out = copy.deepcopy(layout)
    for p in out.placements:
        p.x, p.y = fx(p.x), fy(p.y)
        if screen:
            _orient(p, screen)
    for p in out.ports:
        p.x, p.y = fx(p.x), fy(p.y)
        if screen is FLIP_H:
            p.side = {Side.LEFT: Side.RIGHT, Side.RIGHT: Side.LEFT}.get(p.side, p.side)
    for lb in out.labels:
        lb.x, lb.y = fx(lb.x), fy(lb.y)
    out.rails = [Rail(r.net, fy(r.y), min(fx(r.x_min), fx(r.x_max)), max(fx(r.x_min), fx(r.x_max))) for r in out.rails]
    out.wires = [Wire(w.net, [(fx(x), fy(y)) for x, y in w.points]) for w in out.wires]
    return out


def translate(n, layout, s=None) -> Layout:
    return _transform_all(layout, lambda x: x + 5, lambda y: y + 3)


def mirror_drawing(n, layout, s=None) -> Layout:
    """Whole drawing reflected left-right (R3 should drop; R4, R6, R11 must not change)."""
    return _transform_all(layout, lambda x: -x, lambda y: y, FLIP_H)


def spread(n, layout, s=None) -> Layout:
    """Everything twice as far apart (R13)."""
    return _transform_all(layout, lambda x: 2 * x, lambda y: 2 * y)


def swap_supply_ground(n: Netlist, layout: Layout, s=None) -> Layout | None:
    """Supply symbols below the drawing, ground symbols above it (R1)."""
    supply, ground = rails(n)
    out = copy.deepcopy(layout)
    ys = [p.y for p in out.placements]
    if not ys:
        return None
    lo, hi = min(ys) - 4, max(ys) + 4
    hit = False
    for m in [*out.labels, *out.ports]:
        if m.net in supply or m.net in ground:
            m.y, hit = (hi if m.net in supply else lo), True
    out.rails = [Rail(r.net, hi if r.net in supply else lo if r.net in ground else r.y, r.x_min, r.x_max)
                 for r in out.rails]
    return out if hit or out.rails else None


def flip_one_mos(n: Netlist, layout: Layout, s=None) -> Layout | None:
    """One upright MOS turned upside down (R2)."""
    out = copy.deepcopy(layout)
    g = _Geo(n, out)
    sw = switches(n, s.net_roles if s else None)
    for d in sorted((d for d in n.devices if d.type in MOS and d.id in g.pl and d.id not in sw), key=lambda d: d.id):
        (dx, dy), (sx, sy) = g.pin(d.id, "D"), g.pin(d.id, "S")
        if dx == sx and ((sy > dy) if d.type is DeviceType.NMOS else (sy < dy)):
            _orient(g.pl[d.id], FLIP_V)
            return out
    return None


def break_symmetry(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """Differential pair: right device turned around (gates no longer outward); else tail off axis (R4)."""
    if s is None:
        return None
    out = copy.deepcopy(layout)
    g = _Geo(n, out)
    diff = [b.devices for b in s.blocks if b.kind is BlockKind.DIFF_PAIR and all(i in g.pl for i in b.devices)]
    if diff:
        right = max(diff[0], key=g.channel_x)
        _orient(g.pl[right], FLIP_H)
        return out
    tails = [t for grp in s.symmetry for t in grp.on_axis if t in g.pl]
    if tails:
        g.pl[tails[0]].x += 4
        return out
    return None


def swap_stages(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """First stage moved to the right of everything (R5)."""
    if s is None or len(s.stages) < 2:
        return None
    out = copy.deepcopy(layout)
    pl = {p.device: p for p in out.placements}
    first = [i for i in sorted(s.stages, key=lambda st: st.order)[0].devices if i in pl]
    xs = [p.x for p in out.placements]
    shift = max(xs) - min(xs) + 8
    for i in first:
        pl[i].x += shift
    return out if first else None


def shift_branch_device(n: Netlist, layout: Layout, s=None) -> Layout | None:
    """One device of a series branch moved 3 units sideways (R6)."""
    out = copy.deepcopy(layout)
    pl = {p.device: p for p in out.placements}
    for net, a, pa, b, pb in series_edges(n):
        if b in pl:
            pl[b].x += 3
            return out
    return None


def shift_row_device(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """One device of a shared-gate (bias line) row moved 3 units up (R11)."""
    out = copy.deepcopy(layout)
    pl = {p.device: p for p in out.placements}
    for grp in row_groups(n, s):
        grp = [i for i in grp if i in pl]
        if len(grp) >= 2:
            pl[grp[-1]].y -= 3
            return out
    return None


def add_four_way_join(n: Netlist, layout: Layout, s=None) -> Layout | None:
    """A stub wire added at a three-way junction, making it a four-way join (R12)."""
    from agents.rubric.checks import _on_segment
    by_net: dict[str, list] = {}
    for w in layout.wires:
        by_net.setdefault(w.net, []).extend(zip(w.points, w.points[1:]))
    for net, ss in sorted(by_net.items()):
        for p in sorted({q for a, b in ss for q in (a, b)}):
            deg = sum((a == p) + (b == p) + 2 * (a != p and b != p and _on_segment(p, a, b)) for a, b in ss)
            if deg == 3:
                out = copy.deepcopy(layout)
                out.wires.append(Wire(net, [p, (p[0], p[1] + 1)]))   # fourth wire end at p
                return out
    return None


def aux_into_core(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """One auxiliary (bias) device moved into the middle of the signal path (R7)."""
    if s is None or not s.stages or not s.bias_devices:
        return None
    from agents.rubric.checks import aux_devices
    out = copy.deepcopy(layout)
    g = _Geo(n, out)
    core = [i for st in s.stages for i in st.devices if i in g.pl]
    aux = aux_devices(n, s, g)
    if not core or not aux:
        return None
    lo, hi = min(map(g.channel_x, core)), max(map(g.channel_x, core))
    if hi - lo < 2:
        return None                         # one-column signal path: no "inside" to move into
    p = g.pl[aux[0]]
    p.x += round((lo + hi) / 2 - g.channel_x(aux[0]))   # its channel line to the middle of the path
    return out


def unname_node(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """Labels removed from one named important node (R9)."""
    from agents.rubric.checks import important_nodes
    if s is None:
        return None
    named = sorted(important_nodes(n, s) & ({lb.net for lb in layout.labels} | {p.net for p in layout.ports}))
    if not named:
        return None
    out = copy.deepcopy(layout)
    out.labels = [lb for lb in out.labels if lb.net != named[0]]
    out.ports = [p for p in out.ports if p.net != named[0]]
    return out


def swap_port_style(n: Netlist, layout: Layout, s: Structure | None, target=None) -> Layout | None:
    """One port drawn in the wrong style (R14): a port in its role's target style turned to the other.
    target: style per role, the rubric's (checks.PORT_STYLE: clocks open) by default; Level 2 passes
    l2_rules.L2_PORT_STYLE (clocks filled)."""
    from agents.ir import PortStyle
    from agents.rubric.checks import PORT_STYLE, port_roles
    target = target or PORT_STYLE
    roles = port_roles(n, s)
    out = copy.deepcopy(layout)
    for p in out.ports:
        role = roles.get(p.net)
        want = target.get(role)
        if want is not None and p.style is want:
            p.style = PortStyle.OPEN if want is PortStyle.FILLED else PortStyle.FILLED
            return out
    return None


def toggle_body(n: Netlist, layout: Layout, s=None) -> Layout | None:
    """One MOS body drawn wrongly (R15): a body off the rail hidden if there is one; otherwise a
    rail body shown (allowed only for contrast, so only when every body is on the rail)."""
    supply, ground = rails(n)
    devs = {d.id: d for d in n.devices if d.type in MOS and "B" in d.pins}
    on_rail = {i: d.pins["B"] in (ground if d.type is DeviceType.NMOS else supply) for i, d in devs.items()}
    out = copy.deepcopy(layout)
    known = [p for p in out.placements if p.device in devs and p.show_body is not None]
    target = next((p for p in known if not on_rail[p.device] and p.show_body), None) or \
        (next((p for p in known if not p.show_body), None) if all(on_rail.values()) else None)
    if target is None:
        return None
    target.show_body = not target.show_body
    return out


def break_matched_row(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """One device of the first matched pair moved 3 units up, off its partner's row (SYM)."""
    if s is None:
        return None
    out = copy.deepcopy(layout)
    pl = {p.device: p for p in out.placements}
    for grp in s.symmetry:
        for a, b in grp.pairs:
            if a in pl and b in pl:
                pl[b].y -= 3
                return out
    return None


def device_into_stage(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    """One transistor of another stage (or of the bias circuitry) moved into the middle of a
    stage's region (GRP)."""
    from agents.rubric.checks import aux_devices
    from agents.rubric.structural import stage_regions
    if s is None or not s.stages:
        return None
    out = copy.deepcopy(layout)
    g = _Geo(n, out)
    regions = stage_regions(n, out, s)
    owner = {i: k for k, ids, _ in regions for i in ids}
    aux = [i for i in aux_devices(n, s, g) if g.dev[i].type in CHANNEL]
    for k, ids, (x0, y0, x1, y1) in regions:
        if x1 - x0 < 4:
            continue
        movers = [i for i in aux if i not in ids] + [i for i, o in owner.items() if o != k]
        if movers:
            p = g.pl[movers[0]]
            p.x += round((x0 + x1) / 2 - g.channel_x(movers[0]))
            p.y = y0
            return out
    return None


BREAKS = {
    "R1": swap_supply_ground, "R2": flip_one_mos, "R3": mirror_drawing, "R4": break_symmetry,
    "R5": swap_stages, "R6": shift_branch_device, "R7": aux_into_core,
    "R9": unname_node, "R11": shift_row_device, "R12": add_four_way_join, "R13": spread,
    "R14": swap_port_style, "R15": toggle_body,
    "SYM": break_matched_row, "GRP": device_into_stage,
}


def _l2_swap_port_style(n: Netlist, layout: Layout, s: Structure | None) -> Layout | None:
    from agents.rubric.l2_rules import L2_PORT_STYLE
    return swap_port_style(n, layout, s, L2_PORT_STYLE)


# the same breaks against Level 2's targets (agents/rubric/l2_rules.py): only R14 differs
L2_BREAKS = {**BREAKS, "R14": _l2_swap_port_style}
CONTROLS = {"translate": (translate, None),
            "mirror_drawing": (mirror_drawing, ("R4", "R6", "R7", "R9", "R11", "R14", "R15", "SYM", "GRP"))}
