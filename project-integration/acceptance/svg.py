"""SVG layer of the final acceptance check (Z3): is the drawing itself right?

Rules: members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 2 (decisions 1-5) and item 3, and
Yaohui's answers in members/Yeyaohui11/YAOHUI_ALIGN_CN.md section 2 (2026-12-03). Points marked
"candidate" are Yaohui's proposals, implemented as the first version and not frozen yet.

Only what is actually painted counts (Codex review 2026-12-03, finding 4):
  - every coordinate is taken after the element's and all its ancestors' transforms, in the root's
    user units (Yaohui, question 1); a transform that cannot be read -> unverifiable;
  - styles are resolved (presentation attributes, the style attribute, inheritance); an element with
    display:none, visibility:hidden, opacity 0, no stroke (lines) or nothing painted, a circle with
    r <= 0, or empty text, is not drawn;
  - the SVG must stay inside a WHITELISTED subset (Codex re-review round 3; Zhaoting 2026-12-03);
    anything else makes the layer unverifiable (svg_unsupported; font_unmeasurable for text styles),
    so the checker never guesses how an unusual construct is painted:
      elements   <svg> (root), <g>, <line>, <polyline>, <polygon>, <rect> (rx/ry 0 only), <circle>,
                 <ellipse>, <path>, <text> (plain text, no children); <title>/<desc>/<metadata> ignored
      attributes id, class, transform, style, data-*, the element's geometry, and the properties
                 stroke, fill (none | #rgb | #rrggbb | a basic colour name | transparent), stroke-width,
                 stroke-opacity, fill-opacity, opacity (0..1), stroke-linecap, stroke-linejoin,
                 stroke-miterlimit, visibility, display (inline | block | none), font-family,
                 font-size, text-anchor, fill-rule; text styles (font-weight, font-style, ...) only at
                 their defaults. Lengths are plain numbers (optionally px). Root width/height: a
                 positive number or 100%.
      style      "name: value" pairs of the properties above, each at most once, no !important
      path data  strict grammar (starts with M/m, separators, no numbers after Z); curves only in
                 device symbols
      roles      one role per element: no data-kind group inside another; data-kind="label-leader"
                 only on a direct <line> child of a label group. A painted element that no reader
                 actually used must not touch the circuit -> svg_unsupported (Codex re-review rounds
                 4-5). Each device has one drawn group, with data-type one of nmos pmos npn pnp
                 resistor capacitor inductor diode vsource isource (mosfet / bjt only when the
                 netlist gives no polarity); the polarity is checked (type_mismatch)

What is read (ids only name things):
  <g data-kind="wire">     each <line>, <polyline> or straight <path> (M/L/H/V/Z) segment is a wire
  <g data-kind="rail">     its line is a wire; its visible <text> names the net, attached to the line;
                           the text must be within 1 grid of the line (label_detached)
  <g data-kind="pin" data-device data-pin>   the lead (one line). The anchor is the lead's OUTER end:
                           the end farther from the centre of the device's drawn symbol; the other end
                           must touch the symbol (pin_detached). (Codex finding 5; the outer-end rule is
                           a candidate until Yaohui confirms it.)
  <g data-kind="junction"> each visible <circle> centre is a dot
  <g data-kind="port">     <circle> centre is the anchor, visible <text> the name, within 1 grid of it
  <g data-kind="label">    the anchor is its <circle> marker centre or the start (x1, y1) of its
                           <line data-kind="label-leader">; both, if present, must agree. The text must be
                           within 1 grid of the leader's other end (or of the anchor without a leader).
                           The leader is not a wire and connects nothing; touching a wire, pin or dot of
                           another drawn piece is an error (leader_touches_net) (Yaohui, question 8).
  <g data-kind="ground">   a textbook ground symbol without text (2026-12-07): one label-leader line (its
                           start is the anchor, read like a label's leader) and the bars, other <line>s
                           that are not read and so must not touch the circuit. It names the netlist's
                           one ground net (role hint "ground"); with no or several ground nets it is
                           ground_ambiguous.
  <g data-kind="device" data-device data-type>   the symbol; a group with nothing painted is not drawn
SVG coordinate = grid x data-grid (default 10, = Layout.grid), y down (decision 4).

Text extent (Yaohui, question 2; candidate): the ink box of the glyphs in DejaVu Sans, measured with
matplotlib's TextPath at the element's font-size, placed by text-anchor and the baseline, then
transformed. font-family must be absent, "sans-serif" or "DejaVu Sans" (first family named);
anything else, or the font not found, -> unverifiable (reason font_unmeasurable). The font file,
its version and the matplotlib version are written to metrics.svg.text_measure.

Checks (diff kinds, all layer "svg"):
  missing_id / duplicate_id     every <g data-kind> has a unique id (decision 5)
  off_grid                      wire ends, dots, pin anchors, port and label anchors not on a grid point
                                (tolerance 1e-6 after transforms; candidate)
  pin_misaligned / pin_detached a lead's anchor is not at pin_position / its inner end is off the symbol
  label_detached / label_unreadable / leader_touches_net   see above
  missing_junction              a T (3 arms) without a dot: the branch is cut off (decision 2)
  extra_junction                a dot where only 2 arms meet or on nothing, or a dot on a crossing that
                                joins different nets (all such dots are taken out together before
                                judging, so two wrong dots do not hide each other; Codex finding 10)
  viewbox_clip                  a painted element sticks out of the viewBox
  viewbox_margin (warning)      less than 1 grid between the drawing and the viewBox edge
  + every connectivity kind of the IR layer (open, short, wrong_pin, label_mismatch, ...),
    computed from the drawn geometry with the same rebuild and compare as the IR layer.
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

from .compare import check_devices, compare, implied_bodies, missing_crossing_dots, swappable_relabel
from .geometry import plain_crossings, rebuild
from .layout import Label, Layout, Wire

TOL = 1e-6
GROUND_SYMBOL = "\x00ground"        # an unnamed ground symbol, until svg_layer names it (never a net name)
DRAWN_POLARITY = {"nmos": "n", "pmos": "p", "npn": "npn", "pnp": "pnp"}
DRAWN_TYPES = {"nmos": "mosfet", "pmos": "mosfet", "npn": "bjt", "pnp": "bjt", "resistor": "resistor",
               "capacitor": "capacitor", "inductor": "inductor", "diode": "diode", "vsource": "vsource",
               "isource": "isource", "mosfet": "mosfet", "bjt": "bjt"}
FONTS_OK = {"sans-serif", "dejavu sans"}
# ---- the supported subset (whitelist; Codex re-review round 3, decided by Zhaoting 2026-12-03) ----
# Anything outside it -> unverifiable (svg_unsupported, or font_unmeasurable for text styles), so the
# checker never guesses how an unusual construct is painted.
NOT_RENDERED = {"title", "desc", "metadata"}          # skipped with everything inside them
ELEMENTS = {"g": (), "line": ("x1", "y1", "x2", "y2"), "polyline": ("points",), "polygon": ("points",),
            "rect": ("x", "y", "width", "height", "rx", "ry"), "circle": ("cx", "cy", "r"),
            "ellipse": ("cx", "cy", "rx", "ry"), "path": ("d",), "text": ("x", "y")}
ROOT_ATTRS = ("viewBox", "width", "height", "version")
COMMON_ATTRS = ("id", "class", "transform", "style")
COLORS = {"black", "white", "red", "green", "blue", "gray", "grey", "darkgray", "darkgrey", "lightgray",
          "lightgrey", "silver", "navy", "maroon", "orange", "purple", "teal", "olive", "lime", "yellow",
          "cyan", "magenta", "fuchsia", "aqua", "brown", "darkblue", "darkred", "darkgreen"}
_LEN = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?(?:px)?$")
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
PRES = {                                               # presentation property -> value check
    "stroke": "color", "fill": "color", "stroke-width": "len", "stroke-opacity": "unit", "fill-opacity": "unit",
    "opacity": "unit", "stroke-miterlimit": "len", "font-size": "len", "font-family": "any",
    "stroke-linecap": ("butt", "round", "square"), "stroke-linejoin": ("miter", "round", "bevel"),
    "visibility": ("visible", "hidden", "collapse"), "display": ("inline", "block", "none"),
    "text-anchor": ("start", "middle", "end"), "fill-rule": ("nonzero", "evenodd"),
}
# text styles that move or reshape glyphs: only their defaults can be measured; anything else (and
# the `font` shorthand) -> font_unmeasurable
TEXT_DEFAULTS = {"font-weight": ("normal", "400"), "font-style": ("normal",), "font-stretch": ("normal",),
                 "font-variant": ("normal",), "letter-spacing": ("normal", "0", "0px"),
                 "word-spacing": ("normal", "0", "0px"), "writing-mode": ("horizontal-tb", "lr", "lr-tb"),
                 "dominant-baseline": ("auto", "alphabetic"), "alignment-baseline": ("auto", "baseline", "alphabetic"),
                 "baseline-shift": ("baseline", "0", "0px")}
PROPS = tuple(PRES) + tuple(TEXT_DEFAULTS)
INHERITED = {"stroke", "stroke-width", "fill", "visibility", "stroke-opacity", "fill-opacity", "font-size",
             "font-family", "text-anchor", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "fill-rule"}
DEFAULT_STYLE = {"stroke": "none", "stroke-width": "1", "fill": "black", "visibility": "visible",
                 "stroke-opacity": "1", "fill-opacity": "1", "font-size": "16", "font-family": None,
                 "text-anchor": "start", "stroke-linecap": "butt", "stroke-linejoin": "miter",
                 "stroke-miterlimit": "4", "fill-rule": "nonzero"}
IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


class SVGError(ValueError):
    """The SVG layer cannot be judged (-> svg_status unverifiable). reason: svg_unreadable,
    svg_unsupported or font_unmeasurable."""

    def __init__(self, message: str, reason: str = "svg_unreadable"):
        super().__init__(message)
        self.reason = reason


def _local(tag) -> str:
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _num(v: str, what: str) -> float:
    try:
        x = float(re.sub(r"px$", "", v.strip()))
    except (ValueError, AttributeError):
        raise SVGError(f"{what}={v!r} is not a number") from None
    if not math.isfinite(x):
        raise SVGError(f"{what}={v!r} is not a finite number")
    return x


def _err(kind, **kw):
    return {"type": kind, **kw}


# ---------------------------------------------------------------- transforms
def _mul(m, n):
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + c * B, b * A + d * B, a * C + c * D, b * C + d * D, a * E + c * F + e, b * E + d * F + f)


def _apply(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def _scale(m) -> float:
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


_TF = re.compile(r"\s*(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^()]*)\)\s*,?")


def _transform(text: str, eid: str):
    m, pos, text = IDENT, 0, text.strip()
    while pos < len(text):
        mt = _TF.match(text, pos)
        if not mt:
            raise SVGError(f"{eid}: transform {text!r} cannot be read")
        name = mt.group(1)
        args = [_num(v, f"{eid} transform") for v in re.split(r"[\s,]+", mt.group(2).strip()) if v]
        n = len(args)
        if name == "matrix" and n == 6:
            t = tuple(args)
        elif name == "translate" and n in (1, 2):
            t = (1, 0, 0, 1, args[0], args[1] if n == 2 else 0)
        elif name == "scale" and n in (1, 2):
            t = (args[0], 0, 0, args[1] if n == 2 else args[0], 0, 0)
        elif name == "rotate" and n in (1, 3):
            r = math.radians(args[0])
            t = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if n == 3:
                t = _mul(_mul((1, 0, 0, 1, args[1], args[2]), t), (1, 0, 0, 1, -args[1], -args[2]))
        elif name == "skewX" and n == 1:
            t = (1, 0, math.tan(math.radians(args[0])), 1, 0, 0)
        elif name == "skewY" and n == 1:
            t = (1, math.tan(math.radians(args[0])), 0, 1, 0, 0)
        else:
            raise SVGError(f"{eid}: transform {name}() with {n} argument(s) cannot be read")
        m = _mul(m, tuple(float(v) for v in t))
        pos = mt.end()
    return m


# ---------------------------------------------------------------- styles and the painted tree
def _unsupported(where: str, what: str):
    raise SVGError(f"{where}: {what} is outside the supported SVG subset", "svg_unsupported")


def _check_value(k: str, v: str, where: str) -> str:
    v = v.strip()
    if k in TEXT_DEFAULTS:
        if v.lower() not in TEXT_DEFAULTS[k]:
            raise SVGError(f"{where}: {k}={v!r}; only the default can be measured", "font_unmeasurable")
        return v
    rule = PRES[k]
    if rule == "color":
        low = v.lower()
        if low == "transparent":
            return "none"
        if low != "none" and not _HEX.match(v) and low not in COLORS:
            _unsupported(where, f"{k}={v!r}")
        return low
    if rule == "len":
        if not _LEN.match(v) or not math.isfinite(float(v.removesuffix("px"))) or float(v.removesuffix("px")) < 0:
            _unsupported(where, f"{k}={v!r}")
        return v
    if rule == "unit":
        if not _LEN.match(v) or v.endswith("px") or not 0 <= float(v) <= 1:
            _unsupported(where, f"{k}={v!r}")
        return v
    if rule == "any":
        return v
    if v.lower() not in rule:
        _unsupported(where, f"{k}={v!r}")
    return v.lower()


def _own_style(el, where: str = "?") -> dict:
    """The element's own presentation properties (attributes, then the style attribute, which wins),
    checked against the whitelist."""
    d = {}
    for k in PROPS:
        if el.get(k) is not None:
            d[k] = _check_value(k, el.get(k), where)
    seen = set()
    for part in (el.get("style") or "").split(";"):
        if not part.strip():
            continue
        if ":" not in part or "!" in part:
            _unsupported(where, f"style {part.strip()!r}")
        k, v = part.split(":", 1)
        k = k.strip().lower()
        if k == "font" or k.startswith("font-") and k not in PROPS:
            raise SVGError(f"{where}: style {k}; only the default text style can be measured", "font_unmeasurable")
        if k not in PROPS or k in seen:
            _unsupported(where, f"style property {k!r}" + (" given twice" if k in seen else ""))
        seen.add(k)
        d[k] = _check_value(k, v, where)
    return d


def _check_element(el, root, where: str) -> None:
    tag = _local(el.tag)
    if el is root:
        allowed = ROOT_ATTRS
    elif tag in ELEMENTS:
        allowed = ELEMENTS[tag]
    else:
        _unsupported(where, f"<{tag}>")
    for k, v in el.attrib.items():
        if k in COMMON_ATTRS or k in PROPS or k in allowed or (k.startswith("data-") and "}" not in k):
            continue
        if k == "font" or k.startswith("font-"):
            raise SVGError(f"{where}: {k}; only the default text style can be measured", "font_unmeasurable")
        _unsupported(where, f"attribute {k}={v!r} on <{tag}>")
    if tag == "rect":
        for k in ("rx", "ry"):
            if el.get(k) is not None and _num(el.get(k), f"{where} {k}") != 0:
                _unsupported(where, "a rounded <rect>")
    if el is root:
        for k in ("width", "height"):
            v = (el.get(k) or "").strip()
            if not v or v == "100%":
                continue
            if not _LEN.match(v):
                _unsupported(where, f"root {k}={v!r}")
            if _num(v, k) <= 0:
                raise SVGError(f"root {k}={v!r}: nothing is rendered")


class _Ctx:
    __slots__ = ("ctm", "style", "shown", "opacity", "eid")

    def __init__(self, ctm, style, shown, opacity, eid):
        self.ctm, self.style, self.shown, self.opacity, self.eid = ctm, style, shown, opacity, eid

    def stroke_visible(self) -> bool:
        s = self.style
        return (s["stroke"] not in (None, "none", "transparent") and self.opacity > 0
                and _num(s["stroke-opacity"], "stroke-opacity") > 0 and self.stroke_width() > 0)

    def fill_visible(self) -> bool:
        s = self.style
        return (s["fill"] not in (None, "none", "transparent") and self.opacity > 0
                and _num(s["fill-opacity"], "fill-opacity") > 0)

    def stroke_width(self) -> float:
        return _num(self.style["stroke-width"], f"{self.eid} stroke-width") * _scale(self.ctm)


def _walk(root) -> dict:
    """element -> _Ctx for every rendered element. Raises SVGError on unsupported features."""
    out = {}

    def go(el, ctm, inherited, shown, opacity, eid):
        tag = _local(el.tag)
        if tag in NOT_RENDERED:
            return
        here = el.get("id") or eid
        _check_element(el, root, here)
        own = _own_style(el, here)
        if el.get("transform"):
            ctm = _mul(ctm, _transform(el.get("transform"), here))
        style = dict(inherited)
        style.update({k: v for k, v in own.items() if k in INHERITED or k in TEXT_DEFAULTS})
        if own.get("display") == "none":
            shown = False
        if own.get("opacity") is not None:
            opacity *= _num(own["opacity"], f"{here} opacity")
        vis = style.get("visibility") not in ("hidden", "collapse")
        out[el] = _Ctx(ctm, style, shown and vis, opacity, here)
        for child in el:
            go(child, ctm, style, shown, opacity, here)

    if root.get("transform"):
        raise SVGError("a transform on the root <svg> is not supported", "svg_unsupported")
    go(root, IDENT, DEFAULT_STYLE, True, 1.0, "svg")
    return out


# ---------------------------------------------------------------- text extent (DejaVu Sans)
_FONT = None


def font_info() -> dict:
    """The text-measuring baseline; raises SVGError(font_unmeasurable) when it is not available."""
    global _FONT
    if _FONT is None:
        try:
            import matplotlib
            from matplotlib import font_manager
            from matplotlib.ft2font import FT2Font
            path = font_manager.findfont(font_manager.FontProperties(family="DejaVu Sans"),
                                         fallback_to_default=False)
            ft = FT2Font(path)
            if ft.family_name != "DejaVu Sans":
                raise ValueError(f"found {ft.family_name!r}")
            version = ft.get_sfnt().get((1, 0, 0, 5), b"").decode("latin-1")
            _FONT = {"font": "DejaVu Sans", "file": path.rsplit("/", 1)[-1], "font_version": version,
                     "tool": "matplotlib.textpath.TextPath (glyph ink box)",
                     "tool_version": f"matplotlib {matplotlib.__version__}", "_path": path}
        except Exception as e:                        # noqa: BLE001 - any failure = cannot measure
            raise SVGError(f"text cannot be measured with DejaVu Sans: {e}", "font_unmeasurable") from None
    return _FONT


def _text_box(el, cx: _Ctx, notes: dict | None = None):
    """Painted box (root units) of one <text>, or None if nothing is painted. notes["assumed"]
    collects texts whose font-family is absent or generic (measured as DejaVu Sans, not confirmed)."""
    s = (el.text or "").strip()
    stroked = cx.stroke_visible()
    if not s or not (cx.fill_visible() or stroked):
        return None
    for k, ok in TEXT_DEFAULTS.items():
        v = cx.style.get(k)
        if v is not None and v.strip().lower() not in ok:
            raise SVGError(f"{cx.eid}: {k}={v!r}; only the default can be measured", "font_unmeasurable")
    fam = cx.style.get("font-family")
    first = (fam or "sans-serif").split(",")[0].strip().strip("'\"").lower()
    if first not in FONTS_OK:
        raise SVGError(f"{cx.eid}: font-family {fam!r}; only DejaVu Sans can be measured", "font_unmeasurable")
    if first != "dejavu sans" and notes is not None:
        notes.setdefault("assumed", set()).add(cx.eid)
    fs = _num(cx.style["font-size"], f"{cx.eid} font-size")
    if fs <= 0:
        return None
    path = font_info()["_path"]          # font_unmeasurable if matplotlib or the font is missing
    from matplotlib import font_manager
    from matplotlib.textpath import TextPath, TextToPath
    prop = font_manager.FontProperties(fname=path, size=fs)
    ink = TextPath((0, 0), el.text, size=fs, prop=prop).get_extents()
    adv = TextToPath().get_text_width_height_descent(el.text, prop, ismath=False)[0]
    x, y = _num(el.get("x", "0"), f"{cx.eid} x"), _num(el.get("y", "0"), f"{cx.eid} y")
    shift = {"start": 0.0, "middle": adv / 2, "end": adv}.get(cx.style.get("text-anchor") or "start", 0.0)
    corners = [(x - shift + ink.x0, y - ink.y1), (x - shift + ink.x1, y - ink.y1),
               (x - shift + ink.x0, y - ink.y0), (x - shift + ink.x1, y - ink.y0)]
    pts = [_apply(cx.ctm, *p) for p in corners]
    hw = cx.stroke_width() / 2 * 1.5 if stroked else 0.0    # a stroked glyph grows (miter joins: rough)
    return (min(p[0] for p in pts) - hw, min(p[1] for p in pts) - hw,
            max(p[0] for p in pts) + hw, max(p[1] for p in pts) + hw)


# ---------------------------------------------------------------- path data
_PATH_TOKEN = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_PATH_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_ARGS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}


def _path_tokens(d: str, eid: str) -> list[str]:
    """Strict tokens of path data: a command letter, or a number; numbers separated by white space
    and at most one comma (no ",," and no comma next to a command), as the SVG grammar says."""
    toks, i, n, prev = [], 0, len(d), None          # prev: "cmd" | "num" | "comma"
    while i < n:
        c = d[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == ",":
            if prev != "num":
                raise SVGError(f"{eid}: path data {d[:40]!r} has a misplaced comma")
            prev, i = "comma", i + 1
            continue
        if c.isalpha() and c in "MmLlHhVvCcSsQqTtAaZz":
            if prev == "comma":
                raise SVGError(f"{eid}: path data {d[:40]!r} has a misplaced comma")
            toks.append(c)
            prev, i = "cmd", i + 1
            continue
        m = _PATH_NUM.match(d, i)
        if not m:
            raise SVGError(f"{eid}: path data {d[:40]!r} has characters that are not path syntax")
        toks.append(m.group(0))
        prev, i = "num", m.end()
    if prev == "comma":
        raise SVGError(f"{eid}: path data {d[:40]!r} ends with a comma")
    return toks


def _path(d: str, eid: str):
    """(polylines of local points sampled along the path, straight-only?)"""
    toks = _path_tokens(d or "", eid)
    if toks and toks[0] not in ("M", "m"):
        raise SVGError(f"{eid}: path data must start with M or m")     # round 4, finding 5
    out, cur, start, straight = [], None, (0.0, 0.0), True
    x = y = 0.0
    i, cmd, last_ctrl = 0, None, None
    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                if cur:
                    cur.append(start)
                x, y = start
                cur = None
                if i < len(toks) and not toks[i].isalpha():
                    raise SVGError(f"{eid}: path data has numbers after Z without a command")
                continue
        if cmd is None:
            raise SVGError(f"{eid}: path data does not start with a command")
        n = _ARGS[cmd.upper()]
        if i + n > len(toks) or any(t.isalpha() for t in toks[i:i + n]):
            raise SVGError(f"{eid}: path data {d[:40]!r} cannot be read")
        a = [float(t) for t in toks[i:i + n]]
        if not all(math.isfinite(v) for v in a):
            raise SVGError(f"{eid}: path data has a number that is not finite")
        i += n
        rel = cmd.islower()
        C = cmd.upper()
        if C == "M":
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
            cur = [(x, y)]
            out.append(cur)
            start = (x, y)
            cmd = "l" if rel else "L"
            continue
        if cur is None:
            cur = [(x, y)]
            out.append(cur)
        if C == "L":
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
            cur.append((x, y))
        elif C == "H":
            x = x + a[0] if rel else a[0]
            cur.append((x, y))
        elif C == "V":
            y = y + a[0] if rel else a[0]
            cur.append((x, y))
        else:
            straight = False
            ox, oy = (x, y) if rel else (0.0, 0.0)
            if C in "CSQT":
                if C == "C":
                    ctrl = [(x, y), (ox + a[0], oy + a[1]), (ox + a[2], oy + a[3]), (ox + a[4], oy + a[5])]
                elif C == "S":
                    p1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl else (x, y)
                    ctrl = [(x, y), p1, (ox + a[0], oy + a[1]), (ox + a[2], oy + a[3])]
                elif C == "Q":
                    ctrl = [(x, y), (ox + a[0], oy + a[1]), (ox + a[2], oy + a[3])]
                else:
                    p1 = (2 * x - last_ctrl[0], 2 * y - last_ctrl[1]) if last_ctrl else (x, y)
                    ctrl = [(x, y), p1, (ox + a[0], oy + a[1])]
                for k in range(1, 33):
                    t = k / 32
                    pts = ctrl
                    while len(pts) > 1:
                        pts = [((1 - t) * p[0] + t * q[0], (1 - t) * p[1] + t * q[1]) for p, q in zip(pts, pts[1:])]
                    cur.append(pts[0])
                last_ctrl = ctrl[-2]
                x, y = ctrl[-1]
                continue
            # arc: endpoint -> centre parametrisation (SVG 1.1 F.6.5), sampled
            rx, ry, phi, large, sweep = abs(a[0]), abs(a[1]), math.radians(a[2]), a[3] != 0, a[4] != 0
            x2, y2 = (ox + a[5], oy + a[6])
            if rx == 0 or ry == 0 or (x2, y2) == (x, y):
                cur.append((x2, y2))
            else:
                cp, sp = math.cos(phi), math.sin(phi)
                dx, dy = (x - x2) / 2, (y - y2) / 2
                x1p, y1p = cp * dx + sp * dy, -sp * dx + cp * dy
                lam = x1p ** 2 / rx ** 2 + y1p ** 2 / ry ** 2
                if lam > 1:
                    rx, ry = rx * math.sqrt(lam), ry * math.sqrt(lam)
                num = rx ** 2 * ry ** 2 - rx ** 2 * y1p ** 2 - ry ** 2 * x1p ** 2
                den = rx ** 2 * y1p ** 2 + ry ** 2 * x1p ** 2
                co = math.sqrt(max(0.0, num / den)) * (-1 if large == sweep else 1)
                cxp, cyp = co * rx * y1p / ry, -co * ry * x1p / rx
                ccx, ccy = cp * cxp - sp * cyp + (x + x2) / 2, sp * cxp + cp * cyp + (y + y2) / 2

                def ang(u, v):
                    return math.atan2(v[1], v[0]) - math.atan2(u[1], u[0])
                t1 = math.atan2((y1p - cyp) / ry, (x1p - cxp) / rx)
                dt = ang(((x1p - cxp) / rx, (y1p - cyp) / ry), ((-x1p - cxp) / rx, (-y1p - cyp) / ry))
                if sweep and dt < 0:
                    dt += 2 * math.pi
                elif not sweep and dt > 0:
                    dt -= 2 * math.pi
                for k in range(1, 65):
                    t = t1 + dt * k / 64
                    px, py = rx * math.cos(t), ry * math.sin(t)
                    cur.append((cp * px - sp * py + ccx, sp * px + cp * py + ccy))
            x, y = x2, y2
        last_ctrl = None
    return out, straight


# ---------------------------------------------------------------- reading
class _Drawing:
    def __init__(self, text: str, grid: float | None = None):
        try:
            self.root = ET.fromstring(text)
        except ET.ParseError as e:
            raise SVGError(f"not XML: {e}") from None
        if _local(self.root.tag) != "svg":
            raise SVGError("root element is not <svg>")
        vb = self.root.get("viewBox")
        if vb is None:
            raise SVGError("no viewBox")
        parts = [v for v in vb.replace(",", " ").split()]
        if len(parts) != 4:
            raise SVGError(f"viewBox {vb!r} is not 4 numbers")
        x, y, w, h = (_num(v, "viewBox") for v in parts)
        if w <= 0 or h <= 0:
            raise SVGError(f"viewBox {vb!r} has no area")
        self.viewbox = (x, y, x + w, y + h)
        self.errors: list[dict] = []
        self.warnings: list[dict] = []
        own = self.root.get("data-grid")
        g = _num(own, "data-grid") if own is not None else None
        if g is not None and g <= 0:
            raise SVGError(f"data-grid={own!r} must be positive")
        # the Layout's grid wins; the SVG's own data-grid must agree with it (Codex re-review, finding 9)
        self.grid = float(grid or g or 10)
        if grid and g is not None and abs(g - grid) > TOL:
            self.errors.append(_err("grid_mismatch", expected=grid, actual=g,
                                    message=f"data-grid={g:g}, but the layout's grid is {grid:g}"))
        self.ctx = _walk(self.root)
        self.notes: dict = {}
        self.consumed: set = set()                 # elements a reader actually used (round 5, finding 1)
        self.groups = [g for g in self.root.iter() if _local(g.tag) == "g" and g.get("data-kind") and g in self.ctx]
        # one role per element: no data-kind group inside another, and a label-leader only as a direct
        # <line> child of a label or ground group (Codex re-review round 5, findings 1 and plan point 1)
        parent = {c: q for q in self.root.iter() for c in q}
        for g in self.groups:
            up = parent.get(g)
            while up is not None:
                if _local(up.tag) == "g" and up.get("data-kind"):
                    _unsupported(g.get("id") or "?", "a data-kind group inside another data-kind group")
                up = parent.get(up)
        for el in self.root.iter():
            if el.get("data-kind") == "label-leader":
                up = parent.get(el)
                if _local(el.tag) != "line" or up is None or up.get("data-kind") not in ("label", "ground"):
                    _unsupported(el.get("id") or (up.get("id") if up is not None else "?"),
                                 "data-kind=label-leader outside a label or ground group")

    def grid_point(self, x: float, y: float, eid: str) -> tuple[int, int]:
        """x, y in root units -> grid point (off_grid if not on one). The tolerance is 1e-6 in root
        user units, not in grid units (Yaohui question 1; candidate)."""
        gx, gy = x / self.grid, y / self.grid
        if not (math.isfinite(gx) and math.isfinite(gy)) or abs(gx) > 1e9 or abs(gy) > 1e9:
            raise SVGError(f"{eid}: point ({x:g}, {y:g}) is out of range")
        rx, ry = round(gx), round(gy)
        if abs(x - rx * self.grid) > TOL or abs(y - ry * self.grid) > TOL:
            self.errors.append(_err("off_grid", at=[round(gx, 3), round(gy, 3)], element_ids=[eid],
                                    message=f"{eid}: point ({x:g}, {y:g}) is not on a grid point"))
        return (rx, ry)

    def shown(self, el) -> _Ctx | None:
        cx = self.ctx.get(el)
        return cx if cx is not None and cx.shown and cx.opacity > 0 else None

    def segments(self, g, eid, kind):
        """Visible straight segments directly in the group, root units: [(x1, y1, x2, y2)]."""
        out = []
        for el in g:
            tag, cx = _local(el.tag), self.shown(el)
            if cx is None or el.get("data-kind") == "label-leader":
                continue
            if tag in ("line", "polyline", "path") and not cx.stroke_visible():
                continue
            if tag == "line":
                p = [(_num(el.get(k, "0"), f"{eid} {k}"), _num(el.get(k2, "0"), f"{eid} {k2}"))
                     for k, k2 in (("x1", "y1"), ("x2", "y2"))]
                lines = [p]
            elif tag == "polyline":
                nums = [_num(v, f"{eid} points") for v in re.split(r"[\s,]+", (el.get("points") or "").strip()) if v]
                if len(nums) % 2:
                    raise SVGError(f"{eid}: polyline points are not pairs")
                lines = [list(zip(nums[0::2], nums[1::2]))]
            elif tag == "path":
                lines, straight = _path(el.get("d"), eid)
                if not straight:
                    raise SVGError(f"{eid}: a curved <path> in a {kind} cannot be read as wires", "svg_unsupported")
            elif tag in ("text", "circle", "rect", "ellipse", "polygon") and kind != "pin":
                continue                                # handled (or ignored) by the caller
            else:
                if tag in ("g", "a"):
                    raise SVGError(f"{eid}: nested groups inside a {kind} are not supported", "svg_unsupported")
                continue
            for pts in lines:
                pts = [_apply(cx.ctm, *p) for p in pts]
                out += [(a[0], a[1], b[0], b[1]) for a, b in zip(pts, pts[1:]) if a != b]
            self.consumed.add(el)
        return out

    def texts(self, g):
        out = []
        for el in g:
            cx = self.shown(el)
            if _local(el.tag) == "text" and cx is not None:
                box = _text_box(el, cx, self.notes)
                if box is not None:
                    out.append((el.text.strip(), box))
        return out

    def circles(self, g, eid):
        """Visible circles directly in the group: [(cx, cy) root units]."""
        out = []
        for el in g:
            cx = self.shown(el)
            if _local(el.tag) != "circle" or cx is None:
                continue
            r = _num(el.get("r", "0"), f"{eid} r")
            if r <= 0 or not (cx.fill_visible() or cx.stroke_visible()):
                continue
            out.append(_apply(cx.ctm, _num(el.get("cx", "0"), f"{eid} cx"), _num(el.get("cy", "0"), f"{eid} cy")))
            self.consumed.add(el)
        return out

    def _geometry(self, el, cx):
        """(polylines, closed?, filled?, half stroke width) of one painted element in local units,
        or None. Text is handled apart."""
        tag, eid = _local(el.tag), cx.eid
        stroked, filled = cx.stroke_visible(), cx.fill_visible()
        if tag == "line" and stroked:
            return [[(_num(el.get("x1", "0"), f"{eid} x1"), _num(el.get("y1", "0"), f"{eid} y1")),
                     (_num(el.get("x2", "0"), f"{eid} x2"), _num(el.get("y2", "0"), f"{eid} y2"))]], False, False
        if tag in ("polyline", "polygon") and (stroked or (tag == "polygon" and filled)):
            nums = [_num(v, f"{eid} points") for v in re.split(r"[\s,]+", (el.get("points") or "").strip()) if v]
            if len(nums) % 2:
                raise SVGError(f"{eid}: points are not pairs")
            if len(nums) < 4:
                return None                             # fewer than 2 points: nothing is drawn
            return [list(zip(nums[0::2], nums[1::2]))], tag == "polygon", tag == "polygon" and filled
        if tag == "path" and (stroked or filled):
            lines = [ln for ln in _path(el.get("d"), eid)[0] if ln]
            return (lines, False, filled) if lines else None
        if tag == "rect" and (stroked or filled):
            x, y = _num(el.get("x", "0"), f"{eid} x"), _num(el.get("y", "0"), f"{eid} y")
            w, h = _num(el.get("width", "0"), f"{eid} width"), _num(el.get("height", "0"), f"{eid} height")
            if w > 0 and h > 0:
                return [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]], True, filled
        if tag in ("circle", "ellipse") and (stroked or filled):
            c = (_num(el.get("cx", "0"), f"{eid} cx"), _num(el.get("cy", "0"), f"{eid} cy"))
            rx = _num(el.get("r", el.get("rx", "0")), f"{eid} r")
            ry = _num(el.get("r", el.get("ry", "0")), f"{eid} r")
            if rx > 0 and ry > 0:
                return [[(c[0] + rx * math.cos(k * math.pi / 32), c[1] + ry * math.sin(k * math.pi / 32))
                         for k in range(64)]], True, filled
        return None

    def element_box(self, el):
        """Painted extent of one element (not its children) in root units, or None. The stroke
        outline is built in the element's own units (each segment's two sides, the caps, the miter
        tips that stay within stroke-miterlimit) and then transformed, so the box is exact for straight
        pieces under any affine transform (Codex re-review rounds 2-3, findings 2 and 6)."""
        cx = self.shown(el)
        if cx is None:
            return None
        if _local(el.tag) == "text":
            return _text_box(el, cx, self.notes)
        geo = self._geometry(el, cx)
        if geo is None:
            return None
        lines, closed, _ = geo
        hw = _num(cx.style["stroke-width"], f"{cx.eid} stroke-width") / 2 if cx.stroke_visible() else 0.0
        cap = cx.style.get("stroke-linecap") or "butt"
        join = cx.style.get("stroke-linejoin") or "miter"
        limit = _num(cx.style.get("stroke-miterlimit") or "4", f"{cx.eid} stroke-miterlimit")
        out = []
        for raw in lines:
            pts = [q for k, q in enumerate(raw) if k == 0 or q != raw[k - 1]]
            if closed and len(pts) > 1 and pts[0] == pts[-1]:
                pts = pts[:-1]
            out += pts
            if not hw or not pts:
                continue
            if len(pts) == 1:
                if cap != "butt":
                    out += [(pts[0][0] + dx, pts[0][1] + dy) for dx in (-hw, hw) for dy in (-hw, hw)]
                continue
            ring = pts + pts[:1] if closed else pts
            dirs = []
            for u, v in zip(ring, ring[1:]):
                L = math.dist(u, v)
                t = ((v[0] - u[0]) / L, (v[1] - u[1]) / L)
                nrm = (-t[1] * hw, t[0] * hw)
                out += [(u[0] + nrm[0], u[1] + nrm[1]), (u[0] - nrm[0], u[1] - nrm[1]),
                        (v[0] + nrm[0], v[1] + nrm[1]), (v[0] - nrm[0], v[1] - nrm[1])]
                dirs.append(t)
            if not closed:                                        # caps at the two open ends
                for end, t in ((ring[0], (-dirs[0][0], -dirs[0][1])), (ring[-1], dirs[-1])):
                    if cap == "square":
                        out += [(end[0] + t[0] * hw - t[1] * s_, end[1] + t[1] * hw + t[0] * s_) for s_ in (-hw, hw)]
                    elif cap == "round":
                        out += [(end[0] + dx, end[1] + dy) for dx in (-hw, hw) for dy in (-hw, hw)]
            joins = range(len(dirs)) if closed else range(1, len(dirs))
            for k in joins:
                t1, t2, v = dirs[k - 1], dirs[k], ring[k]
                if join == "round":
                    out += [(v[0] + dx, v[1] + dy) for dx in (-hw, hw) for dy in (-hw, hw)]
                    continue
                if join != "miter":
                    continue                                      # bevel: the side points cover it
                cos = max(-1.0, min(1.0, -(t1[0] * t2[0] + t1[1] * t2[1])))
                half = math.acos(cos) / 2                         # half the angle at the corner
                if half < 1e-9 or 1 / math.sin(half) > limit:
                    continue                                      # beyond the limit: drawn as a bevel
                bx, by = t1[0] - t2[0], t1[1] - t2[1]             # outward bisector
                nb = math.hypot(bx, by)
                if nb < 1e-12:
                    continue                                      # straight on: no corner
                r = hw / math.sin(half)
                out.append((v[0] + bx / nb * r, v[1] + by / nb * r))
        if not out:
            return None
        pts = [_apply(cx.ctm, *q) for q in out]
        return (min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts))

    def shapes(self, g):
        """What a group actually paints, in root units: (segments [(p, q, half width)], areas enclosed
        by closed outlines [[points]], text boxes). For pin contact (Codex re-review, finding 3)."""
        segs, polys, boxes = [], [], []
        for el in g.iter():
            cx = self.shown(el)
            if cx is None:
                continue
            if _local(el.tag) == "text":
                box = _text_box(el, cx, self.notes)
                if box is not None:
                    boxes.append(box)
                continue
            geo = self._geometry(el, cx)
            if geo is None:
                continue
            lines, closed, filled = geo
            hw = cx.stroke_width() / 2 if cx.stroke_visible() else 0.0
            for line in lines:
                pts = [_apply(cx.ctm, *q) for q in line]
                ring = pts + pts[:1] if closed else pts
                segs += [(u, v, hw) for u, v in zip(ring, ring[1:])]
                # the area a closed outline encloses is part of the symbol, filled or not (a lead may
                # start inside a box); separate shapes do not cover the space between them
                # a filled path is closed implicitly for its fill (Codex re-review round 3, finding 2)
                if (closed or filled or (len(pts) >= 4 and math.dist(pts[0], pts[-1]) <= TOL)) and len(pts) >= 3:
                    polys.append(pts)
        return segs, polys, boxes

    def painted_box(self, g):
        """Painted extent of one group in root units, or None if nothing in it is painted."""
        boxes = [b for el in g.iter() if (b := self.element_box(el)) is not None]
        if not boxes:
            return None
        return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _seg_dist(p, u, v) -> float:
    dx, dy = v[0] - u[0], v[1] - u[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - u[0]) * dx + (p[1] - u[1]) * dy) / L))
    return math.hypot(p[0] - u[0] - t * dx, p[1] - u[1] - t * dy)


def _inside(p, poly) -> bool:
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _touches_shapes(p, shapes, tol) -> bool:
    segs, polys, boxes = shapes
    return any(_seg_dist(p, u, v) <= hw + tol for u, v, hw in segs) or any(_inside(p, q) for q in polys) \
        or any(_box_dist(b, *p) <= tol for b in boxes)


def _pieces(segs) -> list[int]:
    """Index of the touching piece each segment (root units) belongs to."""
    parent = list(range(len(segs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, a in enumerate(segs):
        for j in range(i + 1, len(segs)):
            b = segs[j]
            if min(_seg_dist(p, b[:2], b[2:]) for p in (a[:2], a[2:])) <= TOL or \
                    min(_seg_dist(p, a[:2], a[2:]) for p in (b[:2], b[2:])) <= TOL:
                parent[find(i)] = find(j)
    return [find(i) for i in range(len(segs))]


def _box_dist(box, x1, y1, x2=None, y2=None) -> float:
    """Distance from a box to a point or a segment (root units)."""
    if x2 is None:
        x2, y2 = x1, y1
    best = math.inf
    for k in range(33):
        t = k / 32
        px, py = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
        dx = max(box[0] - px, 0, px - box[2])
        dy = max(box[1] - py, 0, py - box[3])
        best = min(best, math.hypot(dx, dy))
    return best


def _segseg_dist(p, q, a, b) -> float:
    if _seg_touch_f(p, q, a, b):
        return 0.0
    return min(_seg_dist(p, a, b), _seg_dist(q, a, b), _seg_dist(a, p, q), _seg_dist(b, p, q))


def _seg_touch_f(p, q, a, b) -> bool:
    def orient(u, v, w):
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    d1, d2, d3, d4 = orient(p, q, a), orient(p, q, b), orient(a, b, p), orient(a, b, q)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0


def _roleless_must_not_touch(dr, wires, dots, points) -> None:
    G = dr.grid
    elec = [((w.a[0] * G, w.a[1] * G), (w.b[0] * G, w.b[1] * G)) for w in wires]
    elec += [((x * G, y * G), (x * G, y * G)) for x, y in [*dots, *points]]
    if not elec:
        return
    parent = {c: p for p in dr.root.iter() for c in p}

    def kind_of(el):
        while el is not None:
            if _local(el.tag) == "g" and el.get("data-kind"):
                return el.get("data-kind")
            el = parent.get(el)
        return None
    for el in dr.root.iter():
        tag = _local(el.tag)
        if tag in ("svg", "g", "text") or dr.shown(el) is None or el in dr.consumed:
            continue                                     # text never conducts; consumed = read
        kind = kind_of(el)
        cx = dr.ctx[el]
        geo = dr._geometry(el, cx)
        if geo is None:
            continue
        lines, closed, filled = geo
        hw = cx.stroke_width() / 2 if cx.stroke_visible() else 0.0
        for line in lines:
            if not line:
                continue
            pts = [_apply(cx.ctm, *q) for q in line]
            ring = pts + pts[:1] if closed else pts
            segs = list(zip(ring, ring[1:])) or [(pts[0], pts[0])]
            hit = any(_segseg_dist(u, v, a, b) <= hw + TOL for u, v in segs for a, b in elec)
            if not hit and filled and len(pts) >= 3:          # an unfilled outline paints nothing inside
                hit = any(_inside(a, pts) for a, _ in elec)
            if hit:
                raise SVGError(f"{cx.eid}: a painted <{tag}> with no electrical role "
                               f"({'outside any data-kind group' if kind is None else f'in a {kind} group'}) "
                               f"touches the circuit", "svg_unsupported")


def read_svg(text: str, layout: Layout):
    """SVG -> (drawn Layout, errors, warnings, label leaders, visible pin leads). layout is the verifier's Layout
    (pin positions after placement), used to check pin anchors."""
    dr = _Drawing(text, getattr(layout, "grid", None))
    errors, warnings = dr.errors, dr.warnings
    ids: dict[str, int] = {}
    for g in dr.groups:
        if not g.get("id"):
            errors.append(_err("missing_id", message=f"a <g data-kind={g.get('data-kind')!r}> has no id"))
    for el in dr.root.iter():                       # every id in the document is unique (decision 5)
        if el.get("id"):
            ids[el.get("id")] = ids.get(el.get("id"), 0) + 1
    for eid, k in sorted(ids.items()):
        if k > 1:
            errors.append(_err("duplicate_id", element_ids=[eid], message=f"id {eid!r} is used {k} times"))

    wires: list[Wire] = []
    junctions: set = set()
    labels: list[Label] = []
    leaders: list[tuple] = []                       # (label id, anchor grid point, far end grid coords)
    devices: dict[str, dict] = {}
    expected = {(dev, pin): at for dev, d in layout.devices.items() for pin, at in d["pins"].items()}
    leads = []                                      # (dev, pin, eid, (x1, y1, x2, y2))
    symbol_box: dict[str, tuple] = {}
    symbol_shapes: dict[str, list] = {}
    G = dr.grid
    # internal wire keys: one per drawn segment, never equal to another element's id or to another
    # key, so two separate drawn wires can never be read as one (Codex re-review, finding 1)
    used = set(ids)

    def key(eid, k, n):
        base = eid if n == 1 else f"{eid}#{k}"
        out, j = base, 1
        while out in used:
            out, j = f"{base}~{j}", j + 1
        used.add(out)
        return out

    for g in dr.groups:
        kind, eid = g.get("data-kind"), g.get("id") or "?"
        if dr.shown(g) is None:
            continue                                # hidden group: not drawn
        if kind in ("wire", "rail"):
            segs = dr.segments(g, eid, kind)
            for k, (x1, y1, x2, y2) in enumerate(segs):
                a, b = dr.grid_point(x1, y1, eid), dr.grid_point(x2, y2, eid)
                wires.append(Wire(key(eid, k, len(segs)), a, b))
            if kind == "rail":
                texts = dr.texts(g)
                if segs and texts:
                    name, box = texts[0]
                    near = [i for i, sg in enumerate(segs) if _box_dist(box, *sg) <= G + TOL]
                    comps = _pieces(segs)
                    if not near:
                        errors.append(_err("label_detached", element_ids=[eid], label=name,
                                           message=f"{eid}: the rail's text {name!r} is more than 1 grid from its line"))
                    elif len({comps[i] for i in near}) > 1:
                        # the text sits by two drawn pieces that do not touch: which one it names is unclear
                        errors.append(_err("label_unreadable", element_ids=[eid], label=name,
                                           message=f"{eid}: the rail's text {name!r} is near two separate pieces "
                                                   f"of the rail; it names neither for sure"))
                    else:
                        sg = segs[near[0]]
                        labels.append(Label(name, dr.grid_point(sg[0], sg[1], eid)))
        elif kind == "junction":
            for x, y in dr.circles(g, eid):
                junctions.add(dr.grid_point(x, y, eid))
        elif kind == "port":
            cs, ts = dr.circles(g, eid), dr.texts(g)
            if not cs or not ts:
                errors.append(_err("label_unreadable", element_ids=[eid],
                                   message=f"{eid}: a port needs a visible <circle> anchor and visible <text>"))
            elif _box_dist(ts[0][1], *cs[0]) > G + TOL:
                errors.append(_err("label_detached", element_ids=[eid], label=ts[0][0],
                                   message=f"{eid}: the port's text {ts[0][0]!r} is more than 1 grid from its anchor"))
            else:
                labels.append(Label(ts[0][0], dr.grid_point(*cs[0], eid)))
        elif kind == "label":
            ts, cs = dr.texts(g), dr.circles(g, eid)
            lead, lead_els = [], []
            for el in g:
                cx = dr.shown(el)
                if _local(el.tag) == "line" and el.get("data-kind") == "label-leader" and cx is not None \
                        and cx.stroke_visible():
                    lead_els.append(el)
                    lead.append((_apply(cx.ctm, _num(el.get("x1", "0"), "x1"), _num(el.get("y1", "0"), "y1")),
                                 _apply(cx.ctm, _num(el.get("x2", "0"), "x2"), _num(el.get("y2", "0"), "y2"))))
            # every path below either accepts the label (its leader then passes the touch check in
            # svg_layer) or reports an error, so the leaders are read here either way
            dr.consumed.update(lead_els)
            if len(lead) > 1:
                errors.append(_err("label_unreadable", element_ids=[eid],
                                   message=f"{eid}: a label has {len(lead)} visible leaders; it may have one"))
                continue
            starts = [c for c in cs] + [s for s, _ in lead]
            if not ts or not starts:
                errors.append(_err("label_unreadable", element_ids=[eid],
                                   message=f"{eid}: a label needs visible <text> and an anchor "
                                           f"(a <circle> marker or a label-leader line)"))
                continue
            if any(abs(s[0] - starts[0][0]) > TOL or abs(s[1] - starts[0][1]) > TOL for s in starts[1:]):
                errors.append(_err("label_unreadable", element_ids=[eid],
                                   message=f"{eid}: the label's marker and leader start at different points"))
                continue
            anchor = [dr.grid_point(*st, eid) for st in starts][0]   # each one is checked for off_grid
            far = lead[0][1] if lead else starts[0]
            name, box = ts[0]
            if _box_dist(box, *far) > G + TOL:
                errors.append(_err("label_detached", element_ids=[eid], label=name,
                                   message=f"{eid}: the label's text {name!r} is more than 1 grid from "
                                           f"{'its leader' if lead else 'its anchor'}"))
                continue
            labels.append(Label(name, anchor))
            if lead:
                leaders.append((eid, anchor, (lead[0][1][0] / G, lead[0][1][1] / G)))
        elif kind == "ground":
            lead, lead_els = [], []
            for el in g:
                cx = dr.shown(el)
                if _local(el.tag) == "line" and el.get("data-kind") == "label-leader" and cx is not None \
                        and cx.stroke_visible():
                    lead_els.append(el)
                    lead.append((_apply(cx.ctm, _num(el.get("x1", "0"), "x1"), _num(el.get("y1", "0"), "y1")),
                                 _apply(cx.ctm, _num(el.get("x2", "0"), "x2"), _num(el.get("y2", "0"), "y2"))))
            bars = [el for el in g if _local(el.tag) == "line" and el not in lead_els and dr.shown(el) is not None]
            dr.consumed.update(lead_els)            # the bars stay unread: they must not touch the circuit
            if len(lead) != 1 or not bars:
                errors.append(_err("label_unreadable", element_ids=[eid],
                                   message=f"{eid}: a ground symbol needs one label-leader line and its bars"))
                continue
            anchor = dr.grid_point(*lead[0][0], eid)
            labels.append(Label(GROUND_SYMBOL, anchor))
            leaders.append((eid, anchor, (lead[0][1][0] / G, lead[0][1][1] / G)))
        elif kind == "device":
            dev = g.get("data-device")
            box = dr.painted_box(g)
            if dev and box is not None:                 # nothing painted: not drawn
                dtype = (g.get("data-type") or "").lower()
                if dtype not in DRAWN_TYPES:
                    _unsupported(eid, f"device data-type={g.get('data-type')!r} (must be one of "
                                      f"{sorted(DRAWN_TYPES)})")
                if dev in devices:
                    _unsupported(eid, f"a second drawn device group for {dev}")
                dr.consumed.update(el for el in g.iter() if el is not g)   # the symbol's own shapes
                devices.setdefault(dev, {"type": DRAWN_TYPES.get(dtype), "polarity": DRAWN_POLARITY.get(dtype),
                                         "body": "drawn", "pins": {}, "ids": []})["ids"].append(eid)
                sh = dr.shapes(g)
                old_sh = symbol_shapes.get(dev, ([], [], []))
                symbol_shapes[dev] = tuple(a + b for a, b in zip(old_sh, sh))
                old = symbol_box.get(dev)
                symbol_box[dev] = box if old is None else (min(old[0], box[0]), min(old[1], box[1]),
                                                           max(old[2], box[2]), max(old[3], box[3]))
        elif kind == "pin":
            dev, pin = g.get("data-device"), (g.get("data-pin") or "").lower()
            segs = dr.segments(g, eid, kind)
            if not dev or not pin or len(segs) != 1:
                errors.append(_err("pin_unreadable", element_ids=[eid],
                                   message=f"{eid}: a pin needs data-device, data-pin and one visible lead line"))
                continue
            leads.append((dev, pin, eid, segs[0]))

    # pin anchors: the outer end of the lead (farther from the symbol's centre); the inner end
    # must touch the symbol. Then against the Layout's pin_position (decision 4).
    for dev, pin, eid, (x1, y1, x2, y2) in leads:
        box = symbol_box.get(dev)
        outer, inner = (x2, y2), (x1, y1)
        if box is not None:
            c = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
            if math.dist((x1, y1), c) > math.dist((x2, y2), c) + TOL:
                outer, inner = (x1, y1), (x2, y2)
            if not _touches_shapes(inner, symbol_shapes[dev], TOL * G):
                errors.append(_err("pin_detached", instance=dev, pins=[pin], element_ids=[eid],
                                   message=f"{eid}: the lead does not touch the drawn symbol of {dev}"))
        at = dr.grid_point(outer[0], outer[1], eid)
        d = devices.setdefault(dev, {"type": None, "body": "drawn", "pins": {}, "ids": []})
        d["pins"][pin] = at
        d["ids"].append(eid)
        want = expected.get((dev, pin))
        if want is not None and at != want:
            errors.append(_err("pin_misaligned", instance=dev, pins=[pin], at=list(want), actual=list(at),
                               element_ids=[eid], message=f"{eid}: lead ends at {at}, pin_position is {want}"))
    # a device whose symbol is not drawn (no device group, or nothing painted in it) is not drawn,
    # whatever leads it has (Codex finding 4)
    for dev in [d for d in devices if d not in symbol_box]:
        del devices[dev]
    # a MOS whose body is not drawn in the SVG is "implied" (rule B + M1 checks it)
    for dev, d in devices.items():
        if d["type"] is None:
            d["type"] = (layout.devices.get(dev) or {}).get("type")
        if d["type"] == "mosfet" and "b" not in d["pins"]:
            d["body"] = "implied"

    # a painted element with no electrical role (outside any data-kind group, in an unknown kind, or
    # a shape the group's reader does not read) must not touch the circuit: a short or a dot drawn that
    # way would be on the picture but not in the check (Codex re-review round 4, finding 1)
    _roleless_must_not_touch(dr, wires, junctions, [at for d in devices.values() for at in d["pins"].values()]
                             + [lab.at for lab in labels])

    # viewBox: every painted element of the whole document inside (not only those in data-kind
    # groups; Codex re-review, finding 2), at least 1 grid of margin (decision 4)
    x0, y0, x1, y1 = dr.viewbox
    clipped, tight = set(), set()
    for el in dr.root.iter():
        box = dr.element_box(el)
        if box is None:
            continue
        name = dr.ctx[el].eid
        if box[0] < x0 - TOL or box[1] < y0 - TOL or box[2] > x1 + TOL or box[3] > y1 + TOL:
            clipped.add(name)
        elif box[0] < x0 + G - TOL or box[1] < y0 + G - TOL or box[2] > x1 - G + TOL or box[3] > y1 - G + TOL:
            tight.add(name)
    tight -= clipped
    clipped, tight = sorted(clipped), sorted(tight)
    if dr.notes.get("assumed"):
        warnings.append(_err("font_assumed", element_ids=sorted(dr.notes["assumed"])[:8],
                             message=f"{len(dr.notes['assumed'])} text(s) name no font or a generic one; measured "
                                     f"as DejaVu Sans, which the SVG does not confirm"))
    if clipped:
        errors.append(_err("viewbox_clip", element_ids=sorted(clipped),
                           message=f"{len(clipped)} element(s) stick out of the viewBox: {sorted(clipped)[:8]}"))
    if tight:
        warnings.append(_err("viewbox_margin", element_ids=sorted(tight),
                             message=f"{len(tight)} element(s) closer than 1 grid to the viewBox edge"))

    drawn = Layout({k: {"type": v["type"], "polarity": v.get("polarity"), "body": v["body"], "pins": v["pins"]}
                    for k, v in devices.items()},
                   wires, junctions, labels)
    # Keep the complete painted lead, not only its outer anchor: a label
    # leader can touch another net midway along the visible pin line.
    pin_leads = [(dev, pin, eid, (x1 / G, y1 / G), (x2 / G, y2 / G))
                 for dev, pin, eid, (x1, y1, x2, y2) in leads if dev in drawn.devices]
    return drawn, errors, warnings, leaders, pin_leads


def _arms(p, wires):
    out = []
    for w in wires:
        if p == w.a:
            out.append(((w.b[0] > w.a[0]) - (w.b[0] < w.a[0]), (w.b[1] > w.a[1]) - (w.b[1] < w.a[1]), w.id))
        elif p == w.b:
            out.append(((w.a[0] > w.b[0]) - (w.a[0] < w.b[0]), (w.a[1] > w.b[1]) - (w.a[1] < w.b[1]), w.id))
        elif (w.a[0] == w.b[0] == p[0] and min(w.a[1], w.b[1]) < p[1] < max(w.a[1], w.b[1])) or \
                (w.a[1] == w.b[1] == p[1] and min(w.a[0], w.b[0]) < p[0] < max(w.a[0], w.b[0])):
            dx, dy = (0, 1) if w.a[0] == w.b[0] else (1, 0)
            out += [(dx, dy, w.id), (-dx, -dy, w.id)]
    return out


def _seg_touch(p, q, a, b) -> bool:
    """Do segment p-q and segment a-b (grid coords, floats) share a point?"""
    def orient(u, v, w):
        val = (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
        return 0 if abs(val) < 1e-9 else (1 if val > 0 else -1)

    def on(u, v, w):
        return min(u[0], v[0]) - 1e-9 <= w[0] <= max(u[0], v[0]) + 1e-9 and \
            min(u[1], v[1]) - 1e-9 <= w[1] <= max(u[1], v[1]) + 1e-9
    o1, o2, o3, o4 = orient(p, q, a), orient(p, q, b), orient(a, b, p), orient(a, b, q)
    if o1 != o2 and o3 != o4:
        return True
    return (o1 == 0 and on(p, q, a)) or (o2 == 0 and on(p, q, b)) or (o3 == 0 and on(a, b, p)) or \
        (o4 == 0 and on(a, b, q))


def svg_layer(netlist: dict, layout: Layout, svg_text: str) -> tuple[list[dict], list[dict], dict]:
    """(errors, warnings, metrics) of the SVG layer; raises SVGError if it cannot be judged."""
    drawn, errors, warnings, leaders, pin_leads = read_svg(svg_text, layout)
    # unnamed ground symbols name the netlist's one ground net (its role hint, as implied_bodies)
    if any(lab.text == GROUND_SYMBOL for lab in drawn.labels):
        grounds = sorted(n for n, v in netlist["nets"].items() if (v.get("role") or {}).get("kind") == "ground")
        if len(grounds) == 1:
            drawn.labels = [Label(grounds[0], lab.at) if lab.text == GROUND_SYMBOL else lab for lab in drawn.labels]
        else:
            errors.append(_err("ground_ambiguous", nets=grounds,
                               message=f"unnamed ground symbols, but the circuit has {len(grounds)} ground nets "
                                       f"{grounds}; name them"))
            drawn.labels = [lab for lab in drawn.labels if lab.text != GROUND_SYMBOL]
    # a MOS or BJT with a known polarity must be drawn with it: a generic data-type cannot be checked
    # (Codex re-review round 5, finding 3)
    for d in netlist["devices"]:
        v = drawn.devices.get(d["id"])
        if v is not None and d["type"] in ("mosfet", "bjt") and d.get("polarity") in ("n", "p", "npn", "pnp") \
                and not v.get("polarity"):
            _unsupported(d["id"], f"data-type {v['type']!r} without polarity (write nmos/pmos/npn/pnp)")
    errors += check_devices(netlist, drawn.devices)
    groups, geo_errors, geo_warnings = rebuild(drawn)
    for e in geo_errors:
        if e["type"] == "ambiguous_t":
            e = {**e, "type": "missing_junction",
                 "message": "three arms meet without a junction dot: the branch is not connected"}
        elif e["type"] == "floating_junction":
            e = {**e, "type": "extra_junction"}
        errors.append(e)
    for w in geo_warnings:
        if w["type"] == "redundant_junction":
            errors.append({**w, "type": "extra_junction", "message": "junction dot where only two arms meet"})
        else:
            warnings.append(w)
    # implied bodies first, then one pin reading for the whole layer, from the complete drawing (the
    # same groups compare() gets); the crossing check below only borrows it (round 5, finding 2)
    errors += implied_bodies(netlist, drawn.devices, groups)
    relabel = swappable_relabel(netlist, groups)

    # dots on plain crossings (4 straight wire arms, no pin): all taken out together, then each is
    # judged by the nets its two straight lines carry without any of them (Codex finding 10)
    truth_net = {(dev, pin): net for net, n in netlist["nets"].items() for dev, pin in n["pins"]}
    pin_points = {at for d in drawn.devices.values() for at in d["pins"].values()}
    crossing = {}
    for p in sorted(drawn.junctions):
        arms = _arms(p, drawn.wires)
        if len(arms) == 4 and p not in pin_points and \
                {(dx, dy) for dx, dy, _ in arms} == {(1, 0), (-1, 0), (0, 1), (0, -1)}:
            crossing[p] = arms
    if crossing:
        g2, _, _ = rebuild(Layout(drawn.devices, drawn.wires, drawn.junctions - set(crossing), drawn.labels))


        def nets_of(wids):
            return {truth_net[relabel.get(pp, pp)] for g in g2 if g["wires"] & wids for pp in g["pins"]
                    if relabel.get(pp, pp) in truth_net}
        for p, arms in crossing.items():
            nh = nets_of({wid for dx, dy, wid in arms if dy == 0})
            nv = nets_of({wid for dx, dy, wid in arms if dx == 0})
            if nh and nv and nh.isdisjoint(nv):
                errors.append(_err("extra_junction", at=list(p), nets=sorted(nh | nv),
                                   message=f"dot on a crossing joins {sorted(nh)} and {sorted(nv)}"))

    # label leaders: not wires; touching a wire, pin or dot of another drawn piece is an error
    for eid, anchor, far in leaders:
        own = [g for g in groups if any(p == anchor for d, pin in g["pins"]
                                        for p in [drawn.devices.get(d, {}).get("pins", {}).get(pin)])
               or any(_seg_touch(w.a, w.b, anchor, anchor) for w in drawn.wires if w.id in g["wires"])]
        own_wires = {w for g in own for w in g["wires"]}
        hit = [w.id for w in drawn.wires if w.id not in own_wires and _seg_touch(anchor, far, w.a, w.b)]
        hit += [f"{d}.{pin}" for d, pin, _, start, end in pin_leads
                if _seg_touch(anchor, far, start, end)
                and not any((d, pin) in g["pins"] for g in own)]
        hit += [f"dot {p}" for p in drawn.junctions if p != anchor and _seg_touch(anchor, far, p, p)]
        if hit:
            errors.append(_err("leader_touches_net", element_ids=[eid], at=list(anchor),
                               message=f"{eid}: the label leader touches {sorted(hit)[:6]} of another drawn piece"))

    # two lines of one net crossing without a dot (drawn dots are not taken from the shared rule)
    errors += missing_crossing_dots(netlist, plain_crossings(drawn), groups)
    cmp_errors, stats = compare(netlist, groups)
    errors += cmp_errors
    stats = dict(stats)
    if _FONT is not None:
        stats["text_measure"] = {k: v for k, v in _FONT.items() if not k.startswith("_")}
    return errors, warnings, stats
