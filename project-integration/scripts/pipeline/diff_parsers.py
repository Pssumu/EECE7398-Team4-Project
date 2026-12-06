"""
Z1 difference regression: the old stand-in parser (agents/spice.py read_spice) against the formal
one (netlist_ir.parse_file -> netlist_ir.adapter.to_netlist) on every dataset circuit. The two need
not agree; every difference must be explained (members/Zhaoting-Zhou/notes/Team4_两人分工 Z1).

    python scripts/pipeline/diff_parsers.py [--out docs/change_logs/2026-12-03_my_tasks/parser_diff]

The old side is an exact local snapshot of Alessio's original parser and IR, isolated in
legacy/alessio_parser. A content-derived Git blob hash and recorded source commit make the
comparison reproducible even without the surrounding repository or Git installed.

Compared per circuit, both as agents.ir.Netlist:
  devices      ids, types, pin names, model names
  hierarchy    flattened .subckt instances (path, subckt, ports)
  connectivity the partition of (device, pin) into nets, so net renaming does not count
  net names    the net each pin is on; listed as "net_renamed" only when connectivity is identical
  ports        external ports, in order
  roles        supply_nets / ground_nets
  warnings     the 0.2 parser's warnings (value_missing, unused_port, ...)
Writes <out>.json (every circuit) and <out>.md (the differences, grouped by kind).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.ir import Netlist, from_dict  # noqa: E402
from netlist_ir import parse_file  # noqa: E402
from netlist_ir.adapter import to_netlist  # noqa: E402

DATASETS = ["datasets/verified93/spice", "datasets/razavi_cmos96/spice"]
ORIGINAL = ROOT / "legacy" / "alessio_parser"
DUMP = """
import json, sys
from agents.ir import to_dict
from agents.spice import read_spice
out = {}
for p in sys.argv[1:]:
    try:
        out[p] = {"netlist": to_dict(read_spice(p))}
    except Exception as e:
        out[p] = {"error": repr(e)[:200]}
print(json.dumps(out))
"""


def original_netlists(paths: list[Path]) -> dict[str, dict]:
    """The copied original parser on every path, isolated from the production `agents` package."""
    r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, '.'); exec(sys.stdin.read())",
                        *map(str, paths)], cwd=ORIGINAL, input=DUMP, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def original_version() -> dict:
    def blob_id(f):
        data = f.read_bytes()
        return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    blob = blob_id(ORIGINAL / "agents" / "spice.py")
    ir_blob = blob_id(ORIGINAL / "agents" / "ir.py")
    provenance = json.loads((ROOT / "legacy" / "PROVENANCE.json").read_text())['alessio_parser']
    if blob != provenance['spice_git_blob'] or ir_blob != provenance['ir_git_blob']:
        raise ValueError('local historical parser or IR no longer matches its recorded source blob')
    return {"file": "legacy/alessio_parser/agents/spice.py", "git_blob": blob,
            "ir_git_blob": ir_blob,
            "last_commit": provenance['last_source_commit'][:7],
            "source": provenance['source'], "snapshot_matches_source": blob == provenance['spice_git_blob']}


def _partition(n) -> set[frozenset]:
    by_net = defaultdict(set)
    for d in n.devices:
        for pin, net in d.pins.items():
            by_net[net].add((d.id, pin.upper()))
    return {frozenset(v) for v in by_net.values()}


def compare(path: Path, old_doc: dict) -> dict:
    out = {"id": path.stem, "diffs": []}
    if "error" in old_doc:
        out["diffs"].append({"kind": "old_parser_error", "detail": old_doc["error"]})
        return out
    old = from_dict(Netlist, old_doc["netlist"])
    try:
        truth = parse_file(path)
        new = to_netlist(truth)
    except Exception as e:                          # noqa: BLE001
        out["diffs"].append({"kind": "new_refused", "detail": repr(e)[:300]})
        return out
    out["warnings"] = sorted({w.get("code", str(w)) for w in truth.get("warnings", [])}) \
        if isinstance(truth.get("warnings"), list) else []
    od, nd = {d.id: d for d in old.devices}, {d.id: d for d in new.devices}
    if set(od) != set(nd):
        out["diffs"].append({"kind": "device_ids", "only_old": sorted(set(od) - set(nd)),
                             "only_new": sorted(set(nd) - set(od))})
    for i in sorted(set(od) & set(nd)):
        if od[i].type != nd[i].type:
            out["diffs"].append({"kind": "device_type", "device": i, "old": od[i].type.value,
                                 "new": nd[i].type.value})
        if {p.upper() for p in od[i].pins} != {p.upper() for p in nd[i].pins}:
            out["diffs"].append({"kind": "pin_set", "device": i, "old": sorted(od[i].pins),
                                 "new": sorted(nd[i].pins)})
        if (od[i].model or None) != (nd[i].model or None):
            out["diffs"].append({"kind": "model", "device": i, "old": od[i].model, "new": nd[i].model})
    oh = sorted((h.path, h.subckt, sorted(h.ports.items())) for h in old.hierarchy)
    nh = sorted((h.path, h.subckt, sorted(h.ports.items())) for h in new.hierarchy)
    if oh != nh:
        out["diffs"].append({"kind": "hierarchy", "old": oh[:5], "new": nh[:5]})
    po, pn = _partition(old), _partition(new)
    if po != pn:
        out["diffs"].append({"kind": "connectivity", "only_old": [sorted(s) for s in po - pn][:5],
                             "only_new": [sorted(s) for s in pn - po][:5]})
    renamed = sorted({(od[i].pins.get(p), nd[i].pins.get(p)) for i in set(od) & set(nd)
                      for p in od[i].pins if p in nd[i].pins and od[i].pins[p] != nd[i].pins[p]})
    if renamed and po == pn:
        out["diffs"].append({"kind": "net_renamed", "pairs": renamed[:10]})
    if list(old.ports) != list(new.ports):
        out["diffs"].append({"kind": "ports", "old": list(old.ports), "new": list(new.ports)})
    for f in ("supply_nets", "ground_nets"):
        if sorted(getattr(old, f)) != sorted(getattr(new, f)):
            out["diffs"].append({"kind": f, "old": sorted(getattr(old, f)), "new": sorted(getattr(new, f))})
    return out


EXPLAIN = {
    "ports": "the 0.2 parser drops a top-level port no device uses and warns unused_port "
             "(REPORT_CN section 5, point 2; waiting for Zhaoting's confirmation)",
    "net_renamed": "naming only; connectivity is identical",
    "supply_nets": "roles now come from netlist_ir/roles.py hints, not from agents/spice.py name guesses; "
                   "roles only choose symbols, never merge nets (SHARED_WORK item 1, decision 3)",
    "ground_nets": "as supply_nets",
}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=None,
                    help="output stem (writes .json and .md); relative to the current directory. "
                         "Default: docs/change_logs/2026-12-03_my_tasks/parser_diff in this project")
    a = ap.parse_args(argv)
    paths = sorted(p for d in DATASETS for p in (ROOT / d).glob("*.sp"))
    version = original_version()                # refuse a changed snapshot before executing it
    olds = original_netlists(paths)
    rows = [compare(p, olds[str(p)]) for p in paths]
    out = (ROOT / "docs/change_logs/2026-12-03_my_tasks/parser_diff") if a.out is None else a.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps({"old_parser": version, "circuits": rows}, indent=1))
    kinds = Counter(d["kind"] for r in rows for d in r["diffs"])
    circuits = Counter(d["kind"] for r in rows for d in {x["kind"]: x for x in r["diffs"]}.values())
    warn = Counter(w for r in rows for w in r.get("warnings", []))
    lines = ["# Z1 parser difference regression (old agents/spice.py vs netlist_ir + adapter)", "",
             f"Old side: Alessio's original `{version['file']}` (git blob `{version['git_blob']}`, last commit "
             f"`{version['last_commit']}`). New side: `netlist_ir.parse_file` + `netlist_ir.adapter.to_netlist`.", "",
             "Compared: device ids, types, pin names, models; hierarchy; connectivity (the partition of pins "
             "into nets); net names; ports and their order; supply/ground roles.", "",
             f"{len(paths)} circuits; {sum(1 for r in rows if not r['diffs'])} with no difference.", "",
             "| kind | circuits | explanation |", "|---|---|---|"]
    for k, c in circuits.most_common():
        lines.append(f"| {k} | {c} | {EXPLAIN.get(k, '**unexplained: look at the JSON**')} |")
    lines += ["", f"0.2 parser warnings (circuits): {dict(warn.most_common())}", "", "## Per circuit", ""]
    for r in rows:
        if r["diffs"]:
            lines.append(f"- **{r['id']}**: " + "; ".join(
                f"{d['kind']} " + json.dumps({k: v for k, v in d.items() if k != 'kind'})[:240] for d in r["diffs"]))
    out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:16 + len(circuits)]))
    return 0 if not any(k not in EXPLAIN for k in kinds) else 1


if __name__ == "__main__":
    sys.exit(main())
