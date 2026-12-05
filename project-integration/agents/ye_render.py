"""Yaohui's formal renderer (members/Yeyaohui11/routing-schemdraw, circuitviz.alessio.SchemdrawEnv) with one fix.

ISSUES_CN I-01: circuitviz.quality.labels places port texts in (net, x, y) order, but
circuitviz.formal_svg.render_svg takes them in layout.ports order. When a net has two or more ports and
layout.ports is not in that order, a port gets the text placed for another port of the same net, the
acceptance reads the text as detached (label_detached) and the net as open. Handing the renderer the ports
in (net, x, y) order makes the two orders agree. The drawing's connectivity does not change.

The members folder is read-only for the team, so the fix lives here; circuitviz must already be on sys.path.
"""
from __future__ import annotations

import dataclasses

from circuitviz.alessio import SchemdrawEnv as _YaohuiSchemdrawEnv


class SchemdrawEnv(_YaohuiSchemdrawEnv):
    def render(self, n, layout, path):
        ports = sorted(layout.ports, key=lambda p: (p.net, p.x, p.y))
        return super().render(n, dataclasses.replace(layout, ports=ports), path)
