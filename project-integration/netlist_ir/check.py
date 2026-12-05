"""Check a netlist.json against IR v0 (ir_version 0.2).

Copied from members/Zhaoting-Zhou/code/ir/check.py; 2026-12-03 added: R6 refuses nets `0` and
`gnd` together while gnd_is_0 is false; R8 requires the cccs control in the same hierarchy scope.

Two layers:
1. JSON Schema (schemas/netlist.schema.json): shapes, types, pin sets per device type.
2. Cross-reference rules the schema cannot express (docs/ir_schema.md section 5).

check(ir) returns a list of problems; validate(ir) raises IRError if any.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parent / "schema" / "netlist.schema.json"


class IRError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _schema_problems(ir) -> list[str]:
    out = []
    for e in sorted(_validator().iter_errors(ir), key=lambda e: list(map(str, e.absolute_path))):
        where = "/".join(map(str, e.absolute_path)) or "(root)"
        out.append(f"schema: {where}: {e.message}")
    return out


def _cross_ref_problems(ir: dict) -> list[str]:
    out: list[str] = []
    devices = ir["devices"]
    nets = ir["nets"]

    # R1: device ids unique, case-insensitively (SPICE names are case-insensitive)
    by_id: dict[str, dict] = {}
    seen_lower: dict[str, str] = {}
    for d in devices:
        low = d["id"].lower()
        if low in seen_lower:
            out.append(f"duplicate device id {d['id']!r} (also {seen_lower[low]!r})")
        seen_lower[low] = d["id"]
        by_id[d["id"]] = d

    # R2: net names unique case-insensitively
    net_lower: dict[str, str] = {}
    for name in nets:
        low = name.lower()
        if low in net_lower:
            out.append(f"net names differ only by case: {net_lower[low]!r} vs {name!r}")
        net_lower[low] = name

    # R3: devices.pins and nets.pins describe exactly the same connections
    from_devices = {(d["id"], pin, net) for d in devices for pin, net in d["pins"].items()}
    from_nets = {(dev, pin, net) for net, n in nets.items() for dev, pin in n["pins"]}
    for dev, pin, net in sorted(from_devices - from_nets):
        out.append(f"{dev}.{pin} -> {net!r} is in devices but missing from nets")
    for dev, pin, net in sorted(from_nets - from_devices):
        out.append(f"nets[{net!r}] lists {dev}.{pin}, which devices do not connect there")

    # R4: canonical order (stable diffs): nets keys sorted, each pin list sorted
    if list(nets) != sorted(nets):
        out.append("nets keys are not sorted")
    for name, n in nets.items():
        if [list(p) for p in n["pins"]] != sorted(list(p) for p in n["pins"]):
            out.append(f"nets[{name!r}].pins is not sorted")

    # R5: ports and globals name existing nets; flat file (top null) has no ports
    for key in ("ports", "globals"):
        for name in ir[key]:
            if name not in nets:
                out.append(f"{key} lists {name!r}, which is not a net")
    if ir["top"] is None and ir["ports"]:
        out.append("ports given but top is null (flat file has no ports)")

    # R6: ground alias
    if ir["dialect"]["gnd_is_0"] and "gnd" in net_lower:
        out.append("dialect.gnd_is_0 is true but a net named 'gnd' remains (should be merged into '0')")
    if not ir["dialect"]["gnd_is_0"] and "0" in nets and "gnd" in net_lower:
        out.append("nets '0' and 'gnd' both used but dialect.gnd_is_0 is false (ground alias rule not set)")
    if "0" in nets and "0" not in ir["globals"]:
        out.append("net '0' is always global but is missing from globals")

    # R7: hierarchy: ids with a path come from a subckt; nets from a scope use the same prefix
    for d in devices:
        if "." in d["id"] and d["subckt"] is None:
            out.append(f"{d['id']}: hierarchical id but subckt is null")

    # R8: cccs control names an existing vsource
    for d in devices:
        if d["type"] == "cccs":
            ctl = by_id.get(d["control"])
            if ctl is None:
                out.append(f"{d['id']}: control {d['control']!r} is not a device")
            elif ctl["type"] != "vsource":
                out.append(f"{d['id']}: control {d['control']!r} is a {ctl['type']}, not a vsource")
            prefix = d["id"].rpartition(".")[0]
            if ctl is not None and d["control"].rpartition(".")[0] != prefix:
                out.append(f"{d['id']}: control {d['control']!r} is not in the same hierarchy scope "
                           f"(prefix {prefix or '(top)'!r})")

    # R9: role current_sense only on a 0 V vsource
    for d in devices:
        if d.get("role") == "current_sense":
            if d["type"] != "vsource" or d["value"]["number"] not in (0, 0.0):
                out.append(f"{d['id']}: role current_sense needs a 0 V vsource")

    # R10: warnings point at real devices
    for w in ir["warnings"]:
        if "device" in w and w["device"] not in by_id:
            out.append(f"warning {w['code']} names unknown device {w['device']!r}")
    return out


def check(ir) -> list[str]:
    problems = _schema_problems(ir)
    if problems:
        return problems  # cross-ref rules assume a well-shaped document
    return _cross_ref_problems(ir)


def validate(ir) -> None:
    problems = check(ir)
    if problems:
        raise IRError(problems)
