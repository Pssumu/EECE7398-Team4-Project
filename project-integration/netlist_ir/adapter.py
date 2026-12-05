"""0.2 netlist.json (the truth) -> agents.ir.Netlist (schema 0.1, what the downstream stages read).

Z2 in the work split; rules from members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1:

- decision 4: the 0.2 document stays the connectivity truth. This adapter only feeds
  Alessio's downstream stages (structure, placement, routing, L1/L2). Final verification
  compares the drawing with the original 0.2 document, never with this conversion.
- decision 1: v1 draws 4-pin MOS (n/p), R/C/L/V/I, diodes and 3-pin BJTs. A 4-pin BJT, a JFET,
  a CCCS or a MOS/BJT of unknown polarity cannot be shown without losing something, so the
  adapter refuses the whole circuit (AdapterError) and names each device, its source line and
  the missing capability. Nothing is pushed into `params` (Alessio update point 4).
- decision 3: role hints only decide drawing. `supply_nets` / `ground_nets` are the nets the
  parser's role hints call supply / ground (update point 2 / 8: rails come from role hints,
  not from guessing names). Nets are never merged here: the 0.2 nets are copied one to one.
- update point 3: an undefined subckt never reaches this point (the parser refuses it), and a
  SUBCKT black box is never produced.

    from netlist_ir import parse_file
    from netlist_ir.adapter import to_netlist
    n = to_netlist(parse_file("circuit.sp"))      # agents.ir.Netlist
"""
from __future__ import annotations

from agents.ir import Device, DeviceType, Instance, Netlist, check_netlist

from .check import check

SUPPORTED_IR = ("0.2",)

_PASSIVE = {"resistor": DeviceType.RESISTOR, "capacitor": DeviceType.CAPACITOR,
            "inductor": DeviceType.INDUCTOR, "vsource": DeviceType.VSOURCE, "isource": DeviceType.ISOURCE}


class AdapterError(ValueError):
    """The 0.2 document cannot be shown by v1 without losing information.

    problems: [{"code", "device"?, "line"?, "message"}], one per refused device (or one for the file).
    """

    def __init__(self, problems: list[dict]):
        self.problems = problems
        super().__init__("; ".join(p["message"] for p in problems))


def _refuse(d: dict, code: str, need: str) -> dict:
    return {"code": code, "device": d["id"], "line": d["line"],
            "message": f"{d['id']} (line {d['line']}{', subckt ' + d['subckt'] if d.get('subckt') else ''}): "
                       f"{need}"}


def _device(d: dict) -> tuple[Device | None, dict | None]:
    t = d["type"]
    params = dict(d.get("params", {}))
    if t in _PASSIVE:
        raw = d["value"]["raw"]
        if raw:
            params = {"value": raw, **params}
        return Device(d["id"], _PASSIVE[t], {"P": d["pins"]["p"], "N": d["pins"]["n"]}, params), None
    if t == "mosfet":
        pol = d["polarity"]
        if pol not in ("n", "p"):
            return None, _refuse(d, "unknown_polarity", "MOS polarity is unknown; v1 needs n or p to draw the symbol")
        dtype = DeviceType.NMOS if pol == "n" else DeviceType.PMOS
        return Device(d["id"], dtype, {k.upper(): v for k, v in d["pins"].items()}, params, d["model"]), None
    if t == "bjt":
        pol = d["polarity"]
        if pol not in ("npn", "pnp"):
            return None, _refuse(d, "unknown_polarity", "BJT polarity is unknown; v1 needs npn or pnp")
        if "s" in d["pins"]:
            return None, _refuse(d, "bjt_substrate", "4-pin BJT (substrate pin s); v1 draws only C B E")
        dtype = DeviceType.NPN if pol == "npn" else DeviceType.PNP
        return Device(d["id"], dtype, {k.upper(): v for k, v in d["pins"].items()}, params, d["model"]), None
    if t == "diode":
        return Device(d["id"], DeviceType.DIODE, {"A": d["pins"]["a"], "K": d["pins"]["k"]}, params, d["model"]), None
    if t == "jfet":
        return None, _refuse(d, "unsupported_type", "JFET; not in the v1 device set")
    if t == "cccs":
        return None, _refuse(d, "unsupported_type", "CCCS (F); not in the v1 device set")
    return None, _refuse(d, "unsupported_type", f"device type {t!r} is not in the v1 device set")


def _hierarchy(devices: list[dict]) -> list[Instance]:
    """Instances from the hierarchical ids (outer first). 0.2 keeps each device's subckt name but
    not the instance port bindings, so Instance.ports stays empty."""
    insts: dict[str, Instance] = {}
    for d in devices:
        path = d["id"].rpartition(".")[0]
        if not path:
            continue
        parts = path.split(".")
        for k in range(1, len(parts) + 1):
            p = ".".join(parts[:k])
            insts.setdefault(p, Instance(p, "", {}))
        insts[path].subckt = d["subckt"]
        insts[path].devices.append(d["id"])
    return [insts[p] for p in sorted(insts, key=lambda p: (p.count("."), p))]


def to_netlist(ir: dict, name: str | None = None) -> Netlist:
    """0.2 document -> agents.ir.Netlist; raises AdapterError if v1 cannot show it."""
    if not isinstance(ir, dict) or ir.get("ir_version") not in SUPPORTED_IR:
        got = ir.get("ir_version") if isinstance(ir, dict) else type(ir).__name__
        raise AdapterError([{"code": "unsupported_version", "message": f"ir_version {got!r} is not {SUPPORTED_IR}"}])
    problems = check(ir)
    if problems:
        raise AdapterError([{"code": "invalid_netlist", "message": p} for p in problems])
    devices, refused = [], []
    for d in ir["devices"]:
        dev, why = _device(d)
        if why:
            refused.append(why)
        else:
            devices.append(dev)
    if refused:
        raise AdapterError(refused)

    def role(kind: str) -> list[str]:
        return sorted(n for n, v in ir["nets"].items() if (v.get("role") or {}).get("kind") == kind)

    circuit = name or ir["top"] or ir["source"]["file"].rsplit(".", 1)[0]
    out = Netlist(circuit, devices, list(ir["ports"]), role("supply"), role("ground"),
                  source_file=ir["source"]["file"], hierarchy=_hierarchy(ir["devices"]))
    bad = check_netlist(out)
    if bad:                                   # should not happen for a valid 0.2 document
        raise AdapterError([{"code": "invalid_conversion", "message": p} for p in bad])
    return out
