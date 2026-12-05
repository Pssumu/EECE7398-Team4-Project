"""Final acceptance check (report_version 0.2): IR layer (layout vs the 0.2 truth) and SVG layer
(the drawing vs the 0.2 truth), each judged on its own.

    core.py      verify(netlist_02, layout_input, svg=None) -> report; exit_code
    layout.py    the verifier's layout input (layout_version 0.1-draft)
    geometry.py  connectivity rebuilt from geometry (T needs a dot, crossings do not connect)
    compare.py   exact pin-partition comparison, body rule B + M1
    svg.py       the SVG layer (Z3)
    convert.py   agents/ir.py Layout -> layout input; verify_layout(netlist_02, Layout, svg)

Copied from members/Zhaoting-Zhou/code/verify on 2026-12-03 and extended (svg.py, convert.py).
Rules: members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md items 2, 3, 5(a); docs/contracts/verifier.md.
"""
from .core import REPORT_VERSION, exit_code, verify
from .layout import LAYOUT_VERSION, LayoutError

__all__ = ["LAYOUT_VERSION", "LayoutError", "REPORT_VERSION", "exit_code", "verify"]
