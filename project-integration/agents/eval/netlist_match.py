"""
Are two netlists the same circuit? Graph isomorphism on the device-net graph.

Names are ignored (the gallery's M2 is AnalogGenie's M0, its Vin is VIN1). The rules are those of
the Analog Canvas comparison (apps/editor/src/netlist-match.ts):
    - MOS drain and source are one role ("datasets swap them freely");
    - MOS bulk and BJT substrate are left out, unless bulk=True;
    - R, C, L terminals are interchangeable; diode A/K, BJT C/B/E, source +/- are not;
    - ground names (0, GND, VSS, AGND, ...) are one net, and supply names (VDD, VCC, AVDD, ...)
      are one net: "ground and the positive supply are the only names both sides share". A
      textbook figure may draw VSS as a label in one place and a ground symbol in another.
"""
from __future__ import annotations

from collections import Counter

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher

from agents.ir import DeviceType, Netlist

ROLE = {
    DeviceType.NMOS: {"D": "ds", "S": "ds", "G": "g", "B": "b"},
    DeviceType.PMOS: {"D": "ds", "S": "ds", "G": "g", "B": "b"},
    DeviceType.NPN: {"C": "c", "B": "b", "E": "e"},
    DeviceType.PNP: {"C": "c", "B": "b", "E": "e"},
    DeviceType.RESISTOR: {"P": "t", "N": "t"},
    DeviceType.CAPACITOR: {"P": "t", "N": "t"},
    DeviceType.INDUCTOR: {"P": "t", "N": "t"},
    DeviceType.DIODE: {"A": "a", "K": "k"},
    DeviceType.VSOURCE: {"P": "+", "N": "-"},
    DeviceType.ISOURCE: {"P": "+", "N": "-"},
}


GROUND = {"0", "gnd", "gnd!", "vss", "vss!", "agnd", "dgnd"}
SUPPLY = {"vdd", "vdd!", "vcc", "avdd", "vdda", "dvdd"}


def net_key(n: Netlist, net: str) -> tuple[str, str]:
    """Node id and colour of a net: ground and supply are shared, everything else is anonymous."""
    low = net.lower()
    if low in GROUND or net in n.ground_nets:
        return ("net", "#gnd"), "#gnd"
    if low in SUPPLY or net in n.supply_nets:
        return ("net", "#vdd"), "#vdd"
    return ("net", net), "net"


def graph(n: Netlist, bulk: bool = False) -> nx.Graph:
    g = nx.Graph()
    for d in n.devices:
        dev = ("dev", d.id)
        g.add_node(dev, kind=d.type.value)
        roles: dict[tuple, list[str]] = {}
        for pin, net in d.pins.items():
            if d.type in (DeviceType.NMOS, DeviceType.PMOS) and pin == "B" and not bulk:
                continue
            node, colour = net_key(n, net)
            g.add_node(node, kind=colour)
            roles.setdefault(node, []).append(ROLE.get(d.type, {}).get(pin, pin))
        for node, rs in roles.items():
            g.add_edge(dev, node, roles=tuple(sorted(rs)))
    return g


def same_circuit(a: Netlist, b: Netlist, bulk: bool = False) -> bool:
    ga, gb = graph(a, bulk), graph(b, bulk)
    if (ga.number_of_nodes(), ga.number_of_edges()) != (gb.number_of_nodes(), gb.number_of_edges()):
        return False
    return GraphMatcher(ga, gb, node_match=lambda x, y: x["kind"] == y["kind"],
                        edge_match=lambda x, y: x["roles"] == y["roles"]).is_isomorphic()


def difference(a: Netlist, b: Netlist) -> str:
    """A short human-readable hint of what differs (device kinds, net count)."""
    ka, kb = Counter(d.type.value for d in a.devices), Counter(d.type.value for d in b.devices)
    if ka != kb:
        return f"device kinds differ: {dict(ka - kb)} vs {dict(kb - ka)}"
    na, nb = len(a.nets()), len(b.nets())
    if na != nb:
        return f"net count differs: {na} vs {nb}"
    return "same devices and net count, different connections"
