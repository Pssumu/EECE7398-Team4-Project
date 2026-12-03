"""Render the routed circuit with Schemdraw's real component symbols."""
from collections import Counter
from html import escape
import schemdraw
import schemdraw.elements as elm


def _xy(p):
    # The intermediate representation uses downward-positive y; Schemdraw uses up.
    return (p[0], -p[1])


def _rotate(v, angle):
    x, y = v
    for _ in range(angle // 90):
        x, y = -y, x
    return x, y


def _mos_orientation(device, pins, pmos):
    """Match all four terminal directions; reject layouts that would swap pins."""
    if set(pins) != {'D', 'G', 'S', 'B'}:
        raise ValueError(f"{device['id']}: MOS symbols require D, G, S, B pins")
    cx, cy = _xy(device['position'])
    actual = {name: (round((p[0]-cx)/2), round((p[1]-cy)/2))
              for name, p in pins.items()}
    for reverse in (True, False):
        g = -1 if reverse else 1
        directions = {'G': (g, 0), 'B': (-g, 0),
                      'D': (0, -1 if pmos else 1),
                      'S': (0, 1 if pmos else -1)}
        for angle in (0, 90, 180, 270):
            if all(_rotate(v, angle) == actual[name] for name, v in directions.items()):
                return reverse, angle
    raise ValueError(f"{device['id']}: incompatible MOS pin layout; D/S and G/B must be opposite")


def render(result, style='l1'):
    if style not in ('l1', 'publication'):
        raise ValueError('unknown style')
    drawing = schemdraw.Drawing(canvas='svg', show=False)
    drawing.config(unit=1, fontsize=11 if style == 'l1' else 10,
                   lw=1.5 if style == 'l1' else 1.1, font='sans-serif')
    # A segment belongs to only one net under the router's constraints.
    for net in result['nets'].values():
        degree = Counter()
        for a, b in net['segments']:
            drawing.add(elm.Line().at(_xy(a)).to(_xy(b)))
            degree[tuple(a)] += 1
            degree[tuple(b)] += 1
        for point, count in degree.items():
            if count >= 3:
                drawing.add(elm.Dot().at(_xy(point)))
    for device in result['devices']:
        kind = device['type'].upper()
        pins = {p['name'].upper(): _xy(p['point']) for p in device['pins']}
        if len(pins) != len(device['pins']):
            raise ValueError(f"{device['id']}: pin names must be distinct ignoring case")
        if kind in ('R', 'RESISTOR', 'C', 'CAPACITOR'):
            if len(pins) != 2:
                raise ValueError(f"{device['id']}: passive symbol requires two pins")
            a, b = pins.values()
            if not (a[0] == b[0] or a[1] == b[1]) or (a[0]+b[0],a[1]+b[1]) != tuple(2*v for v in _xy(device['position'])):
                raise ValueError(f"{device['id']}: passive pins must be opposite")
            cls = elm.Resistor if kind in ('R', 'RESISTOR') else elm.Capacitor
            drawing.add(cls().at(a).to(b).label(escape(device['id'])))
        elif kind in ('NMOS', 'PMOS'):
            reverse, angle = _mos_orientation(device, pins, kind == 'PMOS')
            cls = elm.PFet if kind == 'PMOS' else elm.NFet
            symbol = cls(bulk=True).anchor('center').at(_xy(device['position'])).theta(angle).scale(0.7)
            if reverse:
                symbol = symbol.reverse()
            drawing.add(symbol.label(escape(device['id'])))
            for pin, anchor in (('D', 'drain'), ('G', 'gate'), ('S', 'source'), ('B', 'bulk')):
                drawing.add(elm.Line().at(symbol.absanchors[anchor]).to(pins[pin]))
        else:
            raise ValueError(f"{device['id']}: unsupported device type {device['type']!r}; use R, C, NMOS, or PMOS")
    # Labels are electrical references: repeated names identify the same net.
    # Also label single-terminal nets so the inputs are visible in a standalone example.
    for name, net in result['nets'].items():
        if net['kind'] == 'label' or len(net['pins']) == 1:
            for point in net['pins']:
                drawing.add(elm.Dot().at(_xy(point)).label(escape(name), loc='right', ofst=0.12))
    return drawing.get_imagedata('svg').decode('utf-8')
