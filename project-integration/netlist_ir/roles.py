"""Net role hints for layout (IR v0 §4, decision §8.2).

A role is only a drawing hint with a confidence value. It never changes
connectivity and never merges nets. Rules use the net's own name (the last
path segment for subckt-local nets) and whether the net is a top-cell port.
First matching rule wins; a net that matches nothing gets no role.
"""
from __future__ import annotations

import re

# (kind, confidence, pattern on the lower-cased last name segment)
_NAME_RULES = [
    ("ground", 1.0, re.compile(r"^0$")),
    ("ground", 0.9, re.compile(r"^(gnd|agnd|dgnd|vss[a-z]?)\d*$")),
    ("supply", 0.9, re.compile(r"^(vdd|vcc|vpp|avdd|dvdd|vdd[a-z])\d*$")),
    # VEE is a rail, but may be the negative supply rather than ground
    ("supply", 0.6, re.compile(r"^vee\d*$")),
    ("bias", 0.7, re.compile(r"^(v?bias\w*|i?bias\w*|vb[np]?\d*|ib[np]?\d*|vcm\d*)$")),
]
# names that look like signal I/O; only a guess unless the net is a port
_IO_NAME = re.compile(r"^v?(in|out|o|ip|op|i)[pn+-]?\d*$")

PORT_IO_CONFIDENCE = 0.8
NAME_IO_CONFIDENCE = 0.5


def role_for(net: str, is_port: bool) -> dict | None:
    name = net.rsplit(".", 1)[-1].lower()
    for kind, conf, pat in _NAME_RULES:
        if pat.match(name):
            return {"kind": kind, "confidence": conf}
    if is_port:
        return {"kind": "io", "confidence": PORT_IO_CONFIDENCE}
    if "." not in net and _IO_NAME.match(name):
        return {"kind": "io", "confidence": NAME_IO_CONFIDENCE}
    return None


def net_roles(nets, ports) -> dict[str, dict]:
    ports = set(ports)
    out = {}
    for net in nets:
        r = role_for(net, net in ports)
        if r is not None:
            out[net] = r
    return out
