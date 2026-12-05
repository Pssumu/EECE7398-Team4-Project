"""
Stage 1, netlist parsing: a SPICE netlist into agents.ir.Netlist (netlist.json). A stand-in until
Zhaoting's parser arrives; the output format (agents/ir.py, Netlist) is the interface.

    from agents.spice import read_spice
    netlist = read_spice("datasets/verified93/spice/ag-1006.sp")

    python -m agents.spice IN.sp [-o netlist.json] [--subckt NAME] [--no-flatten]

Supported (what the datasets and usual hand-written netlists contain):
    *  comments, "+" continuation lines, inline comments after " $" or " ;"
    .subckt NAME ports... / .ends    the circuit: the top level if it has devices, else the only .subckt
                                     (or the one named with subckt=...)
    .global NETS                     global nets: never renamed inside an instance
    .end; other dot commands (.model, .param, .include, ...) are skipped
    Mxx D G S B model [k=v ...]
    Qxx C B E model [area] [k=v ...]       a 4th (substrate) node is refused: v1 draws only C B E
    Dxx A K model [area]
    Rxx / Cxx / Lxx n1 n2 [value] [k=v ...]
    Vxx / Ixx n+ n- [source spec ...]         current flows n+ -> source -> n-
    Xxx nodes... subckt [k=v ...]             an instance (the hierarchy, below)
Anything else (E, F, G, H, B, S, W, K, T, ...) raises ValueError naming the line: better to stop than
to drop a device.

Hierarchy (.subckt instances). With flatten=True (default) an instance of a .subckt defined in the
file is replaced by that subckt's devices, recursively, in SPICE's naming: instance X1's device M1
becomes "X1.M1", its inner net n1 becomes "X1.n1", its ports become the nets the instance ties
them to; node 0 and .global nets keep their names. Each instance is recorded in
Netlist.hierarchy (path, subckt, port map, its devices), so the hierarchy survives in
netlist.json. An instance of a subckt the file does not define raises ValueError (no black box);
only flatten=False keeps instances as SUBCKT devices on purpose. A port count that does not match
the .subckt line, or a subckt that contains itself, raises ValueError.

2026-12-03 (members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1, Alessio update points 1-4):
  - the formal flow no longer reads SPICE here: it uses netlist_ir (Zhaoting's 0.2 parser) and
    netlist_ir.adapter, and verifies against the 0.2 document (agents/pipeline.run_from_spice).
    This reader stays for the dataset scripts and the existing tests;
  - a subckt-local net called vdd / vss / gnd ... is NOT merged with the top-level net of the same
    name any more: nets are the same only by port binding, node 0 and .global (decision 3);
  - an undefined subckt is an error, not a black box; a BJT substrate node is an error, not
    params["substrate"].
As in SPICE, the first line is the title and is skipped (our dataset files start with a comment
there). For a netlist snippet without a title, pass first_line_title=False.

Names are kept as written. Supply and ground nets are guessed by name (VDD, VCC, AVDD... and
0, GND, VSS, AGND...) for supply_nets / ground_nets only: a drawing hint, never used to merge nets.
"""
from __future__ import annotations

import re
from pathlib import Path

from agents.ir import Device, DeviceType, Instance, Netlist, check_netlist, save_json

GROUND_NAMES = {"0", "gnd", "gnd!", "vss", "vss!", "agnd", "dgnd", "avss"}
SUPPLY_NAMES = {"vdd", "vdd!", "vcc", "avdd", "vdda", "dvdd"}

TWO_TERMINAL = {"R": DeviceType.RESISTOR, "C": DeviceType.CAPACITOR, "L": DeviceType.INDUCTOR}
SOURCES = {"V": DeviceType.VSOURCE, "I": DeviceType.ISOURCE}


def _split(tokens: list[str]) -> tuple[list[str], dict[str, str]]:
    """Positional tokens and k=v parameters ("w = 1u" is joined first)."""
    joined = re.sub(r"\s*=\s*", "=", " ".join(tokens)).split()
    pos = [t for t in joined if "=" not in t]
    params = dict(t.split("=", 1) for t in joined if "=" in t)
    return pos, params


def _mos_type(model: str) -> DeviceType:
    """By the model name, as the Analog Canvas comparison does: pmos/pfet/pch, nmos/nfet/nch."""
    if re.search(r"pmos|pfet|pch", model, re.I):
        return DeviceType.PMOS
    if re.search(r"nmos|nfet|nch", model, re.I):
        return DeviceType.NMOS
    raise ValueError(f"cannot tell NMOS from PMOS by the model name {model!r}")


def _is_number(token: str) -> bool:
    return bool(re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?[a-z]*", token, re.I))


def parse_element(line: str) -> Device:
    tok = line.split()
    name, letter = tok[0], tok[0][0].upper()
    pos, params = _split(tok[1:])
    if letter == "M":
        if len(pos) < 5:
            raise ValueError(f"{name}: a MOS needs D G S B and a model")
        d, g, s, b, model = pos[:5]
        return Device(name, _mos_type(model), {"D": d, "G": g, "S": s, "B": b}, params, model)
    if letter == "Q":
        if len(pos) == 4 or (len(pos) == 5 and _is_number(pos[4])):
            c, b, e, model = pos[:4]
        elif len(pos) >= 5:
            raise ValueError(f"{name}: a 4-pin BJT (substrate node {pos[3]!r}) is not supported in v1")
        else:
            raise ValueError(f"{name}: a BJT needs C B E and a model")
        ml = model.lower()
        dtype = DeviceType.PNP if "pnp" in ml else DeviceType.NPN if "npn" in ml else None
        if dtype is None:
            raise ValueError(f"{name}: cannot tell NPN from PNP by the model name {model!r}")
        return Device(name, dtype, {"C": c, "B": b, "E": e}, params, model)
    if letter == "D":
        if len(pos) < 3:
            raise ValueError(f"{name}: a diode needs A K and a model")
        return Device(name, DeviceType.DIODE, {"A": pos[0], "K": pos[1]}, params, pos[2])
    if letter in TWO_TERMINAL or letter in SOURCES:
        if len(pos) < 2:
            raise ValueError(f"{name}: needs two nodes")
        rest = " ".join(pos[2:])
        if rest:
            params = {"value": rest, **params}
        dtype = TWO_TERMINAL.get(letter) or SOURCES[letter]
        return Device(name, dtype, {"P": pos[0], "N": pos[1]}, params)
    if letter == "X":
        if len(pos) < 2:
            raise ValueError(f"{name}: a subcircuit instance needs nodes and a subckt name")
        *nodes, sub = pos
        return Device(name, DeviceType.SUBCKT, {f"p{i}": n for i, n in enumerate(nodes)}, params, sub)
    raise ValueError(f"{name}: element type {letter!r} is not supported")


def _logical_lines(text: str) -> list[tuple[int, str]]:
    """Logical lines with the number of the physical line each starts on (1 = the first line given)."""
    lines: list[tuple[int, str]] = []
    for k, raw in enumerate(text.splitlines(), 1):
        line = re.split(r"\s[$;]", raw, maxsplit=1)[0].rstrip()
        if not line.strip() or line.lstrip().startswith("*"):
            continue
        if line.lstrip().startswith("+") and lines:
            lines[-1] = (lines[-1][0], lines[-1][1] + " " + line.lstrip()[1:])
        else:
            lines.append((k, line.strip()))
    return lines


def read_spice(source: str | Path, name: str | None = None, first_line_title: bool = True,
               flatten: bool = True) -> Netlist:
    """Read a SPICE file (path) or text into a Netlist."""
    path = Path(source) if isinstance(source, Path) or (
        "\n" not in str(source) and Path(str(source)).suffix.lower() in (".sp", ".cir", ".spice", ".net")) else None
    text = path.read_text(encoding="utf-8", errors="replace") if path else str(source)
    offset = 0
    if first_line_title:
        text = text.split("\n", 1)[1] if "\n" in text else ""
        offset = 1
    where = str(path) if path else "netlist"
    top: list[Device] = []
    subckts: dict[str, tuple[list[str], list[Device]]] = {}
    globals_: set[str] = set()
    current: str | None = None
    for k, line in _logical_lines(text):
        tok = line.split()
        key = tok[0].lower()
        try:
            if key == ".subckt":
                if current is not None:
                    raise ValueError(f".subckt {tok[1]} inside .subckt {current} (nested definitions are not supported)")
                current = tok[1]
                ports, _ = _split(tok[2:])
                subckts[current] = ([p for p in ports if p.lower() != "params:"], [])
                continue
            if key == ".ends":
                current = None
                continue
            if key == ".global":
                globals_.update(tok[1:])
                continue
            if key.startswith("."):
                continue
            (subckts[current][1] if current else top).append(parse_element(line))
        except (ValueError, IndexError) as e:
            raise ValueError(f"{where}, line {k + offset}: {e}") from None
    if top:
        circuit, ports, devices = name or (path.stem if path else "top"), [], top
    elif name in subckts:
        circuit, (ports, devices) = name, subckts[name]
    else:
        used = {d.model for _, ds in subckts.values() for d in ds if d.type is DeviceType.SUBCKT}
        roots = [s for s in subckts if s not in used]
        if len(subckts) == 1 or len(roots) == 1:
            circuit = roots[0] if roots else next(iter(subckts))
            ports, devices = subckts[circuit]
        else:
            raise ValueError(f"several .subckt and no top-level devices: pick one of {sorted(subckts)}")
    keep = set(globals_) | {"0"}                      # the only names shared by every scope
    hierarchy: list[Instance] = []
    if flatten:
        devices = _flatten(devices, subckts, "", keep, hierarchy, (circuit,))
    nets = {n for d in devices for n in d.pins.values()} | set(ports)
    return Netlist(
        name=circuit, devices=devices, ports=list(ports),
        supply_nets=sorted(n for n in nets if n.lower() in SUPPLY_NAMES),
        ground_nets=sorted(n for n in nets if n.lower() in GROUND_NAMES),
        source_file=str(path) if path else None, hierarchy=hierarchy)


def _is_rail(net: str) -> bool:
    return net.lower() in SUPPLY_NAMES or net.lower() in GROUND_NAMES


def _flatten(devices: list[Device], subckts: dict, prefix: str, keep: set[str], out: list[Instance],
             stack: tuple[str, ...]) -> list[Device]:
    """The devices with every instance of a known .subckt replaced by its devices, recursively. The
    given devices have local ids (prefix is added here) and nets already in the parent's names."""
    flat: list[Device] = []
    for d in devices:
        full = prefix + d.id
        if d.type is DeviceType.SUBCKT and d.model not in subckts:
            raise ValueError(f"{full}: subckt {d.model!r} is not defined in the file (no black boxes)")
        if d.type is not DeviceType.SUBCKT:
            flat.append(Device(full, d.type, dict(d.pins), dict(d.params), d.model))
            continue
        if d.model in stack:
            raise ValueError(f"subckt {d.model} contains itself ({' > '.join([*stack, d.model])})")
        sub_ports, sub_devices = subckts[d.model]
        nodes = [d.pins[f"p{i}"] for i in range(len(d.pins))]
        if len(nodes) != len(sub_ports):
            raise ValueError(f"{full}: {len(nodes)} nodes for subckt {d.model}, which has "
                             f"{len(sub_ports)} ports ({' '.join(sub_ports)})")
        tie = dict(zip(sub_ports, nodes))

        def rename(net: str, tie=tie, full=full) -> str:
            if net in tie:
                return tie[net]
            if net in keep:
                return net
            return f"{full}.{net}"
        inner = [Device(x.id, x.type, {p: rename(n) for p, n in x.pins.items()}, dict(x.params), x.model)
                 for x in sub_devices]
        inst = Instance(full, d.model, tie)
        out.append(inst)
        inst.devices = [f"{full}.{x.id}" for x in inner if x.type is not DeviceType.SUBCKT or x.model not in subckts]
        flat.extend(_flatten(inner, subckts, full + ".", keep, out, (*stack, d.model)))
    return flat

def write_netlist_json(n: Netlist, path: str | Path) -> list[str]:
    """netlist.json, after the consistency checks of agents/ir.py; returns their findings ([] = clean)."""
    problems = check_netlist(n)
    save_json(n, path)
    return problems


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m agents.spice", description="SPICE netlist -> netlist.json")
    ap.add_argument("spice")
    ap.add_argument("-o", "--out", default="netlist.json")
    ap.add_argument("--subckt", default=None, help="the .subckt to read when the file has no top level")
    ap.add_argument("--no-flatten", action="store_true", help="keep .subckt instances as SUBCKT devices")
    a = ap.parse_args(argv)
    n = read_spice(Path(a.spice), name=a.subckt, flatten=not a.no_flatten)
    problems = write_netlist_json(n, a.out)
    print(f"{a.out}: {n.name}, {len(n.devices)} devices, {len(n.nets())} nets, {len(n.hierarchy)} instances")
    for p in problems:
        print("  check:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())