"""
Where the stand-in renderer writes each name, chosen by code so the text stays clear of the drawing.

    place_text(n, layout)    -> [Text]: a box for every rail, port, device and net name
    text_clashes(n, layout)  -> [(Text, what)]: names still touching something (Level 1 "text_clashes")

The layout says which net gets a name and at which point (NetLabel, PortPlacement); this module only
decides on which side of that point the text goes. That is deterministic work, not the agents': they
decide what to change, not where a name's letters fit. MockEnv.render draws the text in exactly these
boxes and MockEnv.metrics counts what is left, so the gate rejects an edit that makes it worse.
Yaohui's renderer replaces this later; the requirement (text clear of wires, symbols and other text)
stays.

Sizes are in grid units (a MOS symbol is 4 x 4), so the text keeps the same size relative to the
symbols in every circuit, as in a textbook figure. Each name is placed greedily, in a fixed order
(rails, ports, devices, net labels): the first of its candidate spots (most conventional first) that
keeps CLEAR from every wire, rail, symbol box and dot, and NAME_CLEAR from the names placed
before it; if none does, the spot touching the fewest things.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from agents.ir import SYMBOLS, Layout, Netlist, Side, _transform, bbox

FONT = 0.7          # font size (em) in grid units: about the old 8 pt in a median-sized drawing
CLEAR = 0.15        # the space a name must keep from wires, rails, symbols and dots
NAME_CLEAR = 0.5    # ... and from another name: closer, two names read as one ("M31 M32")
GAP = 0.35          # from a name's point to its text: more than CLEAR + a junction dot
PORT_GAP = 0.45     # from a port's circle centre: more than CLEAR + the circle
JUNCTION_R = 0.15   # junction dot radius (render: diameter 0.3)
PORT_R = 0.22       # port circle radius (render: diameter 0.45)
WIDTH_SLACK = 1.03  # small fonts are hinted a little wider than the scaled outline


@dataclass(frozen=True)
class Text:
    kind: str                 # "rail" | "port" | "device" | "net"
    owner: str                # the net (rail, port, net label) or the device id
    text: str
    box: tuple[float, float, float, float]     # x0, y0, x1, y1 (y down, as in the layout)

    @property
    def italic(self) -> bool:
        return self.kind == "device"

    @property
    def centre(self) -> tuple[float, float]:
        x0, y0, x1, y1 = self.box
        return (x0 + x1) / 2, (y0 + y1) / 2


@lru_cache(maxsize=4096)
def text_size(s: str, italic: bool = False) -> tuple[float, float]:
    """(width, height) of the text's layout box in grid units at FONT, from matplotlib's own font
    metrics (the box ax.text centres on its point), so the model and the drawing agree."""
    r, fig = _measurer()
    t = fig.text(0, 0, s, fontsize=100, style="italic" if italic else "normal")
    e = t.get_window_extent(r)
    t.remove()
    em = 100 * fig.dpi / 72
    return e.width / em * FONT * WIDTH_SLACK, e.height / em * FONT


@lru_cache(maxsize=1)
def _measurer():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(dpi=120)
    FigureCanvasAgg(fig)
    return fig.canvas.get_renderer(), fig


# ---------------------------------------------------------------------------- obstacles

def _junctions(layout: Layout):
    from agents.loop.mocks import junctions
    return junctions(layout)


def obstacles(n: Netlist, layout: Layout) -> dict[str, list]:
    """What a name must keep clear of: wire and rail segments, symbol boxes, dots."""
    from agents.loop.mocks import _boxes, _segments
    dots = [(x - JUNCTION_R, y - JUNCTION_R, x + JUNCTION_R, y + JUNCTION_R) for x, y in _junctions(layout)]
    dots += [(p.x - PORT_R, p.y - PORT_R, p.x + PORT_R, p.y + PORT_R) for p in layout.ports]
    types = {d.id: d.type for d in n.devices}
    boxes = _boxes(n, layout)
    own = {}
    for p in layout.placements:
        if types.get(p.device) in SYMBOLS:
            drawn = _drawn_boxes(p, types[p.device])
            if drawn is not None:
                own[p.device] = (bbox(p, types[p.device]), drawn)
    return {"wire": [(a, b) for _, a, b in _segments(layout)],
            "symbol": [box for _, box in boxes],
            "dot": dots,
            "own": own}


def _grow(box, d):
    x0, y0, x1, y1 = box
    return x0 - d, y0 - d, x1 + d, y1 + d


def _overlap(p, q) -> bool:
    return max(p[0], q[0]) < min(p[2], q[2]) and max(p[1], q[1]) < min(p[3], q[3])


def _seg_hits(a, b, box) -> bool:
    """Does segment a-b pass through the open box? (Liang-Barsky clip; any direction.)"""
    x0, y0, x1, y1 = box
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q <= 0:                         # parallel to this edge and on or outside it
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return False
    return True


def hits(box, obs: dict[str, list], texts: list[Text] = (), owner: str | None = None) -> list[str]:
    """Everything the box comes closer to than CLEAR (another name: NAME_CLEAR), as short descriptions.
    owner: the device whose own name this is; its own symbol counts as drawn (_drawn_boxes), not as
    its whole pin box, so the name can sit beside its drain-source line."""
    g = _grow(box, CLEAR)
    symbols = obs["symbol"]
    own = obs.get("own", {}).get(owner)
    if own is not None:
        full, drawn = own
        symbols = [s for s in symbols if s != full] + list(drawn)
    out = [f"wire {a}-{b}" for a, b in obs["wire"] if _seg_hits(a, b, g)]
    out += [f"symbol {s}" for s in symbols if _overlap(g, s)]
    out += [f"dot {d}" for d in obs["dot"] if _overlap(g, d)]
    gn = _grow(box, NAME_CLEAR)
    out += [f"{t.kind} name {t.text}" for t in texts if _overlap(gn, t.box)]
    return out


# ---------------------------------------------------------------------------- candidate spots

def _around_point(x, y, w, h, gap, order):
    """Boxes beside a point: a/b = above/below, l/r = left/right, al = above-left, ..."""
    spots = {
        "ar": (x + gap, y - gap - h, x + gap + w, y - gap),
        "al": (x - gap - w, y - gap - h, x - gap, y - gap),
        "br": (x + gap, y + gap, x + gap + w, y + gap + h),
        "bl": (x - gap - w, y + gap, x - gap, y + gap + h),
        "r": (x + gap, y - h / 2, x + gap + w, y + h / 2),
        "l": (x - gap - w, y - h / 2, x - gap, y + h / 2),
        "a": (x - w / 2, y - gap - h, x + w / 2, y - gap),
        "b": (x - w / 2, y + gap, x + w / 2, y + gap + h),
    }
    return [spots[k] for k in order]


NET_ORDER = ("ar", "al", "br", "bl", "r", "l", "a", "b")     # first = the old default (above-right)
PORT_ORDER = {Side.LEFT: ("l", "al", "bl", "a", "b", "ar", "br", "r"),
              Side.RIGHT: ("r", "ar", "br", "a", "b", "al", "bl", "l"),
              Side.TOP: ("a", "ar", "al", "r", "l", "br", "bl", "b"),
              Side.BOTTOM: ("b", "br", "bl", "r", "l", "ar", "al", "a")}


ARROW = (0.35, 0.6, 1.4)     # source arrowhead: reach beyond the line, its span from the centre (grid)


def _line_cut(p, dtype):
    """(line x, away side) for a transistor drawn up to its drain-source (collector-emitter) line
    inside its box, else None. away: +1 when the control pin is on the left. Not with a drawn MOS
    body, whose lead runs to the box edge."""
    x0, _, x1, _ = bbox(p, dtype)
    spec = SYMBOLS[dtype]
    line = spec.pins.get("D", spec.pins.get("C"))
    if line is None or getattr(p, "show_body", False) or p.rotation % 180:
        return None
    ctrl = spec.pins.get("G", spec.pins.get("B", (-1, 0)))
    away = 1 if _transform(*ctrl, p)[0] <= 0 else -1
    lx = p.x + _transform(*line, p)[0]
    return (lx, away) if x0 < lx < x1 else None


def _drawn_boxes(p, dtype):
    """What a transistor actually draws inside its pin box: the box up to its drain-source line and
    the source (emitter) arrowhead just beyond it; None when the whole box is drawn."""
    cut = _line_cut(p, dtype)
    if cut is None:
        return None
    lx, away = cut
    x0, y0, x1, y1 = bbox(p, dtype)
    cy = (y0 + y1) / 2
    body = (x0, y0, lx, y1) if away > 0 else (lx, y0, x1, y1)
    src = SYMBOLS[dtype].pins.get("S", SYMBOLS[dtype].pins.get("E"))
    sy = 1 if _transform(*src, p)[1] > 0 else -1
    reach, near, far = ARROW
    ys = sorted((cy + sy * near, cy + sy * far))
    xs = sorted((lx, lx + away * reach))
    return [body, (xs[0], ys[0], xs[1], ys[1])]


def _device_spots(p, dtype, w, h):
    """Beside the symbol, away from the gate / control pin first (as the old renderer did)."""
    x0, y0, x1, y1 = bbox(p, dtype)
    cy = (y0 + y1) / 2
    cx = (x0 + x1) / 2
    ctrl = SYMBOLS[dtype].pins.get("G", SYMBOLS[dtype].pins.get("B", (-1, 0)))
    away = 1 if _transform(*ctrl, p)[0] <= 0 else -1
    # A transistor is drawn up to its drain-source (collector-emitter) line, inside the box: on that
    # side the name sits beside the line, not beside the box (2026-12-07); hits(owner=...) then
    # tests it against what is drawn (_drawn_boxes), not the whole box.
    cut = _line_cut(p, dtype)
    if cut is not None:
        if away > 0:
            x1 = cut[0]
        else:
            x0 = cut[0]
    def side(s, v):            # s: +1 right of the box, -1 left; v: "c" centre, "t" top, "b" bottom
        x = x1 + GAP if s > 0 else x0 - GAP - w
        y = {"c": cy - h / 2, "t": y0, "b": y1 - h}[v]
        return x, y, x + w, y + h
    return [side(away, "c"), side(away, "t"), side(away, "b"), side(-away, "t"), side(-away, "b"),
            (cx - w / 2, y0 - GAP - h, cx + w / 2, y0 - GAP), (cx - w / 2, y1 + GAP, cx + w / 2, y1 + GAP + h),
            side(-away, "c")]


def _rail_spots(r, w, h):
    y = r.y
    return [(r.x_max + GAP, y - h / 2, r.x_max + GAP + w, y + h / 2),
            (r.x_min - GAP - w, y - h / 2, r.x_min - GAP, y + h / 2),
            (r.x_min, y - GAP - h, r.x_min + w, y - GAP), (r.x_max - w, y - GAP - h, r.x_max, y - GAP),
            (r.x_min, y + GAP, r.x_min + w, y + GAP + h), (r.x_max - w, y + GAP, r.x_max, y + GAP + h)]


def _requests(n: Netlist, layout: Layout):
    """(kind, owner, text, candidate boxes), in placement order."""
    types = {d.id: d.type for d in n.devices}
    out = []
    for r in sorted(layout.rails, key=lambda r: (r.y, r.x_min, r.net)):
        w, h = text_size(r.net)
        out.append(("rail", r.net, r.net, _rail_spots(r, w, h)))
    for p in sorted(layout.ports, key=lambda p: (p.net, p.x, p.y)):
        w, h = text_size(p.net)
        out.append(("port", p.net, p.net, _around_point(p.x, p.y, w, h, PORT_GAP, PORT_ORDER[p.side])))
    for p in sorted(layout.placements, key=lambda p: p.device):
        if types.get(p.device) in SYMBOLS:
            w, h = text_size(p.device, italic=True)
            out.append(("device", p.device, p.device, _device_spots(p, types[p.device], w, h)))
    for lb in sorted(layout.labels, key=lambda x: (x.net, x.x, x.y)):
        w, h = text_size(lb.net)
        out.append(("net", lb.net, lb.net, _around_point(lb.x, lb.y, w, h, GAP, NET_ORDER)))
    return out


def place_text(n: Netlist, layout: Layout, obs: dict | None = None) -> list[Text]:
    obs = obstacles(n, layout) if obs is None else obs
    placed: list[Text] = []
    for kind, owner, s, spots in _requests(n, layout):
        best = None
        for box in spots:
            k = len(hits(box, obs, placed, owner if kind == "device" else None))
            if best is None or k < best[0]:
                best = (k, box)
            if k == 0:
                break
        placed.append(Text(kind, owner, s, best[1]))
    return placed


def text_clashes(n: Netlist, layout: Layout, texts: list[Text] | None = None) -> list[tuple[Text, list[str]]]:
    """Each name that comes closer than CLEAR to a wire, rail, symbol, dot or another name."""
    obs = obstacles(n, layout)
    texts = place_text(n, layout, obs) if texts is None else texts
    out = []
    for i, t in enumerate(texts):
        h = hits(t.box, obs, texts[:i] + texts[i + 1:], t.owner if t.kind == "device" else None)
        if h:
            out.append((t, h))
    return out


def extent(n: Netlist, layout: Layout, texts: list[Text]) -> tuple[float, float, float, float]:
    """Bounding box of everything drawn."""
    obs = obstacles(n, layout)
    boxes = [t.box for t in texts] + obs["symbol"] + obs["dot"]
    boxes += [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in obs["wire"]]
    if not boxes:
        return 0, 0, 1, 1
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))
