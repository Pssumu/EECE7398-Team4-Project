"""
The netlist as a typed graph (proposal stage 2): one node per device and one per net, an edge
where a device touches a net, labelled with the pins it touches it by.

    G = typed_graph(netlist)
    G.nodes[("dev", "M1")]  -> {"kind": "dev", "type": DeviceType.NMOS, "switch": False}
    G.nodes[("net", "VB1")] -> {"kind": "net", "rail": None, "port": True, "role": NetRole.BIAS}
    G.edges[("dev", "M3"), ("net", "N1")]["pins"] -> frozenset({"G", "D"})   (diode-connected)

Pin labels are by role, so one template fits MOS and BJT alike: D (drain / collector), G (gate /
base), S (source / emitter), T (either end of a two-terminal part). MOS bodies are left out: how
a bulk is tied says nothing about what the device is for.
"""
from __future__ import annotations

import re

import networkx as nx

from agents.ir import DeviceType, Netlist
from agents.rubric.structure_lite import net_role, rails, switches

ROLE_OF_PIN = {"D": "D", "G": "G", "S": "S", "C": "D", "B": "G", "E": "S"}
THREE_PIN = (DeviceType.NMOS, DeviceType.PMOS, DeviceType.NPN, DeviceType.PNP)


def is_current_port(m: str) -> bool:
    """A port that stands for an ideal current source: the AnalogGenie netlists have no current
    source device and write each one as a port, IB1, IB2, ... or IBIAS ("Source as port")."""
    return re.fullmatch(r"ib(ias|\d+)", re.sub(r"[_\s]", "", m.lower())) is not None


def dev(i: str) -> tuple[str, str]:
    return ("dev", i)


def net(m: str) -> tuple[str, str]:
    return ("net", m)


def typed_graph(n: Netlist, roles: dict | None = None) -> nx.Graph:
    supply, ground = rails(n)
    roles = roles if roles is not None else {m: r for m in n.nets() if (r := net_role(m))}
    sw = switches(n, roles)
    G = nx.Graph()
    ports = set(n.ports)
    # the graph leaves MOS bodies out, so a body on a port would escape the "exact" node test: a
    # current port carrying another device's body is not a bare tail node (a body tied to the
    # device's own source on that node is fine: a PMOS pair with bulks on the tail, ag-596)
    bodies = {d.pins.get("B") for d in n.devices
              if d.type in (DeviceType.NMOS, DeviceType.PMOS) and d.pins.get("B") != d.pins.get("S")}
    for m in n.nets():
        G.add_node(net(m), kind="net", rail="supply" if m in supply else "ground" if m in ground else None,
                   port=m in ports, role=roles.get(m), current_port=m in ports and m not in bodies and is_current_port(m))
    for d in n.devices:
        G.add_node(dev(d.id), kind="dev", type=d.type, switch=d.id in sw)
        pins: dict[str, set[str]] = {}
        for pin, m in d.pins.items():
            if d.type in THREE_PIN:
                if pin not in ROLE_OF_PIN or (pin == "B" and d.type in (DeviceType.NMOS, DeviceType.PMOS)):
                    continue                               # MOS body
                pins.setdefault(m, set()).add(ROLE_OF_PIN[pin])
            else:
                pins.setdefault(m, set()).add("T")
        for m, ps in pins.items():
            G.add_edge(dev(d.id), net(m), pins=frozenset(ps))
    return G
