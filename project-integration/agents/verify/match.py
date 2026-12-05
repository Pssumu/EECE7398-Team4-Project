"""
Typed, pin-aware graph matching (proposal stage 6): is the netlist read back from the drawing the
same circuit as the original, without trusting any name?

    r = typed_match(original, drawn)
    r.same              # one-to-one map of devices and nets that keeps every device type and pin role
    r.mapping           # {original device id: drawn device id} when same
    r.reason            # what differs when not

The graph has a node per device (coloured by its type) and a node per net (coloured "supply",
"ground" or "net"); each device-net edge carries the device's pin roles on that net. Terminal
identities are kept: a MOS drain is not its source, a BJT collector is not its emitter, a diode's
anode is not its cathode, a source's + is not its -. Only the two ends of a resistor, capacitor or
inductor are interchangeable, because they are. The MOS body is compared too (`bulk=True`, the
default since 2026-12-03: rule B + M1, the read-back puts a hidden body on its default rail, see
extract.py); `bulk=False` leaves it out. VF2 (networkx GraphMatcher) does the search.

This differs from agents/eval/netlist_match.py, which compares our circuits with the gallery's
(another person's netlist: drain and source swapped freely) - here both sides are the same netlist,
one of them read back from geometry, so nothing may be swapped.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher

from agents.ir import DeviceType, Netlist

MOS = (DeviceType.NMOS, DeviceType.PMOS)
SYMMETRIC = (DeviceType.RESISTOR, DeviceType.CAPACITOR, DeviceType.INDUCTOR)
GROUND = {"0", "gnd", "gnd!", "vss", "vss!", "agnd", "dgnd"}
SUPPLY = {"vdd", "vdd!", "vcc", "avdd", "vdda", "dvdd"}


@dataclass
class MatchResult:
    same: bool
    mapping: dict[str, str] = field(default_factory=dict)
    reason: str = ""


def _colour(n: Netlist, net: str) -> str:
    low = net.lower()
    if low in GROUND or net in n.ground_nets:
        return "ground"
    if low in SUPPLY or net in n.supply_nets:
        return "supply"
    return "net"


def typed_graph(n: Netlist, bulk: bool = True) -> nx.Graph:
    g = nx.Graph()
    for d in n.devices:
        dev = ("dev", d.id)
        g.add_node(dev, kind=d.type.value)
        roles: dict[tuple, list[str]] = {}
        for pin, net in d.pins.items():
            if d.type in MOS and pin == "B" and not bulk:
                continue
            node = ("net", net)
            g.add_node(node, kind=_colour(n, net))
            roles.setdefault(node, []).append("T" if d.type in SYMMETRIC else pin)
        for node, rs in roles.items():
            g.add_edge(dev, node, roles=tuple(sorted(rs)))
    return g


def typed_match(a: Netlist, b: Netlist, bulk: bool = True) -> MatchResult:
    ka, kb = Counter(d.type.value for d in a.devices), Counter(d.type.value for d in b.devices)
    if ka != kb:
        return MatchResult(False, reason=f"device kinds differ: original {dict(ka - kb) or '-'}, "
                                         f"drawn {dict(kb - ka) or '-'}")
    ga, gb = typed_graph(a, bulk), typed_graph(b, bulk)
    na = sum(1 for _, k in ga.nodes(data="kind") if k in ("net", "supply", "ground"))
    nb = sum(1 for _, k in gb.nodes(data="kind") if k in ("net", "supply", "ground"))
    if na != nb:
        return MatchResult(False, reason=f"{na} nets in the original, {nb} drawn "
                                         f"({'a short joins nets' if nb < na else 'a net is drawn in pieces'})")
    if ga.number_of_edges() != gb.number_of_edges():
        return MatchResult(False, reason="pins join different numbers of nets")
    # the map that pairs each device and net with its namesake is tried first: when it keeps every
    # type, colour and pin role it proves the match on its own (and keeps the gates fast)
    if set(ga.nodes) == set(gb.nodes) and all(ga.nodes[v]["kind"] == gb.nodes[v]["kind"] for v in ga.nodes) and \
            all(gb.has_edge(u, v) and gb.edges[u, v]["roles"] == r for u, v, r in ga.edges(data="roles")):
        return MatchResult(True, {d.id: d.id for d in a.devices})
    gm = GraphMatcher(ga, gb, node_match=lambda x, y: x["kind"] == y["kind"],
                      edge_match=lambda x, y: x["roles"] == y["roles"])
    if gm.is_isomorphic():
        return MatchResult(True, {u[1]: v[1] for u, v in gm.mapping.items() if u[0] == "dev"})
    return MatchResult(False, reason="same devices and net count, different connections")
