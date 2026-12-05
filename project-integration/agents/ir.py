"""
Shared data format (IR) for the netlist-to-schematic pipeline.

Three JSON files, each answering one question:

    netlist.json   -> WHAT CONNECTS TO WHAT    ground truth; nobody edits it after parsing
    structure.json -> WHAT THE PARTS ARE FOR   derived from the netlist by graph analysis
    layout.json    -> WHERE THINGS ARE DRAWN   the only file the L1 / L2 agents change

All three refer to devices and nets by the same string ids ("M1", "VOUT"), so any
file can be checked against the netlist (see check_* functions at the bottom).

Coordinate convention (same as SVG and the Analog Canvas gallery):
    - integer grid units; the renderer multiplies by Layout.grid pixels
    - x grows to the RIGHT, y grows DOWNWARD  ->  "top of the drawing" = smallest y

Quick glossary for non-circuit people:
    net        a set of pins that are electrically the same wire (named, e.g. "VOUT")
    pin        a terminal of a device: MOS has D(rain), G(ate), S(ource), B(ulk)
    supply     the positive power net (VDD), drawn as a bar at the TOP
    ground     the 0 V / negative net (VSS, GND, "0"), drawn at the BOTTOM
    port       a net that leaves the circuit (input, output, bias pin)
"""
from __future__ import annotations

import json
import types
from dataclasses import MISSING, dataclass, field, fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Union, get_args, get_origin, get_type_hints

SCHEMA_VERSION = "0.1"


# =============================================================================
# netlist.json  -  WHAT CONNECTS TO WHAT
# =============================================================================

class DeviceType(str, Enum):
    NMOS = "nmos"            # n-channel transistor (pulls toward ground)
    PMOS = "pmos"            # p-channel transistor (pulls toward supply)
    NPN = "npn"              # bipolar transistors (bandgap references use them)
    PNP = "pnp"
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    DIODE = "diode"
    VSOURCE = "vsource"      # independent voltage source
    ISOURCE = "isource"      # independent current source
    SUBCKT = "subckt"        # instance of another .subckt (hierarchy); pins are free-form


# Allowed pin names per device type. Two-terminal parts use P (positive) / N (negative).
# Current source: SPICE convention, current flows from P through the source to N.
PIN_NAMES: dict[DeviceType, tuple[str, ...]] = {
    DeviceType.NMOS: ("D", "G", "S", "B"),
    DeviceType.PMOS: ("D", "G", "S", "B"),
    DeviceType.NPN: ("C", "B", "E"),
    DeviceType.PNP: ("C", "B", "E"),
    DeviceType.RESISTOR: ("P", "N"),
    DeviceType.CAPACITOR: ("P", "N"),
    DeviceType.INDUCTOR: ("P", "N"),
    DeviceType.DIODE: ("A", "K"),        # anode, cathode
    DeviceType.VSOURCE: ("P", "N"),
    DeviceType.ISOURCE: ("P", "N"),
    DeviceType.SUBCKT: (),               # empty = any names allowed
}

# Pins that must be present. MOS bulk (B) is optional: textbook figures usually omit it.
REQUIRED_PINS: dict[DeviceType, tuple[str, ...]] = {
    **PIN_NAMES,
    DeviceType.NMOS: ("D", "G", "S"),
    DeviceType.PMOS: ("D", "G", "S"),
}


@dataclass
class Device:
    """One circuit element, e.g. transistor M1 or resistor R2."""
    id: str                                   # instance name: "M1", "R2", "C1"
    type: DeviceType
    pins: dict[str, str]                      # pin -> net: {"D": "N1", "G": "INP", "S": "TAIL", "B": "VSS"}
    params: dict[str, str] = field(default_factory=dict)  # as written: {"W": "10u", "L": "1u"} / {"value": "1k"}
    model: str | None = None                  # SPICE model or subckt name: "nmos_model"


@dataclass
class Instance:
    """One .subckt instance, flattened into the netlist (the hierarchy is kept here, not in the ids'
    meaning): instance X1 of subckt "inv" has its devices as "X1.M1", "X1.M2" and its inner nets
    as "X1.n1"; its ports are the parent's nets."""
    path: str                                 # "X1", or "X1.X3" for an instance inside X1
    subckt: str                               # the .subckt name
    ports: dict[str, str]                     # subckt port -> the net it is tied to in the parent
    devices: list[str] = field(default_factory=list)      # flattened ids of the devices directly in it


@dataclass
class Netlist:
    """The circuit's connectivity. This is the ground truth every later stage is verified against."""
    name: str                                 # circuit / subckt name
    devices: list[Device]
    ports: list[str] = field(default_factory=list)        # nets visible from outside (.subckt pin list)
    supply_nets: list[str] = field(default_factory=list)  # positive supplies: ["VDD"]
    ground_nets: list[str] = field(default_factory=list)  # ground / negative supplies: ["VSS", "0"]
    source_file: str | None = None            # provenance: SPICE path or "gallery:<id>"
    hierarchy: list[Instance] = field(default_factory=list)   # flattened .subckt instances (outer first)

    def device(self, device_id: str) -> Device:
        for d in self.devices:
            if d.id == device_id:
                return d
        raise KeyError(device_id)

    def nets(self) -> dict[str, list[tuple[str, str]]]:
        """net name -> list of (device id, pin) touching it."""
        out: dict[str, list[tuple[str, str]]] = {}
        for d in self.devices:
            for pin, net in d.pins.items():
                out.setdefault(net, []).append((d.id, pin))
        return out


# =============================================================================
# structure.json  -  WHAT THE PARTS ARE FOR
# =============================================================================

class BlockKind(str, Enum):
    DIFF_PAIR = "diff_pair"              # 2 matched transistors sharing a source node; inputs on the gates
    CURRENT_MIRROR = "current_mirror"    # a diode-connected device copies its current to others (shared gate)
    CASCODE = "cascode"                  # transistors stacked drain-on-source (more gain / output resistance)
    CASCODE_MIRROR = "cascode_mirror"    # current mirror built from cascode stacks
    TAIL_SOURCE = "tail_source"          # current source feeding a differential pair
    COMMON_SOURCE = "common_source"      # basic gain transistor: input on gate, output on drain
    SOURCE_FOLLOWER = "source_follower"  # buffer: input on gate, output on source
    COMMON_GATE = "common_gate"          # input on source, output on drain
    ACTIVE_LOAD = "active_load"          # transistor used as a load resistor
    PASSIVE_LOAD = "passive_load"        # resistor / capacitor load
    BIAS = "bias"                        # devices that only generate bias voltages / currents
    COMPENSATION = "compensation"        # Miller capacitor / nulling resistor between stages
    CMFB = "cmfb"                        # common-mode feedback (fully differential circuits)
    OTHER = "other"


class StageRole(str, Enum):
    INPUT = "input"      # first stage, receives the circuit inputs
    GAIN = "gain"        # intermediate gain stage
    OUTPUT = "output"    # drives the circuit output
    BUFFER = "buffer"    # unity-gain buffer (e.g. source follower)


class NetRole(str, Enum):
    SUPPLY = "supply"
    GROUND = "ground"
    INPUT = "input"
    OUTPUT = "output"
    BIAS = "bias"          # bias voltage/current line (DC only)
    CLOCK = "clock"        # comparators / switched-capacitor circuits
    FEEDBACK = "feedback"  # carries a signal back from a later stage
    INTERNAL = "internal"  # everything else


@dataclass
class Block:
    """A recognised building block: a few devices that are always drawn together."""
    id: str                                   # "B1"
    kind: BlockKind
    devices: list[str]
    roles: dict[str, str] = field(default_factory=dict)  # device -> role: {"M3": "reference", "M4": "output"}


@dataclass
class Stage:
    """A signal-processing stage. Textbooks draw stages left-to-right in signal order."""
    id: str                                   # "S1"
    order: int                                # 0 = first stage after the inputs = left-most
    role: StageRole
    blocks: list[str]                         # Block ids in this stage
    devices: list[str]                        # every device in the stage (blocks + loose devices)
    input_nets: list[str] = field(default_factory=list)
    output_nets: list[str] = field(default_factory=list)


@dataclass
class SymmetryGroup:
    """Matched devices drawn as mirror images about ONE shared vertical axis."""
    id: str                                   # "AX1"
    pairs: list[tuple[str, str]]              # (left, right): [("M1", "M2"), ("M3", "M4")]
    on_axis: list[str] = field(default_factory=list)  # self-symmetric devices centred on the axis: ["M5"]


@dataclass
class Structure:
    """What the circuit's parts are for. Produced by graph analysis of the netlist."""
    circuit: str
    blocks: list[Block] = field(default_factory=list)
    stages: list[Stage] = field(default_factory=list)              # signal stages, sorted by order
    symmetry: list[SymmetryGroup] = field(default_factory=list)
    cascode_chains: list[list[str]] = field(default_factory=list)  # vertical stacks, listed top -> bottom
    bias_devices: list[str] = field(default_factory=list)          # bias network (textbooks: drawn apart, usually left)
    net_roles: dict[str, NetRole] = field(default_factory=dict)
    differential: bool = False                # fully differential -> one symmetry axis through the whole circuit
    coupled: list[list[str]] = field(default_factory=list)         # strongly coupled device groups: joined
                                              # through drain/source nets, rails excluded (channel-connected)


# =============================================================================
# layout.json  -  WHERE THINGS ARE DRAWN
# =============================================================================

class Mirror(str, Enum):
    NONE = "none"
    HORIZONTAL = "horizontal"  # flip left <-> right (e.g. gate moves to the other side)
    VERTICAL = "vertical"      # flip top <-> bottom


class Side(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    TOP = "top"
    BOTTOM = "bottom"


class PortStyle(str, Enum):
    """Razavi's terminal symbols: an open circle for a signal input/output, a filled dot for a bias input."""
    OPEN = "open"
    FILLED = "filled"


@dataclass
class Placement:
    """Position and orientation of one device symbol."""
    device: str                               # Device.id
    x: int                                    # symbol centre, grid units
    y: int
    rotation: int = 0                         # 0 / 90 / 180 / 270 degrees, clockwise on screen
    mirror: Mirror = Mirror.NONE              # applied BEFORE rotation
    group: str | None = None                  # Block or Stage id this device was placed with
    show_body: bool | None = None             # MOS: body terminal drawn (4-terminal symbol or a drawn
                                              # body wire); False = 3-terminal symbol; None = unknown


@dataclass
class PortPlacement:
    """A circuit pin symbol (input / output / bias) and the edge it faces."""
    net: str
    x: int
    y: int
    side: Side
    style: PortStyle | None = None            # open circle / filled dot; None = unknown


@dataclass
class Rail:
    """A horizontal supply or ground line."""
    net: str
    y: int
    x_min: int
    x_max: int


@dataclass
class NetLabel:
    """A name tag on a pin, used instead of drawing a long wire."""
    net: str
    x: int
    y: int


@dataclass
class Wire:
    """A routed connection. Manhattan: consecutive points share x or y."""
    net: str
    points: list[tuple[int, int]]


@dataclass
class Layout:
    """Where everything is drawn. Agents edit placements/ports/rails/labels; only the router writes wires."""
    circuit: str
    placements: list[Placement]
    ports: list[PortPlacement] = field(default_factory=list)
    rails: list[Rail] = field(default_factory=list)
    labels: list[NetLabel] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    grid: int = 10                            # pixels per grid unit when rendered
    produced_by: str = "unknown"              # "baseline", "l1_agent/iter3", "gallery:<id>"

    def placement(self, device_id: str) -> Placement:
        for p in self.placements:
            if p.device == device_id:
                return p
        raise KeyError(device_id)


# =============================================================================
# Symbol geometry  -  where each pin sits on a symbol
# =============================================================================
# Canonical orientation (rotation 0, no mirror), grid units, y down.
# Textbook default: NMOS drain up / source down; PMOS source up / drain down; gate on the left.
# The renderer must draw symbols with these pin positions so checks and drawing agree.
# Pin positions are those of the Analog Canvas built-in (Razavi-style) symbols, divided by its
# 10 px grid, so gallery layouts carry over exactly (packages/symbols/src/razavi-catalog.generated.ts):
# the MOS channel sits one unit right of the centre (D and S at x = +1), a BJT base is 3 units
# out, an inductor is 6 units long, and a diode lies horizontally (anode left).

@dataclass(frozen=True)
class SymbolSpec:
    width: int
    height: int
    pins: dict[str, tuple[int, int]]          # pin -> (dx, dy) offset from the symbol centre


SYMBOLS: dict[DeviceType, SymbolSpec] = {
    DeviceType.NMOS: SymbolSpec(4, 4, {"D": (1, -2), "G": (-2, 0), "S": (1, 2), "B": (2, 0)}),
    DeviceType.PMOS: SymbolSpec(4, 4, {"S": (1, -2), "G": (-2, 0), "D": (1, 2), "B": (2, 0)}),
    DeviceType.NPN: SymbolSpec(6, 4, {"C": (0, -2), "B": (-3, 0), "E": (0, 2)}),
    DeviceType.PNP: SymbolSpec(6, 4, {"E": (0, -2), "B": (-3, 0), "C": (0, 2)}),
    DeviceType.RESISTOR: SymbolSpec(2, 4, {"P": (0, -2), "N": (0, 2)}),
    DeviceType.CAPACITOR: SymbolSpec(2, 4, {"P": (0, -2), "N": (0, 2)}),
    DeviceType.INDUCTOR: SymbolSpec(2, 6, {"P": (0, -3), "N": (0, 3)}),
    DeviceType.DIODE: SymbolSpec(4, 2, {"A": (-2, 0), "K": (2, 0)}),
    DeviceType.VSOURCE: SymbolSpec(4, 4, {"P": (0, -2), "N": (0, 2)}),
    DeviceType.ISOURCE: SymbolSpec(4, 4, {"P": (0, -2), "N": (0, 2)}),
}


def _transform(dx: int, dy: int, p: Placement) -> tuple[int, int]:
    """Apply the placement's mirror, then its clockwise rotation, to an offset."""
    if p.mirror is Mirror.HORIZONTAL:
        dx = -dx
    elif p.mirror is Mirror.VERTICAL:
        dy = -dy
    for _ in range((p.rotation // 90) % 4):
        dx, dy = -dy, dx                      # 90 deg clockwise with y pointing down
    return dx, dy


def pin_position(p: Placement, dtype: DeviceType, pin: str) -> tuple[int, int]:
    """Absolute grid position of a device pin after mirror + rotation."""
    dx, dy = _transform(*SYMBOLS[dtype].pins[pin], p)
    return p.x + dx, p.y + dy


def bbox(p: Placement, dtype: DeviceType) -> tuple[int, int, int, int]:
    """Symbol bounding box (x_min, y_min, x_max, y_max) in grid units."""
    spec = SYMBOLS[dtype]
    w, h = (spec.height, spec.width) if p.rotation % 180 == 90 else (spec.width, spec.height)
    return p.x - w // 2, p.y - h // 2, p.x + w - w // 2, p.y + h - h // 2


# =============================================================================
# JSON (de)serialisation
# =============================================================================

def to_dict(obj: Any) -> Any:
    """Dataclass tree -> plain JSON-ready dict/list/str/int."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_dict(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (list, tuple)):
        return [to_dict(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj


def from_dict(cls: type, data: Any) -> Any:
    """Plain dict -> dataclass tree, using the type hints (enums, tuples, nested lists...)."""
    return _decode(cls, data)


class IRFormatError(ValueError):
    """A JSON file does not have the shape of the dataclass it is read into (wrong version,
    a field of the wrong type, a point that is not [x, y], a missing or unknown field)."""


_SCALARS = {str: "a string", int: "an integer", float: "a number", bool: "true/false"}


def _decode(tp: Any, value: Any, where: str = "$") -> Any:
    """Plain JSON value -> typed value. Every field is checked against its type hint, so a bad
    file fails here with the path of the bad field instead of deep inside a later stage
    (Alessio update point 5, members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1)."""
    origin = get_origin(tp)
    if origin in (Union, types.UnionType):    # Optional[X] / X | None
        if value is None:
            if type(None) in get_args(tp):
                return None
            raise IRFormatError(f"{where}: null is not allowed")
        inner = [a for a in get_args(tp) if a is not type(None)]
        errors = []
        for a in inner:
            try:
                return _decode(a, value, where)
            except IRFormatError as e:
                errors.append(str(e))
        raise IRFormatError(errors[0] if len(errors) == 1 else f"{where}: none of {inner} fits: {errors}")
    if origin is list:
        if not isinstance(value, list):
            raise IRFormatError(f"{where}: expected a list, got {type(value).__name__}")
        (arg,) = get_args(tp)
        return [_decode(arg, v, f"{where}[{i}]") for i, v in enumerate(value)]
    if origin is tuple:
        if not isinstance(value, (list, tuple)):
            raise IRFormatError(f"{where}: expected a list, got {type(value).__name__}")
        args = get_args(tp)
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(_decode(args[0], v, f"{where}[{i}]") for i, v in enumerate(value))
        if len(value) != len(args):
            raise IRFormatError(f"{where}: expected {len(args)} values, got {len(value)} ({value!r})")
        return tuple(_decode(a, v, f"{where}[{i}]") for i, (a, v) in enumerate(zip(args, value)))
    if origin is dict:
        if not isinstance(value, dict):
            raise IRFormatError(f"{where}: expected an object, got {type(value).__name__}")
        k_tp, v_tp = get_args(tp)
        return {_decode(k_tp, k, f"{where}.<key>"): _decode(v_tp, v, f"{where}.{k}") for k, v in value.items()}
    if isinstance(tp, type) and issubclass(tp, Enum):
        try:
            return tp(value)
        except ValueError:
            raise IRFormatError(f"{where}: {value!r} is not one of {[e.value for e in tp]}") from None
    if isinstance(tp, type) and is_dataclass(tp):
        if not isinstance(value, dict):
            raise IRFormatError(f"{where}: expected an object for {tp.__name__}, got {type(value).__name__}")
        hints = get_type_hints(tp)
        names = {f.name for f in fields(tp)}
        unknown = set(value) - names
        if unknown:
            raise IRFormatError(f"{where}: {tp.__name__}: unknown fields {sorted(unknown)}")
        required = {f.name for f in fields(tp) if f.default is MISSING and f.default_factory is MISSING}
        if missing := sorted(required - set(value)):
            raise IRFormatError(f"{where}: {tp.__name__}: missing fields {missing}")
        return tp(**{k: _decode(hints[k], v, f"{where}.{k}") for k, v in value.items()})
    if tp in _SCALARS:
        ok = isinstance(value, tp) and not (tp is not bool and isinstance(value, bool))
        if tp is float and isinstance(value, int) and not isinstance(value, bool):
            ok = True
        if not ok:
            raise IRFormatError(f"{where}: expected {_SCALARS[tp]}, got {value!r}")
    return value


def save_json(obj: Any, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": SCHEMA_VERSION, **to_dict(obj)}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_json(cls: type, path: str | Path) -> Any:
    """Read a file written by save_json. Refuses another schema_version (or none) and any field of
    the wrong type (IRFormatError)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise IRFormatError(f"{path}: expected a JSON object")
    version = data.pop("schema_version", None)
    if version != SCHEMA_VERSION:
        raise IRFormatError(f"{path}: schema_version {version!r}, this reader knows {SCHEMA_VERSION!r}")
    return from_dict(cls, data)


# =============================================================================
# Consistency checks  -  return a list of human-readable problems ([] = OK)
# =============================================================================

def check_netlist(n: Netlist) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    for d in n.devices:
        if d.id in seen:
            errors.append(f"duplicate device id {d.id}")
        seen.add(d.id)
        allowed, required = PIN_NAMES[d.type], REQUIRED_PINS[d.type]
        if allowed:
            if not set(required) <= set(d.pins):
                errors.append(f"{d.id}: missing pins {sorted(set(required) - set(d.pins))}")
            if not set(d.pins) <= set(allowed):
                errors.append(f"{d.id}: unknown pins {sorted(set(d.pins) - set(allowed))}")
    connected = set(n.nets())
    for net in [*n.ports, *n.supply_nets, *n.ground_nets]:
        if net not in connected:
            errors.append(f"net {net} is listed but touches no device")
    for inst in n.hierarchy:
        for dev in inst.devices:
            if dev not in seen:
                errors.append(f"instance {inst.path}: device {dev} is not in the netlist")
    return errors


def check_structure(n: Netlist, s: Structure) -> list[str]:
    errors: list[str] = []
    dev_ids = {d.id for d in n.devices}
    types_by_id = {d.id: d.type for d in n.devices}
    block_ids = {b.id for b in s.blocks}

    def unknown(where: str, ids: list[str]) -> None:
        bad = [i for i in ids if i not in dev_ids]
        if bad:
            errors.append(f"{where}: unknown devices {bad}")

    for b in s.blocks:
        unknown(f"block {b.id}", b.devices)
        unknown(f"block {b.id} roles", list(b.roles))
    for st in s.stages:
        unknown(f"stage {st.id}", st.devices)
        if bad := [b for b in st.blocks if b not in block_ids]:
            errors.append(f"stage {st.id}: unknown blocks {bad}")
    if sorted(st.order for st in s.stages) != list(range(len(s.stages))):
        errors.append("stage orders must be 0, 1, 2, ... without gaps")
    for g in s.symmetry:
        unknown(f"symmetry {g.id}", [x for pair in g.pairs for x in pair] + g.on_axis)
        for a, b in g.pairs:
            if a in types_by_id and b in types_by_id and types_by_id[a] != types_by_id[b]:
                errors.append(f"symmetry {g.id}: {a} and {b} have different types")
    for chain in s.cascode_chains:
        unknown("cascode chain", chain)
    unknown("bias_devices", s.bias_devices)
    if bad := [net for net in s.net_roles if net not in n.nets()]:
        errors.append(f"net_roles: unknown nets {bad}")
    return errors


def check_layout(n: Netlist, layout: Layout, s: Structure | None = None) -> list[str]:
    errors: list[str] = []
    dev_ids = {d.id for d in n.devices}
    placed = [p.device for p in layout.placements]
    if missing := sorted(dev_ids - set(placed)):
        errors.append(f"devices not placed: {missing}")
    if extra := sorted(set(placed) - dev_ids):
        errors.append(f"placed devices not in netlist: {extra}")
    if dupes := sorted({d for d in placed if placed.count(d) > 1}):
        errors.append(f"devices placed more than once: {dupes}")
    for p in layout.placements:
        if p.rotation not in (0, 90, 180, 270):
            errors.append(f"{p.device}: rotation {p.rotation} not in 0/90/180/270")
    nets = set(n.nets())
    for kind, items in (("port", layout.ports), ("rail", layout.rails),
                        ("label", layout.labels), ("wire", layout.wires)):
        for it in items:
            if it.net not in nets:
                errors.append(f"{kind} on unknown net {it.net}")
    for w in layout.wires:
        for (x0, y0), (x1, y1) in zip(w.points, w.points[1:]):
            if x0 != x1 and y0 != y1:
                errors.append(f"wire on {w.net} has a diagonal segment ({x0},{y0})->({x1},{y1})")
    if s is not None:
        groups = {b.id for b in s.blocks} | {st.id for st in s.stages}
        for p in layout.placements:
            if p.group is not None and p.group not in groups:
                errors.append(f"{p.device}: unknown group {p.group}")
    return errors
