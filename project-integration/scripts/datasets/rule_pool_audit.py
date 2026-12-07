"""
Step 0 of learning L2 rules from the originals (docs/DEVELOPMENT_PLAN.md, "Requirement: learning
rules from the originals"): which AnalogGenie textbook circuits are still unseen, and so can go into
the rule-induction set or the held-out test set.

Metadata only: the AnalogGenie netlists (Dataset/N/N.cir, pinned revision) and the Analog Canvas
site verdicts. No figure is downloaded.

    python scripts/datasets/rule_pool_audit.py            # -> datasets/rule_pool/audit.csv, summary.json

Each circuit #1-1044 (the six textbooks; papers #1045+ are left out for now) gets:
    exposed      in verified93, razavi_cmos96 or proto20 (the development set: already seen)
    iso_dev      the same circuit as a development circuit (graph match, rules of
                 agents/eval/netlist_match.py: MOS drain/source one role, bulk left out, R/C/L
                 terminals interchangeable, ground names one net, supply names one net)
    dup_of       the same circuit as a lower-numbered pool circuit (one cluster goes to one set)
    eligible_rule  unseen, not iso_dev, first of its cluster, readable netlist, 2+ MOS, 1-40 devices,
                   verdict not "unclear" (only the figure is looked at; a wrong netlist is noted)
    eligible_test  eligible_rule and verdict "match" and fully SPICE-compatible (the test set runs
                   the pipeline on the netlist, so the netlist must be right)
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_originals as fo                      # noqa: E402
import to_spice                                   # noqa: E402

ROOT = fo.ROOT
OUT = ROOT / "datasets" / "rule_pool"
DEV_SETS = ("verified93", "razavi_cmos96", "subsets/proto20")
BOOK_RANGE = range(1, 1045)
TIERS = (("easy", 1, 9), ("medium", 10, 19), ("hard", 20, 40))
GROUND = {"0", "gnd", "gnd!", "vss", "vss!", "agnd", "dgnd"}
SUPPLY = {"vdd", "vdd!", "vcc", "avdd", "vdda", "dvdd"}
ROLE = {"nmos": {"D": "ds", "S": "ds", "G": "g"}, "pmos": {"D": "ds", "S": "ds", "G": "g"},
        "npn": {"C": "c", "B": "b", "E": "e"}, "pnp": {"C": "c", "B": "b", "E": "e"},
        "resistor": {"P": "t", "N": "t"}, "capacitor": {"P": "t", "N": "t"},
        "inductor": {"P": "t", "N": "t"}, "diode": {"A": "a", "K": "k"}}


def cached(n: int, kind: str) -> str | None:
    """Dataset/N/N.cir or PortN.txt, cached in datasets/sources/netlists/ (as select_verified_set)."""
    name, url = ((f"ag-{n}.cir", f"{fo.AG}/Dataset/{n}/{n}.cir") if kind == "cir"
                 else (f"ag-{n}.ports", f"{fo.AG}/Dataset/{n}/Port{n}.txt"))
    path = fo.CACHE / "netlists" / name
    miss = path.with_suffix(path.suffix + ".404")
    if path.exists():
        return path.read_text(encoding="utf-8")
    if miss.exists():
        return None
    data = fo.get(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    if data is None:
        miss.write_text("", encoding="utf-8")
        return None
    path.write_bytes(data)
    return data.decode("utf-8")


def graph(devices: list[dict]) -> nx.Graph:
    g = nx.Graph()
    for i, d in enumerate(devices):
        dev = ("dev", i)
        g.add_node(dev, kind=d["kind"])
        for pin, net in d["pins"].items():
            role = ROLE.get(d["kind"], {}).get(pin)
            if role is None:                       # MOS bulk, BJT substrate
                continue
            low = net.lower()
            node, colour = ((("net", "#gnd"), "#gnd") if low in GROUND else
                            (("net", "#vdd"), "#vdd") if low in SUPPLY else (("net", net), "net"))
            g.add_node(node, kind=colour)
            if g.has_edge(dev, node):
                g[dev][node]["roles"] = "+".join(sorted(g[dev][node]["roles"].split("+") + [role]))
            else:
                g.add_edge(dev, node, roles=role)
    return g


def same(a: nx.Graph, b: nx.Graph) -> bool:
    return GraphMatcher(a, b, node_match=lambda x, y: x["kind"] == y["kind"],
                        edge_match=lambda x, y: x["roles"] == y["roles"]).is_isomorphic()


def signature(devices: list[dict]) -> tuple:
    return tuple(sorted(Counter(d["kind"] for d in devices).items()))


def dev_circuits() -> dict[str, list[dict]]:
    """Development circuits (their original AnalogGenie netlists)."""
    out = {}
    for s in DEV_SETS:
        for e in json.loads((ROOT / "datasets" / s / "index.json").read_text(encoding="utf-8"))["circuits"]:
            p = ROOT / "datasets" / s / e["source_netlist"] if e.get("source_netlist") else None
            if e["id"].startswith("ag-") and p and p.exists():
                out[e["id"]] = to_spice.read_analoggenie(p.read_text(encoding="utf-8"))
            else:
                out.setdefault(e["id"], [])
    return out


def main() -> None:
    verdicts = fo.site_comparisons("analoggenie")
    dev = dev_circuits()
    dev_graphs = defaultdict(list)                 # signature -> [(id, graph)]
    for cid, devs in dev.items():
        if devs:
            dev_graphs[signature(devs)].append((cid, graph(devs)))

    with ThreadPoolExecutor(8) as ex:
        cirs = dict(zip(BOOK_RANGE, ex.map(lambda n: cached(n, "cir"), BOOK_RANGE)))
        ports = dict(zip(BOOK_RANGE, ex.map(lambda n: cached(n, "ports"), BOOK_RANGE)))

    rows, pool_graphs = [], defaultdict(list)
    for n in BOOK_RANGE:
        cid = f"ag-{n}"
        site = verdicts.get(cid) or {}
        r = {"id": cid, "book": fo.ag_book(n), "verdict": site.get("verdict") or "none",
             "has_netlist": cirs[n] is not None, "readable": False, "devices": "", "mos": "",
             "tier": "", "spice_ok": False, "exposed": cid in dev, "iso_dev": "", "dup_of": "",
             "problem": ""}
        devs = None
        if cirs[n] is not None:
            try:
                devs = to_spice.read_analoggenie(cirs[n])
                r["readable"] = True
            except ValueError as e:
                r["problem"] = str(e)
        if devs is not None:
            k, mos = len(devs), sum(d["kind"] in ("nmos", "pmos") for d in devs)
            r.update(devices=k, mos=mos,
                     tier=next((t for t, lo, hi in TIERS if lo <= k <= hi), "too_big" if k > 40 else ""))
            reasons = to_spice.incompatibilities(devs, (ports[n] or "").split())
            r["spice_ok"] = not reasons
            if reasons and not r["problem"]:
                r["problem"] = reasons[0]
            if not r["exposed"]:
                sig, g = signature(devs), graph(devs)
                r["iso_dev"] = next((d for d, dg in dev_graphs.get(sig, []) if same(g, dg)), "")
                r["dup_of"] = next((p for p, pg in pool_graphs.get(sig, []) if same(g, pg)), "")
                if not r["iso_dev"]:
                    pool_graphs[sig].append((cid, g))
        structural = r["readable"] and isinstance(r["mos"], int) and r["mos"] >= 2 and r["tier"] in ("easy", "medium", "hard")
        r["eligible_rule"] = (not r["exposed"] and not r["iso_dev"] and not r["dup_of"] and structural
                              and r["verdict"] != "unclear")
        r["eligible_test"] = r["eligible_rule"] and r["verdict"] == "match" and r["spice_ok"]
        rows.append(r)

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "audit.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def table(pred) -> dict:
        t = defaultdict(Counter)
        for r in rows:
            if pred(r):
                t[r["book"]][r["tier"]] += 1
        return {b: dict(c) | {"total": sum(c.values())} for b, c in sorted(t.items())}

    summary = {
        "circuits": len(rows),
        "with_netlist": sum(r["has_netlist"] for r in rows),
        "verdicts": dict(Counter(r["verdict"] for r in rows)),
        "exposed (development set)": sum(r["exposed"] for r in rows),
        "same circuit as a development circuit": sum(bool(r["iso_dev"]) for r in rows),
        "duplicate inside the pool": sum(bool(r["dup_of"]) for r in rows),
        "eligible_rule": table(lambda r: r["eligible_rule"]),
        "eligible_rule by verdict": dict(Counter(r["verdict"] for r in rows if r["eligible_rule"])),
        "eligible_test": table(lambda r: r["eligible_test"]),
        "note": "papers #1045+ not audited; i2n-1889 of verified93 has no AnalogGenie netlist and is not "
                "graph-matched (it cannot share an AnalogGenie number)",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
