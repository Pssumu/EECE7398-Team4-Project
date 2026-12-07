"""Schemdraw symbols in the team's provisional, independently readable SVG format.

The electrical wires and anchors come from Layout; symbol artwork comes from
Schemdraw. The final acceptance checker must still judge the returned SVG.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from agents.ir import PortStyle, pin_position
from agents.junctions import junctions
from acceptance.convert import enc
from circuitviz.quality import labels, net_label_leaders, _text_size

SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)


def _elem(parent, name, **attrs):
    return ET.SubElement(parent, f'{{{SVG}}}{name}', {k.replace('_', '-'): str(v) for k, v in attrs.items()})


def _group(root, ident, kind, **attrs):
    return _elem(root, 'g', id=ident, data_kind=kind, **attrs)


def _line(group, a, b, scale, **attrs):
    return _elem(group, 'line', x1=a[0]*scale, y1=a[1]*scale, x2=b[0]*scale, y2=b[1]*scale,
                 stroke='black', stroke_width=1, stroke_linecap='butt', **attrs)


def _text(group, value, centre, scale, font_size=0.7):
    node = _elem(group, 'text', x=centre[0]*scale, y=(centre[1]+font_size*0.28)*scale,
                 font_family='DejaVu Sans', font_size=font_size*scale, text_anchor='middle')
    node.text = value


def _clean_art(node):
    """Drop a Schemdraw no-op style that is outside the SVG checker's whitelist."""
    for el in node.iter():
        el.attrib.pop('id', None)
        style = el.get('style')
        if style:
            parts=[]
            for part in style.split(';'):
                if part.startswith('stroke-dasharray:'):
                    if part.split(':',1)[1].strip() not in ('-', 'none'):
                        raise ValueError('Schemdraw emitted an unsupported dashed symbol')
                elif part:
                    parts.append(part)
            el.set('style', ';'.join(parts))


def _symbol_art(n, layout, placement, group):
    from circuitviz.alessio import _IdentifiedDrawing, _device_token, _symbol

    device = n.device(placement.device)
    drawing = _IdentifiedDrawing(canvas='svg', show=False)
    drawing.config(unit=1, inches_per_unit=layout.grid/72, lw=1, font='DejaVu Sans')
    _symbol(drawing, device, placement)
    raw = ET.fromstring(drawing.get_imagedata('svg'))
    token = _device_token(device.id)
    pins = {}
    for node in raw:
        ident = node.get('id', '')
        if ident.startswith(f'cv-device-{token}-'):
            _clean_art(node)
            group.append(node)
        elif ident.startswith(f'cv-pin-{token}-'):
            pin = ident.split('-')[-2].upper()
            # Schemdraw's straight Line path contains start/middle/end coordinates.
            nums = [float(x) for x in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?', node.get('d', ''))]
            if len(nums) < 4 or len(nums) % 2:
                raise ValueError(f'{device.id}.{pin}: unsupported Schemdraw pin path')
            pins[pin] = ((nums[0]/layout.grid, nums[1]/layout.grid),
                         (nums[-2]/layout.grid, nums[-1]/layout.grid))
    # Schemdraw's two-terminal symbols include their leads in the device path.
    # A short coincident section marks each outer anchor for the SVG reader.
    if not pins:
        expected = list(device.pins)
        if len(expected) != 2:
            raise ValueError(f'{device.id}: expected Schemdraw pin artwork')
        a, b = (pin_position(placement, device.type, p) for p in expected)
        for pin, outer, other in ((expected[0], a, b), (expected[1], b, a)):
            pins[pin] = ((outer[0]+0.05*(other[0]-outer[0]), outer[1]+0.05*(other[1]-outer[1])), outer)
    return pins


GROUND_LEAD = 1.0                                   # grid: pin to the top bar
GROUND_BARS = ((1.0, .65), (1.3, .43), (1.6, .22))  # (below the pin, half width) of the three bars


def unnamed_ground(n) -> bool:
    """Draw ground symbols without a name: only when the netlist has exactly one ground net, the
    one acceptance/svg.py then reads them as (more ground nets keep their names)."""
    return len(set(n.ground_nets)) == 1


def text_layout(n, layout, ground_symbols=frozenset()):
    """The layout whose texts are placed: without the unnamed ground symbols' labels, which draw
    no text (else their unseen names would push port texts out of reach)."""
    if not ground_symbols or not unnamed_ground(n):
        return layout
    import copy
    out = copy.copy(layout)
    out.labels = [lb for lb in layout.labels if (lb.net, lb.x, lb.y) not in ground_symbols]
    return out


VIEW_PAD = 2                                        # grid of white space around the drawing


PORT_REACH = 1.0     # grid units: acceptance/svg.py, a port's text within 1 grid of its anchor
PORT_MARGIN = 0.02    # kept inside the limit (the acceptance samples the box edge in 32 steps)
_INK = {}


def _ink_offsets(value, grid, font_size=0.7):
    """The glyph ink box of a text written by _text at centre (0, 0), in grid units, measured as the
    SVG acceptance measures it (acceptance/svg.py _text_box: DejaVu Sans, matplotlib TextPath at the
    SVG's font size font_size * grid, text-anchor middle, the baseline _text uses). Measured at the
    SVG's own size: matplotlib's advance width is not to scale at a font size below 1."""
    key = (value, grid, font_size)
    if key not in _INK:
        from matplotlib import font_manager
        from matplotlib.textpath import TextPath, TextToPath
        from acceptance.svg import font_info
        fs = font_size * grid
        prop = font_manager.FontProperties(fname=font_info()['_path'], size=fs)
        ink = TextPath((0, 0), value, size=fs, prop=prop).get_extents()
        adv = TextToPath().get_text_width_height_descent(value, prop, ismath=False)[0]
        base = font_size * 0.28 * grid
        _INK[key] = tuple(v / grid for v in (ink.x0 - adv / 2, base - ink.y1, ink.x1 - adv / 2, base - ink.y0))
    return _INK[key]


def port_text_fits(value, box, x, y, grid=10):
    """Would the port text placed in `box` (drawn at the box centre) pass label_detached?"""
    from circuitviz.quality import _point_dist
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    e = _ink_offsets(value, grid)
    return _point_dist((cx + e[0], cy + e[1], cx + e[2], cy + e[3]), x, y) <= PORT_REACH - PORT_MARGIN


def render_svg(n, layout, path, *, ground_symbols=frozenset(), supply_symbols=frozenset()):
    """Render a layout as SVG; this function does not decide acceptance."""
    from circuitviz.alessio import _junction_conflicts, _unattached_labels
    if layout.grid <= 0:
        raise ValueError('layout.grid must be positive')
    missing = _unattached_labels(n, layout)
    if missing:
        raise ValueError(f'net labels lack a visible attachment: {missing}')
    points = junctions(n, layout)
    conflicts = _junction_conflicts(n, layout, points)
    if conflicts:
        raise ValueError(f'junction would visually connect different nets: {conflicts}')
    # a port's text within 1 grid of its circle, measured as the acceptance measures it (label_detached)
    placed = text_layout(n, layout, ground_symbols)
    texts, clashes = labels(n, placed, port_fits=lambda v, b, x, y: port_text_fits(v, b, x, y, layout.grid))
    if any(any('leader' in hit for hit in findings) for _, findings in clashes):
        raise ValueError('cannot render an unambiguous net-label leader')
    grouped_text = defaultdict(list)
    for text in texts:
        grouped_text[(text.kind, text.owner)].append(text)
    leaders = iter(net_label_leaders(placed, texts))
    grid = layout.grid
    root = ET.Element(f'{{{SVG}}}svg', {'data-grid': str(grid)})
    extent = []
    def mark(x, y): extent.append((x, y))
    def text_for(kind, owner):
        return grouped_text[(kind, owner)].pop(0)

    rail_count, rail_seen = Counter(r.net for r in layout.rails), defaultdict(int)
    # the order quality.labels places texts in: a net with several rails or ports gets each text back
    # at its own anchor (in layout order a port could take another port's text: label_detached, ag-88)
    for r in sorted(layout.rails, key=lambda r: (r.y, r.x_min, r.net)):
        i = rail_seen[r.net]; rail_seen[r.net] += 1
        ident = f'rail--{enc(r.net)}' + (f'--{i}' if rail_count[r.net] > 1 else '')
        g = _group(root, ident, 'rail', data_net=r.net)
        _line(g, (r.x_min,r.y), (r.x_max,r.y), grid)
        t = text_for('rail', r.net); _text(g, r.net, t.centre, grid)
        mark(r.x_min,r.y); mark(r.x_max,r.y)
    wire_count = defaultdict(int)
    for w in layout.wires:
        for a,b in zip(w.points,w.points[1:]):
            if a == b: continue
            i = wire_count[w.net]; wire_count[w.net] += 1
            g = _group(root, f'wire--{enc(w.net)}--{i}', 'wire', data_net=w.net)
            _line(g,a,b,grid); mark(*a); mark(*b)
    devices = {d.id:d for d in n.devices}
    if len(devices) != len(n.devices) or {p.device for p in layout.placements} != set(devices) or len(layout.placements) != len(devices):
        raise ValueError('layout must place every device exactly once')
    for p in layout.placements:
        d = devices[p.device]
        group = _group(root, f'dev--{enc(d.id)}', 'device', data_device=d.id, data_type=d.type.value)
        pins = _symbol_art(n, layout, p, group)
        # Keep the name outside the symbol group: the checker derives the
        # symbol centre from that group's painted bounds to orient pin leads.
        t = text_for('device', d.id); _text(root, d.id, t.centre, grid)
        for pin, (inner, outer) in pins.items():
            g = _group(root, f'pin--{enc(d.id)}--{enc(pin)}', 'pin', data_device=d.id, data_pin=pin)
            _line(g, inner, outer, grid); mark(*outer)
        mark(p.x,p.y)
    for x,y in points:
        g = _group(root, f'junction--{x}--{y}', 'junction')
        _elem(g, 'circle', cx=x*grid, cy=y*grid, r=0.15*grid, fill='black'); mark(x,y)
    port_count = Counter(p.net for p in layout.ports); port_seen = defaultdict(int)
    for p in sorted(layout.ports, key=lambda p: (p.net, p.x, p.y)):
        i=port_seen[p.net]; port_seen[p.net]+=1
        ident=f'port--{enc(p.net)}'+(f'--{i}' if port_count[p.net]>1 else '')
        g=_group(root,ident,'port',data_net=p.net)
        _elem(g,'circle',cx=p.x*grid,cy=p.y*grid,r=0.22*grid,
              fill='black' if p.style is PortStyle.FILLED else 'white',stroke='black',stroke_width=1)
        t=text_for('port',p.net); _text(g,p.net,t.centre,grid); mark(p.x,p.y)
    for i, lb in enumerate(sorted(layout.labels,key=lambda p:(p.net,p.x,p.y))):
        if placed is not layout and (lb.net, lb.x, lb.y) in ground_symbols:
            name, anchor = lb.net, (lb.x, lb.y)     # unnamed ground: no text, no placed leader
        else:
            name, anchor, end = next(leaders)
            t=text_for('net',name)
        g=_group(root,f'label--{enc(name)}--{i}','label',data_net=name)
        if (name, *anchor) in ground_symbols and unnamed_ground(n):
            # Textbook ground: leader and three bars, no text. The SVG reader takes it as the
            # netlist's one ground net (acceptance/svg.py, data-kind="ground").
            g.set('data-kind', 'ground'); g.set('id', f'ground--{i}')
            x,y=anchor; end=(x,y+GROUND_LEAD)
            _line(g,anchor,end,grid,data_kind='label-leader')
            for dy,half in GROUND_BARS:
                _line(g,(x-half,y+dy),(x+half,y+dy),grid)
            mark(x-0.8,y+GROUND_LEAD+0.8); mark(x+0.8,y+GROUND_LEAD+0.8)
        elif (name, *anchor) in ground_symbols:
            # A visible net name keeps separate ground domains unambiguous and
            # allows the existing SVG reader to reconstruct the named net.
            x,y=anchor; end=(x,y+1.2)
            _line(g,anchor,end,grid,data_kind='label-leader')
            for dy,half in ((1.2,.65),(1.5,.43),(1.8,.22)):
                _line(g,(x-half,y+dy),(x+half,y+dy),grid)
            width,_ = _text_size(name)
            text_x = x + .75 + width*.55/.7/2
            _text(g,name,(text_x,y+1.2),grid,font_size=.55)
            mark(x-0.8,y+2); mark(text_x+width/2,y+2)
        elif (name, *anchor) in supply_symbols:
            x,y=anchor; end=(x,y-1.2)
            _line(g,anchor,end,grid,data_kind='label-leader')
            _line(g,(x-.65,y-1.2),(x+.65,y-1.2),grid)
            width,_ = _text_size(name)
            text_x = x + .75 + width*.55/.7/2
            _text(g,name,(text_x,y-1.2),grid,font_size=.55)
            mark(x-.8,y-2); mark(text_x+width/2,y-2)
        else:
            _line(g,anchor,end,grid,data_kind='label-leader')
            _text(g,name,t.centre,grid)
        mark(*anchor); mark(*end)
    for t in texts:
        mark(t.box[0],t.box[1]); mark(t.box[2],t.box[3])
    if not extent: raise ValueError('cannot render an empty layout')
    # 2 grid: the checker wants 1 (viewbox_margin); more only adds white space (5 until 2026-12-07)
    x0=min(x for x,y in extent)-VIEW_PAD; y0=min(y for x,y in extent)-VIEW_PAD
    x1=max(x for x,y in extent)+VIEW_PAD; y1=max(y for x,y in extent)+VIEW_PAD
    root.set('viewBox', f'{x0*grid} {y0*grid} {(x1-x0)*grid} {(y1-y0)*grid}')
    Path(path).write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True))
    return str(path)
