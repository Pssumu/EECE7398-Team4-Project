"""
Cross-set de-duplication for the locked test list (Zhaoting's Z7), on the 0.2 truth.

Two tiers (Codex review 2026-12-03, finding 4):
  exact     the same circuit up to renaming devices and nets: graph isomorphism of the device-net
            graph that keeps every pin role (MOS d, g, s, b distinct; BJT c, b, e; diode a, k;
            source +, -), device type and polarity, and per net three independent flags: node 0,
            external port, .global; a cccs keeps which vsource controls it. ordered_ports=True also
            keeps each port's position in the interface (to be decided before the test list is locked).
            Only the two ends of R, C and L are interchangeable (they are physically symmetric).
            An exact pair is a duplicate: one of the two leaves the test list.
  variant   agents/eval/netlist_match.py's looser match (MOS d/s one role, bulk left out, ground
            and supply names merged). A variant pair is listed for a person to judge; it is never
            dropped automatically.

    python -m agents.eval.strict_match [--ordered-ports] A.sp B.sp ...     # or folders of .sp files
prints the exact groups and the variant pairs.
"""
from __future__ import annotations

import sys
from itertools import combinations
from pathlib import Path

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher

SYMMETRIC = {"resistor", "capacitor", "inductor"}


def graph(doc: dict, ordered_ports: bool = False) -> nx.Graph:
    """Device-net graph of a 0.2 netlist.json. Net label: whether it is node 0, whether it is an
    external port (with its position if ordered_ports), whether it is .global, as independent flags.
    Device-net edge label: the sorted pin roles of the device on the net. A cccs also gets an edge to
    its controlling vsource (label "control")."""
    g = nx.Graph()
    ports = list(doc.get("ports", []))
    glob = set(doc.get("globals", []))

    def net_label(net: str) -> str:
        port = (f"port{ports.index(net)}" if ordered_ports else "port") if net in ports else "-"
        return f"zero={net == '0'}|{port}|global={net in glob}"
    for d in doc["devices"]:
        g.add_node(("d", d["id"]), label=f"{d['type']}/{d.get('polarity', '')}")
    for d in doc["devices"]:
        roles: dict[str, list[str]] = {}
        for pin, net in d["pins"].items():
            if not isinstance(net, str):
                continue
            role = "t" if d["type"] in SYMMETRIC else pin.lower()
            roles.setdefault(net, []).append(role)
        for net, rs in roles.items():
            if ("n", net) not in g:
                g.add_node(("n", net), label=net_label(net))
            g.add_edge(("d", d["id"]), ("n", net), label=",".join(sorted(rs)))
        if d.get("control"):
            g.add_edge(("d", d["id"]), ("d", d["control"]), label="control")
    return g


def signature(g: nx.Graph) -> str:
    return nx.weisfeiler_lehman_graph_hash(g, node_attr="label", edge_attr="label")


def same(a: dict, b: dict, ordered_ports: bool = False) -> bool:
    ga, gb = graph(a, ordered_ports), graph(b, ordered_ports)
    if signature(ga) != signature(gb):
        return False
    return GraphMatcher(ga, gb, node_match=lambda x, y: x["label"] == y["label"],
                        edge_match=lambda x, y: x["label"] == y["label"]).is_isomorphic()


def exact_groups(docs: dict[str, dict], ordered_ports: bool = False) -> list[list[str]]:
    """Groups (size >= 2) of circuit ids that are exactly the same circuit."""
    graphs = {k: graph(v, ordered_ports) for k, v in docs.items()}
    buckets: dict[str, list[str]] = {}
    for k, g in graphs.items():
        buckets.setdefault(signature(g), []).append(k)
    groups = []
    for ids in buckets.values():
        left = sorted(ids)
        while left:
            head, rest = left[0], left[1:]
            grp = [head] + [o for o in rest if GraphMatcher(
                graphs[head], graphs[o], node_match=lambda x, y: x["label"] == y["label"],
                edge_match=lambda x, y: x["label"] == y["label"]).is_isomorphic()]
            if len(grp) > 1:
                groups.append(grp)
            left = [o for o in rest if o not in grp]
    return groups


def variant_pairs(docs: dict[str, dict], ordered_ports: bool = False) -> list[tuple[str, str]]:
    """Pairs the looser gallery match calls the same but the exact match does not: for a person to judge."""
    from agents.eval.netlist_match import same_circuit
    from netlist_ir.adapter import AdapterError, to_netlist
    nets = {}
    for k, v in docs.items():
        try:
            nets[k] = to_netlist(v)
        except AdapterError:
            continue
    exact = {frozenset(p) for g in exact_groups(docs, ordered_ports) for p in combinations(g, 2)}
    return [(a, b) for a, b in combinations(sorted(nets), 2)
            if frozenset((a, b)) not in exact and same_circuit(nets[a], nets[b])]


def main(argv: list[str] | None = None) -> int:
    from netlist_ir import parse_file
    argv = list(sys.argv[1:] if argv is None else argv)
    ordered = "--ordered-ports" in argv
    argv = [a for a in argv if a != "--ordered-ports"]
    paths = []
    for a in argv:
        p = Path(a)
        paths += sorted(p.glob("*.sp")) if p.is_dir() else [p]
    docs = {}
    for p in paths:
        if p.stem in docs:
            print(f"two inputs named {p.stem}: rename one", file=sys.stderr)
            return 2
        docs[p.stem] = parse_file(p)
    for g in exact_groups(docs, ordered):
        print("exact:", " ".join(g))
    for a, b in variant_pairs(docs, ordered):
        print("variant (judge by hand):", a, b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
