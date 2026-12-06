"""Write a coordinate table (coords.json) as SVG. Nothing is inferred here.

The table lists every visible primitive with its grid coordinates; this module only
serialises it, following the geometry/SVG convention (notes/SHARED_WORK_CN.md item 2):

  - SVG coordinate = grid point x Layout.grid (10), y down;
  - every element has a stable id ("--" separated) inside a <g> with data-kind;
  - devices are plain boxes (item 3 decision 3): only the pin leads matter for checking;
  - viewBox = the table's "viewbox" (grid units), computed when the table was drafted.

No topology, no junction finding, no text placement: if the table is wrong, the SVG is
wrong in the same way, and the table is what people review.
"""
from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

GRID = 10
STROKE = 1.0          # wires and leads, SVG units
RAIL_STROKE = 2.0
FONT_SIZE = 8         # SVG units (0.8 grid); font baseline still to be agreed (item 2)
JUNCTION_R = 1.5      # 0.15 grid, filled
PORT_R = 2.2          # 0.22 grid, open


def _n(v: float) -> str:
    v = round(v * GRID, 6)
    return str(int(v)) if v == int(v) else repr(v)


def _attrs(**kw) -> str:
    return "".join(f" {k.replace('_', '-')}={quoteattr(str(v))}" for k, v in kw.items() if v is not None)


def _line(a, b, width=STROKE) -> str:
    return (f'<line x1="{_n(a[0])}" y1="{_n(a[1])}" x2="{_n(b[0])}" y2="{_n(b[1])}" '
            f'stroke="black" stroke-width="{width}" stroke-linecap="butt"/>')


def _text(t) -> str:
    return (f'<text x="{_n(t["at"][0])}" y="{_n(t["at"][1])}" font-family="sans-serif" '
            f'font-size="{FONT_SIZE}" text-anchor="{t["anchor"]}">{escape(t["text"])}</text>')


def to_svg(table: dict) -> str:
    x0, y0, x1, y1 = table["viewbox"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_n(x0)} {_n(y0)} {_n(x1 - x0)} {_n(y1 - y0)}"'
           f'{_attrs(data_fixture=table["circuit"], data_grid=GRID)}>']
    for r in table["rails"]:
        out.append(f'<g{_attrs(id=r["id"], data_kind="rail", data_net=r["net"])}>'
                   f'{_line(r["from"], r["to"], RAIL_STROKE)}{_text(r["text"])}</g>')
    for w in table["wires"]:
        out.append(f'<g{_attrs(id=w["id"], data_kind="wire", data_net=w["net"])}>{_line(w["from"], w["to"])}</g>')
    for d in table["devices"]:
        bx0, by0, bx1, by1 = d["box"]
        body = (f'<rect x="{_n(bx0)}" y="{_n(by0)}" width="{_n(bx1 - bx0)}" height="{_n(by1 - by0)}" '
                f'fill="none" stroke="black" stroke-width="{STROKE}"/>')
        out.append(f'<g{_attrs(id=d["id"], data_kind="device", data_device=d["device"], data_type=d["type"])}>'
                   f'{body}{_text(d["text"])}</g>')
        for p in d["pins"]:
            out.append(f'<g{_attrs(id=p["id"], data_kind="pin", data_device=d["device"], data_pin=p["pin"])}>'
                       f'{_line(p["lead_from"], p["at"])}</g>')
    for j in table["junctions"]:
        x, y = j["at"]
        out.append(f'<g{_attrs(id=j["id"], data_kind="junction")}>'
                   f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{JUNCTION_R}" fill="black"/></g>')
    for p in table["ports"]:
        x, y = p["at"]
        out.append(f'<g{_attrs(id=p["id"], data_kind="port", data_net=p["net"])}>'
                   f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{PORT_R}" fill="white" stroke="black" '
                   f'stroke-width="{STROKE}"/>{_text(p["text"])}</g>')
    for lab in table["labels"]:
        out.append(f'<g{_attrs(id=lab["id"], data_kind="label", data_net=lab["net"])}>{_text(lab["text"])}</g>')
    out.append("</svg>")
    return "\n".join(out) + "\n"
