"""Adapter to Alessio's Env protocol, with Schemdraw output.

Needs Alessio's `agents` package on PYTHONPATH. Routing compares improved candidates to his current router; metrics and drawing
use this project, and verification delegates to his current verifier; the renderer consumes
exactly the routed Layout and never re-routes it.
"""
from __future__ import annotations

from html import escape
from pathlib import Path
import copy
import hashlib
import math
import warnings

import schemdraw
import schemdraw.elements as elm
from schemdraw.segments import Segment

from agents.ir import DeviceType, PortStyle, pin_position
from agents.loop.mocks import MockEnv, visible_pins, _on
from agents.loop.text_place import FONT
from circuitviz.quality import labels, net_label_leaders, metrics as quality_metrics
from circuitviz.optimized_router import route_best



class _IdentifiedDrawing(schemdraw.Drawing):
    """Tag visible SVG primitives; pinned to Schemdraw 0.23 and tested."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._element_ids = {}

    def add_tagged(self, element, identifier):
        self.add(element)
        self._element_ids[id(element)] = identifier

    def _drawelements(self):
        if not hasattr(self.fig, 'svgelements'):
            return super()._drawelements()
        for element in self.elements:
            start = len(self.fig.svgelements)
            element._draw(self.fig)
            ident = self._element_ids.get(id(element))
            if ident is not None:
                for index, (_, node) in enumerate(self.fig.svgelements[start:]):
                    node.set('id', f'cv-{ident}-{index}')


def _add(drawing, element, identifier):
    if isinstance(drawing, _IdentifiedDrawing): drawing.add_tagged(element, identifier)
    else: drawing.add(element)


def _device_token(ident):
    return hashlib.sha256(ident.encode('utf-8')).hexdigest()[:20]

def _xy(p):
    return p[0], -p[1]


def _rotate(p, angle):
    x, y = p
    for _ in range(angle // 90):
        x, y = -y, x
    return x, y


def _dir(p, origin):
    x, y = p[0] - origin[0], p[1] - origin[1]
    if abs(x) > abs(y):
        return (1 if x > 0 else -1, 0)
    if abs(y) > abs(x):
        return (0, 1 if y > 0 else -1)
    raise ValueError(f'cannot determine terminal direction at {p}')


def _orientation(actual, templates, ident):
    for reversed_ in (False, True):
        for angle in (0, 90, 180, 270):
            expected = {key: _rotate(((-x if reversed_ else x), y), angle)
                        for key, (x, y) in templates.items()}
            if all(actual[key] == value for key, value in expected.items()):
                return reversed_, angle
    raise ValueError(f'{ident}: placement does not match Schemdraw terminal geometry')


MOS_SCALE = 2.0     # Schemdraw AnalogNFet/PFet: 3.33 grid tall between pins 4 grid apart
BJT_SCALE = 2.0     # Schemdraw BjtNpn/Pnp: 2.79 grid tall between pins 4 grid apart, base 1.5 of 3


def _symbol(drawing, device, placement):
    kind = device.type
    def pos(pin):
        return _xy(pin_position(placement, kind, pin))
    two = {
        DeviceType.RESISTOR: (elm.Resistor, 'P', 'N'),
        DeviceType.CAPACITOR: (elm.Capacitor, 'P', 'N'),
        DeviceType.INDUCTOR: (elm.Inductor, 'P', 'N'),
        DeviceType.DIODE: (elm.Diode, 'A', 'K'),
        # Schemdraw SourceV marks the end as '+', so P must be the end.
        DeviceType.VSOURCE: (elm.SourceV, 'N', 'P'),
        DeviceType.ISOURCE: (elm.SourceI, 'P', 'N'),
    }
    if kind in two:
        cls, start, end = two[kind]
        a, b = pos(start), pos(end)
        angle = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
        _add(drawing, cls().at(a).theta(angle).length(math.dist(a, b)), f'device-{_device_token(device.id)}')
        return
    mos = kind in (DeviceType.NMOS, DeviceType.PMOS)
    bjt = kind in (DeviceType.NPN, DeviceType.PNP)
    if not (mos or bjt):
        raise ValueError(f'{device.id}: unsupported device type {kind!r}; cannot safely render it')
    if mos:
        first, second, side = 'D', 'S', 'G'
        anchor_names = {'D':'drain', 'S':'source', 'G':'gate'}
        # Analog (textbook) style: an arrow on the source, or on the body when the body is drawn.
        # The plain NFet/PFet draw an arrow only on a drawn body, so 3-terminal MOS had none.
        cls = elm.AnalogNFet if kind == DeviceType.NMOS else elm.AnalogPFet
        draw_body = bool(placement.show_body)
        if draw_body and 'B' not in device.pins:
            raise ValueError(f'{device.id}: body requested but B is absent from netlist')
        if draw_body:
            anchor_names['B'] = 'bulk'
    else:
        first, second, side = 'C', 'E', 'B'
        anchor_names = {'C':'collector', 'E':'emitter', 'B':'base'}
        cls = elm.BjtNpn if kind == DeviceType.NPN else elm.BjtPnp
        draw_body = False
    for pin in (first, second, side):
        if pin not in device.pins:
            raise ValueError(f'{device.id}: missing required pin {pin}')
    a, b = pos(first), pos(second)
    centre = ((a[0] + b[0])/2, (a[1] + b[1])/2)
    terminal_dirs = {pin: _dir(pos(pin), centre) for pin in (first, second, side)}
    if mos:
        # NFet/PFet default gate points right. The 4-terminal bulk points left.
        template = {'D': (0, 1 if kind == DeviceType.NMOS else -1),
                    'S': (0, -1 if kind == DeviceType.NMOS else 1), 'G': (1, 0)}
        if draw_body:
            terminal_dirs['B'] = _dir(pos('B'), centre)
            template['B'] = (-1, 0)
    else:
        template = {'C': (0, 1 if kind == DeviceType.NPN else -1),
                    'E': (0, -1 if kind == DeviceType.NPN else 1), 'B': (-1, 0)}
    reversed_, angle = _orientation(terminal_dirs, template, device.id)
    # Scaled to fill the 4-grid pin span (MOS 1.67, BJT 1.39 grid tall unscaled), so the arrow is visible.
    k = MOS_SCALE if mos else BJT_SCALE
    symbol = (cls(bulk=draw_body, offset_gate=False) if mos else cls()).scale(k)
    for seg in list(symbol.segments):       # Schemdraw's scale() leaves arrowheads at their unscaled size
        if getattr(seg, 'arrow', None):
            seg.arrowwidth *= k
            seg.arrowlength *= k
            if draw_body:
                # The PMOS body arrow points at the bulk anchor and Schemdraw shortens the line
                # under its head, so the body lead would touch only the tip (pin_detached).
                symbol.segments.append(Segment(list(seg.path)))
    symbol = symbol.anchor('center').at(centre).theta(angle)
    if reversed_:
        symbol = symbol.reverse()
    _add(drawing, symbol, f'device-{_device_token(device.id)}')
    for pin, anchor in anchor_names.items():
        _add(drawing, elm.Line().at(symbol.absanchors[anchor]).to(pos(pin)), f'pin-{_device_token(device.id)}-{pin.lower()}')


def _junctions(n, layout):
    """Visible same-net T junctions, including symbol terminals and rails."""
    try:
        from agents.junctions import junctions
    except ModuleNotFoundError as exc:
        if exc.name != 'agents.junctions':
            raise
    else:
        return junctions(n, layout)
    segments = {}
    for w in layout.wires:
        segments.setdefault(w.net, []).extend((a, b) for a, b in zip(w.points, w.points[1:]) if a != b)
    for r in layout.rails:
        if r.x_min != r.x_max:
            segments.setdefault(r.net, []).append(((r.x_min, r.y), (r.x_max, r.y)))
    pins = visible_pins(n, layout)
    found = set()
    for net, segs in segments.items():
        terminals = [p for _, _, p in pins.get(net, [])]
        candidates = {tuple(p) for seg in segs for p in seg} | set(terminals)
        candidates |= {(p.x, p.y) for p in layout.ports if p.net == net}
        candidates |= {(p.x, p.y) for p in layout.labels if p.net == net}
        for x, y in candidates:
            directions = set()
            for a, b in segs:
                if a[1] == b[1] == y and min(a[0],b[0]) <= x <= max(a[0],b[0]):
                    if min(a[0],b[0]) < x: directions.add((-1,0))
                    if max(a[0],b[0]) > x: directions.add((1,0))
                elif a[0] == b[0] == x and min(a[1],b[1]) <= y <= max(a[1],b[1]):
                    if min(a[1],b[1]) < y: directions.add((0,-1))
                    if max(a[1],b[1]) > y: directions.add((0,1))
            # Each visible terminal contributes its own symbol lead.
            arms = len(directions) + sum(p == (x,y) for p in terminals)
            if arms >= 3:
                found.add((x,y))
    return sorted(found)


def _junction_conflicts(n, layout, points):
    """A visible junction dot must never visually short two different nets."""
    segs = [(w.net, a, b) for w in layout.wires for a, b in zip(w.points, w.points[1:]) if a != b]
    segs += [(r.net, (r.x_min, r.y), (r.x_max, r.y)) for r in layout.rails if r.x_min != r.x_max]
    marks = [(net, p) for net, values in visible_pins(n, layout).items() for _, _, p in values]
    marks += [(p.net, (p.x,p.y)) for p in [*layout.ports, *layout.labels]]
    conflicts = []
    for x, y in points:
        names = {net for net, p in marks if p == (x,y)}
        for net, a, b in segs:
            if ((a[1] == b[1] == y and min(a[0],b[0]) <= x <= max(a[0],b[0])) or
                (a[0] == b[0] == x and min(a[1],b[1]) <= y <= max(a[1],b[1]))):
                names.add(net)
        if len(names) > 1:
            conflicts.append(((x,y), sorted(names)))
    return conflicts


def _unattached_labels(n, layout):
    """Labels must visibly anchor to their own net, rather than float."""
    pins = visible_pins(n, layout)
    missing = []
    for label in layout.labels:
        point = (label.x, label.y)
        attached = any(pos == point for _, _, pos in pins.get(label.net, []))
        attached |= any(p.net == label.net and (p.x, p.y) == point for p in layout.ports)
        attached |= any(w.net == label.net and any(_on(point, a, b) for a, b in zip(w.points, w.points[1:])) for w in layout.wires)
        attached |= any(r.net == label.net and _on(point, (r.x_min,r.y), (r.x_max,r.y)) for r in layout.rails)
        if not attached: missing.append((label.net, point))
    return missing


def _hidden_distinct_bodies(n, layout):
    placements = {p.device:p for p in layout.placements}
    return [(d.id, d.pins['B'], d.pins.get('S')) for d in n.devices
            if d.type in (DeviceType.NMOS, DeviceType.PMOS) and 'B' in d.pins
            and d.id in placements and not placements[d.id].show_body
            and d.pins['B'] != d.pins.get('S')]


def prepare_mos_bodies(n, layout):
    """Return a copy with all MOS bodies visible, before calling route()."""
    out = copy.deepcopy(layout)
    placements = {p.device:p for p in out.placements}
    for d in n.devices:
        if d.type not in (DeviceType.NMOS, DeviceType.PMOS):
            continue
        missing = {'D', 'G', 'S', 'B'} - set(d.pins)
        if missing:
            raise ValueError(f'{d.id}: four-terminal mode requires pins {sorted(missing)}')
        if d.id not in placements:
            raise ValueError(f'{d.id}: missing placement for four-terminal MOS')
        placements[d.id].show_body = True
    return out


def _four_terminal_issues(n, layout):
    placements = {p.device:p for p in layout.placements}
    issues = []
    for d in n.devices:
        if d.type not in (DeviceType.NMOS, DeviceType.PMOS):
            continue
        missing = {'D', 'G', 'S', 'B'} - set(d.pins)
        if missing: issues.append(f'{d.id}: missing {sorted(missing)}')
        if d.id not in placements or not placements[d.id].show_body:
            issues.append(f'{d.id}: body is not visible')
    return issues


class SchemdrawEnv:
    """Env adapter with conservative route improvement and Schemdraw rendering."""
    def __init__(self, *, router='maze', require_mos_bodies=False, formal_svg=False):
        if router != 'maze':
            raise ValueError('optimized adapter currently requires router=maze')
        self.backend = MockEnv(text='placed', router=router)
        self.require_mos_bodies = require_mos_bodies
        self.formal_svg = formal_svg
        self.last_route_report = {}

    def route(self, n, layout):
        report = {}
        result = route_best(n, layout, self.backend, report)
        from agents.loop.wire_tidy import tidy
        result = tidy(n, result)            # open loops a net's own wires make (ag-86, 2026-12-07)
        self.last_route_report = report
        return result

    def metrics(self, n, layout):
        return quality_metrics(n, layout)

    def verify(self, n, layout):
        result = self.backend.verify(n, layout)
        if self.require_mos_bodies:
            issues = _four_terminal_issues(n, layout)
            if issues:
                # L1/L2 gates consume `ok`; a hidden body must be rejected
                # there, not only at the final render step.
                result.ok = False
                result.exact = False
                result.differences.extend(f'four-terminal MOS: {issue}' for issue in issues)
        return result

    def render(self, n, layout, path):
        path = Path(path)
        ext = path.suffix.lower()
        if ext not in ('.svg', '.png'):
            raise ValueError('SchemdrawEnv.render supports .svg or .png')
        if ext == '.png':
            # The adapter is called from unattended agent runs.
            import matplotlib
            matplotlib.use('Agg')
        if self.require_mos_bodies:
            issues = _four_terminal_issues(n, layout)
            if issues:
                raise ValueError(f'four-terminal MOS requirement failed: {issues}')
        if self.formal_svg and ext == '.svg':
            from circuitviz.formal_svg import render_svg
            return render_svg(n, layout, path)
        unattached = _unattached_labels(n, layout)
        if unattached:
            raise ValueError(f'net labels lack a visible attachment: {unattached}')
        hidden = _hidden_distinct_bodies(n, layout)
        if hidden:
            warnings.warn(f'MOS body terminals with distinct nets are hidden and not verified: {hidden}', UserWarning, stacklevel=2)
        drawing = _IdentifiedDrawing(canvas='svg' if ext == '.svg' else 'matplotlib', show=False)
        drawing.config(unit=1, inches_per_unit=0.5, lw=1.2, font='sans-serif', fontsize=FONT * 36)
        for i, rail in enumerate(layout.rails):
            _add(drawing, elm.Line().at(_xy((rail.x_min, rail.y))).to(_xy((rail.x_max, rail.y))).linewidth(2), f'rail-{i}')
        for i, wire in enumerate(layout.wires):
            for j, (a, b) in enumerate(zip(wire.points, wire.points[1:])):
                if a != b:
                    _add(drawing, elm.Line().at(_xy(a)).to(_xy(b)), f'wire-{i}-{j}')
        devices = {device.id: device for device in n.devices}
        if len(devices) != len(n.devices):
            raise ValueError('duplicate device identifiers')
        for placement in layout.placements:
            if placement.device not in devices:
                raise ValueError(f'unknown device placement {placement.device}')
            _symbol(drawing, devices[placement.device], placement)
        if len(layout.placements) != len(devices) or {p.device for p in layout.placements} != set(devices):
            raise ValueError('layout must place every device exactly once')
        points = _junctions(n, layout)
        # Net labels need a visible electrical attachment point. A dot at a
        # different-net crossing would visually create an unintended short.
        label_points = {(label.x, label.y) for label in layout.labels}
        conflicts = _junction_conflicts(n, layout, set(points) | label_points)
        if conflicts:
            raise ValueError(f'junction dot would visually connect different nets: {conflicts}')
        for i, point in enumerate(sorted(set(points) | label_points)):
            _add(drawing, elm.Dot(radius=0.15).at(_xy(point)), f'junction-{i}')
        for i, port in enumerate(layout.ports):
            _add(drawing, elm.Dot(radius=0.22, open=port.style is not PortStyle.FILLED).at(_xy((port.x,port.y))), f'port-{i}')
        texts, text_clashes = labels(n, layout)
        if any(any('leader' in hit for hit in findings) for _, findings in text_clashes):
            raise ValueError('cannot render an unambiguous net-label leader')
        for i, (_, anchor, end) in enumerate(net_label_leaders(layout, texts)):
            _add(drawing, elm.Line().at(_xy(anchor)).to(_xy(end)), f'label-leader-{i}')
        for i, text in enumerate(texts):
            _add(drawing, elm.Label().at(_xy(text.centre)).label(escape(text.text), loc='center', ofst=0), f'text-{i}')
        data = drawing.get_imagedata('svg' if ext == '.svg' else 'png')
        path.write_bytes(data)
        return str(path)
