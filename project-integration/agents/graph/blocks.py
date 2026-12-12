"""
Building-block library and matcher (proposal stage 2), after AMSchem's building-block matching
(AMScheme.pdf, Sec. III-A, Algorithm 1): each block is a small template graph, found in the
circuit's typed graph (typed_graph.py) by subgraph monomorphism, with
  (i)   a type system: device types and pin roles must agree, so a diode-connected device never
        matches where a template wants a plain drain (VF2 in networkx; AMSchem uses VF3);
  (ii)  symmetry reduction: matches that differ only by swapping a template's mirror-image halves
        (the two sides of a pair) are one match;
  (iii) net constraints: a net marked exact may carry nothing but the template's pins (a tail node
        joins exactly the two sources and the tail), a net marked internal is no rail and no port.
Every template is written once for an N-type main device and tried for NMOS, PMOS, NPN and PNP;
"srail" is the main device's own source rail (ground for N types, supply for P types).

    for name, kind, devices in find_blocks(G): ...
"""
from __future__ import annotations

from dataclasses import dataclass, field

from networkx.algorithms.isomorphism import GraphMatcher

from agents.ir import BlockKind, DeviceType, NetRole

N_TYPES = (DeviceType.NMOS, DeviceType.NPN)
MAIN = (DeviceType.NMOS, DeviceType.PMOS, DeviceType.NPN, DeviceType.PNP)
SOURCES = (DeviceType.RESISTOR, DeviceType.ISOURCE)         # what can feed a tail node besides a transistor


@dataclass(frozen=True)
class Template:
    name: str
    kind: BlockKind
    devices: tuple                  # (var, class, ((pins, netvar), ...)); class "X" main type, "src" a current source
    nets: tuple                     # (netvar, constraint): "internal", "nonrail", "srail", "any"
    exact: tuple = ()               # netvars that carry nothing but the template's pins
    roles: tuple = ()               # (var, role)
    halves: tuple = ()              # (var, var): mirror-image devices (symmetry reduction)
    tail: str | None = None         # var of the tail, reported as its own TAIL_SOURCE block


LIBRARY = (
    # a differential pair on its tail (Razavi ch. 4): different gates, different drains, one shared
    # source node that only the two sources and the tail touch
    Template("diff_pair", BlockKind.DIFF_PAIR,
             (("A", "X", (("D", "da"), ("G", "ga"), ("S", "t"))),
              ("B", "X", (("D", "db"), ("G", "gb"), ("S", "t"))),
              ("T", "src", (("D|T", "t"),))),
             (("t", "internal"), ("da", "any"), ("db", "any"), ("ga", "nonrail"), ("gb", "nonrail")),
             exact=("t",), roles=(("A", "input"), ("B", "input"), ("T", "tail")), halves=(("A", "B"),), tail="T"),
    # ... with one half in unity-gain feedback, its gate on its own drain (Razavi's ag-120)
    Template("diff_pair_feedback", BlockKind.DIFF_PAIR,
             (("A", "X", (("D", "da"), ("G", "ga"), ("S", "t"))),
              ("B", "X", (("D", "db"), ("G", "db"), ("S", "t"))),
              ("T", "src", (("D|T", "t"),))),
             (("t", "internal"), ("da", "any"), ("db", "nonrail"), ("ga", "nonrail")),
             exact=("t",), roles=(("A", "input"), ("B", "input"), ("T", "tail")), halves=(("A", "B"),), tail="T"),
    # ... on a tail written as a port: the netlist has no current source device, the tail current is a
    # port (IB1, IBIAS) that only the two sources touch ("Source as port", 105 of the 395 rule-pool
    # netlists; none in the development set). No tail device, so nothing on the axis
    Template("diff_pair_port_tail", BlockKind.DIFF_PAIR,
             (("A", "X", (("D", "da"), ("G", "ga"), ("S", "t"))),
              ("B", "X", (("D", "db"), ("G", "gb"), ("S", "t")))),
             (("t", "current_port"), ("da", "any"), ("db", "any"), ("ga", "nonrail"), ("gb", "nonrail")),
             exact=("t",), roles=(("A", "input"), ("B", "input")), halves=(("A", "B"),)),
    # a split differential pair: two devices on each input, all four on one tail, each feeding its
    # own branch (Allen's class-B op amps, ag-1006); which device pairs with which is decided by the
    # symmetry it leads to (analysis.py)
    Template("split_pair", BlockKind.DIFF_PAIR,
             (("A1", "X", (("D", "d1"), ("G", "ga"), ("S", "t"))),
              ("A2", "X", (("D", "d2"), ("G", "ga"), ("S", "t"))),
              ("B1", "X", (("D", "d3"), ("G", "gb"), ("S", "t"))),
              ("B2", "X", (("D", "d4"), ("G", "gb"), ("S", "t"))),
              ("T", "src", (("D|T", "t"),))),
             (("t", "internal"), ("d1", "any"), ("d2", "any"), ("d3", "any"), ("d4", "any"),
              ("ga", "nonrail"), ("gb", "nonrail")),
             exact=("t",), roles=(("A1", "input"), ("A2", "input"), ("B1", "input"), ("B2", "input"), ("T", "tail")),
             halves=(("A1", "B1"), ("A2", "B2")), tail="T"),
    # a cross-coupled pair on its tail (a latch): each gate on the other's drain
    Template("cross_pair", BlockKind.OTHER,
             (("A", "X", (("D", "da"), ("G", "db"), ("S", "t"))),
              ("B", "X", (("D", "db"), ("G", "da"), ("S", "t"))),
              ("T", "src", (("D|T", "t"),))),
             (("t", "internal"), ("da", "nonrail"), ("db", "nonrail")),
             exact=("t",), roles=(("A", "cross-coupled"), ("B", "cross-coupled"), ("T", "tail")),
             halves=(("A", "B"),), tail="T"),
    # a cross-coupled pair on its rail (latch loads, the core of an LC oscillator): no tail
    Template("cross_pair_rail", BlockKind.OTHER,
             (("A", "X", (("D", "da"), ("G", "db"), ("S", "r"))),
              ("B", "X", (("D", "db"), ("G", "da"), ("S", "r")))),
             (("r", "srail"), ("da", "nonrail"), ("db", "nonrail")),
             roles=(("A", "cross-coupled"), ("B", "cross-coupled")), halves=(("A", "B"),)),
    # one link of a cascode stack: the upper device's source on the lower one's drain, nothing else
    # on that node
    Template("cascode_link", BlockKind.CASCODE,
             (("U", "X", (("S", "m"), ("G", "gu"))),
              ("L", "X", (("D", "m"),))),
             (("m", "internal"), ("gu", "any")),
             exact=("m",), roles=(("U", "cascode"), ("L", "lower"))),
)


def _allowed(cls: str, X: DeviceType) -> tuple:
    return (X,) if cls == "X" else (X, *SOURCES)


def _template_graph(t: Template, X: DeviceType):
    import networkx as nx
    T = nx.Graph()
    for netvar, constraint in t.nets:
        T.add_node(("net", netvar), kind="net", need=constraint, exact=netvar in t.exact)
    for var, cls, pins in t.devices:
        T.add_node(("dev", var), kind="dev", allow=_allowed(cls, X), pair=bool(t.halves) and cls == "X")
        by_net: dict[str, list[str]] = {}
        for p, netvar in pins:
            by_net.setdefault(netvar, []).append(p)
        for netvar, ps in by_net.items():
            if any("|" in p for p in ps):                   # alternatives: D for a transistor, T for a part
                allow = {frozenset({alt}) for p in ps for alt in p.split("|")}
            else:
                allow = {frozenset(ps)}
            T.add_edge(("dev", var), ("net", netvar), allow=allow)
    return T


def _node_ok(X: DeviceType):
    srail = "ground" if X in N_TYPES else "supply"

    def ok(g, t) -> bool:
        if g["kind"] != t["kind"]:
            return False
        if t["kind"] == "dev":
            return g["type"] in t["allow"] and not (t["pair"] and g["switch"])
        need = t["need"]
        if need == "internal":
            return g["rail"] is None and not g["port"] and g["role"] not in (NetRole.INPUT, NetRole.OUTPUT)
        if need == "nonrail":
            return g["rail"] is None
        if need == "current_port":
            return g["rail"] is None and g.get("current_port", False)
        if need == "srail":
            return g["rail"] == srail
        return True
    return ok


def _edge_ok(g, t) -> bool:
    return g["pins"] in t["allow"]


def find_blocks(G) -> list[tuple[Template, DeviceType, dict[str, str]]]:
    """Every match of every template: (template, main type, var -> device id or net name)."""
    out = []
    for t in LIBRARY:
        seen = set()
        for X in MAIN:
            if not any(a.get("type") is X for _, a in G.nodes(data=True)):
                continue
            T = _template_graph(t, X)
            gm = GraphMatcher(G, T, node_match=_node_ok(X), edge_match=_edge_ok)
            for m in gm.subgraph_monomorphisms_iter():
                inv = {tv: gv for gv, tv in m.items()}
                if any(T.nodes[tv].get("exact") and G.degree(gv) != T.degree(tv) for tv, gv in inv.items()):
                    continue
                key = frozenset(gv for tv, gv in inv.items() if tv[0] == "dev")
                if key in seen:                              # the same devices with the halves swapped
                    continue
                seen.add(key)
                out.append((t, X, {tv[1]: gv[1] for tv, gv in inv.items()}))
    return out
