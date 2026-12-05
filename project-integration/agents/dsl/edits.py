"""
The edit language: the only way the agents change a layout (docs/DEVELOPMENT_PLAN.md step 3).

An edit is a small typed record. A model sends it as JSON, e.g.
    {"op": "FLIP", "device": "M3", "direction": "vertical"}
and parse_edit() checks it strictly (known operator, known fields, right types and values) before
anything is applied. Edits name devices, nets and stages; they never write wires or change a pin's
net, so connectivity cannot change. Positions are only ever given as small grid offsets or derived
from other devices (ALIGN, STACK, MIRROR, ...).

Items a MOVE can carry: a device id, "port:<net>", "label:<net>" (every label of that net) or
"rail:<net>".
"""
from __future__ import annotations

from dataclasses import MISSING, asdict, dataclass, fields

MAX_OFFSET = 60          # grid units; a whole drawing is rarely wider than this
PITCH_RANGE = (2, 30)


class EditError(ValueError):
    """An edit that cannot be parsed or applied; the message says why (it goes back to the model)."""


@dataclass(frozen=True)
class Move:
    """Shift devices / ports / labels / rails together by (dx, dy) grid units."""
    items: tuple[str, ...]
    dx: int = 0
    dy: int = 0


@dataclass(frozen=True)
class Align:
    """Put devices on one row (same y) or one column (same drain/source line x) as `ref` (default: the first)."""
    devices: tuple[str, ...]
    axis: str                       # row | column
    ref: str | None = None


@dataclass(frozen=True)
class MirrorPair:
    """Redraw the RIGHT device of a symmetric pair as the mirror image of the LEFT one (same row, mirrored orientation, about the pair's current axis); gates outward/inward also turns the left one, keep leaves it. The left device's other orientation (upright or not) is copied, never fixed."""
    a: str
    b: str
    gates: str = "keep"             # keep | outward | inward


@dataclass(frozen=True)
class Flip:
    """Reflect one device in place."""
    device: str
    direction: str                  # horizontal | vertical


@dataclass(frozen=True)
class Rotate:
    """Rotate one device in place, clockwise."""
    device: str
    degrees: int                    # 90 | 180 | 270


@dataclass(frozen=True)
class Swap:
    """Exchange the positions and orientations of two devices of the same type."""
    a: str
    b: str


@dataclass(frozen=True)
class Reorder:
    """Order the columns of a scope by barycentric sweeps, each column toward the mean position of
    what it connects to (fewer crossings, as in layered graph drawing; agents/place/order.py). scope:
    a symmetry group "AX1" (its left half; the right half follows as its mirror image) or a stage
    "S1" ("bias" for devices in no stage; each symmetry group in it moves as one block). swap=k
    instead exchanges columns k and k+1, counted from the left from 0. Columns keep their own
    arrangement and their ports; the scope keeps its width."""
    scope: str
    swap: int = -1


@dataclass(frozen=True)
class OrderStages:
    """Re-pack the stages left to right in this order, each keeping its internal arrangement."""
    order: tuple[str, ...]
    gap: int = 4


@dataclass(frozen=True)
class Stack:
    """Stack devices in series (top to bottom, each sharing a node with the next) in one column."""
    devices: tuple[str, ...]
    pitch: int = 6


@dataclass(frozen=True)
class PlaceBias:
    """Move the auxiliary (bias / start-up) devices, as one group, to one side of the signal path."""
    side: str                       # left | right
    gap: int = 4


@dataclass(frozen=True)
class Space:
    """Space devices evenly along an axis (in their current order), the first one fixed."""
    devices: tuple[str, ...]
    axis: str                       # x | y
    pitch: int = 6


@dataclass(frozen=True)
class Labelize:
    """Replace a net's wiring by a name label on each of its pins."""
    net: str


@dataclass(frozen=True)
class Name:
    """Add a name label to a net (e.g. an internal node X)."""
    net: str


@dataclass(frozen=True)
class SetPortStyle:
    """Draw a port as an open circle or a filled dot."""
    net: str
    style: str                      # open | filled


@dataclass(frozen=True)
class ShowBody:
    """Draw (true) or hide (false) a MOS body terminal."""
    device: str
    show: bool


OPS = {"MOVE": Move, "ALIGN": Align, "MIRROR": MirrorPair, "FLIP": Flip, "ROTATE": Rotate, "SWAP": Swap,
       "REORDER": Reorder,
       "ORDER_STAGES": OrderStages, "STACK": Stack, "PLACE_BIAS": PlaceBias, "SPACE": Space,
       "LABELIZE": Labelize, "NAME": Name, "SET_PORT_STYLE": SetPortStyle, "SHOW_BODY": ShowBody}
OP_NAME = {cls: name for name, cls in OPS.items()}
# Edits that only move and turn things: the L1 agent's (names, port styles and bodies are L2's)
GEOMETRIC = ("MOVE", "ALIGN", "MIRROR", "FLIP", "ROTATE", "SWAP", "REORDER", "ORDER_STAGES", "STACK", "PLACE_BIAS",
             "SPACE")
CHOICES = {("ALIGN", "axis"): {"row", "column"}, ("MIRROR", "gates"): {"keep", "outward", "inward"},
           ("FLIP", "direction"): {"horizontal", "vertical"}, ("ROTATE", "degrees"): {90, 180, 270},
           ("PLACE_BIAS", "side"): {"left", "right"}, ("SPACE", "axis"): {"x", "y"},
           ("SET_PORT_STYLE", "style"): {"open", "filled"}}

Edit = (Move | Align | MirrorPair | Flip | Rotate | Swap | OrderStages | Stack | PlaceBias | Space
        | Labelize | Name | SetPortStyle | ShowBody)


def parse_edit(obj: dict) -> Edit:
    """JSON object -> typed edit, or EditError naming the problem."""
    if not isinstance(obj, dict) or "op" not in obj:
        raise EditError('an edit is a JSON object with an "op" field')
    op = str(obj["op"]).upper()
    if op not in OPS:
        raise EditError(f"unknown op {obj['op']!r}; known: {', '.join(OPS)}")
    cls = OPS[op]
    spec = {f.name: f for f in fields(cls)}
    unknown = set(obj) - set(spec) - {"op"}
    if unknown:
        raise EditError(f"{op}: unknown field(s) {sorted(unknown)}; fields: {sorted(spec)}")
    values = {}
    for name, f in spec.items():
        if name not in obj:
            if f.default is MISSING:
                raise EditError(f"{op}: missing field {name!r}")
            continue
        v, kind = obj[name], str(f.type)
        if v is None and "None" in kind:
            values[name] = None
            continue
        if kind.startswith("tuple"):
            if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
                raise EditError(f"{op}.{name}: expected a non-empty list of names")
            v = tuple(v)
        elif kind == "int":
            if isinstance(v, bool) or not isinstance(v, int):
                raise EditError(f"{op}.{name}: expected an integer")
        elif kind == "bool":
            if not isinstance(v, bool):
                raise EditError(f"{op}.{name}: expected true or false")
        elif not isinstance(v, str):
            raise EditError(f"{op}.{name}: expected a name (string)")
        if (op, name) in CHOICES and v not in CHOICES[(op, name)]:
            raise EditError(f"{op}.{name}: {v!r} not one of {sorted(CHOICES[(op, name)], key=str)}")
        values[name] = v
    edit = cls(**values)
    if isinstance(edit, Move) and (abs(edit.dx) > MAX_OFFSET or abs(edit.dy) > MAX_OFFSET):
        raise EditError(f"MOVE: offsets are limited to +-{MAX_OFFSET} grid units")
    for attr in ("pitch",):
        if hasattr(edit, attr) and not PITCH_RANGE[0] <= getattr(edit, attr) <= PITCH_RANGE[1]:
            raise EditError(f"{op}.pitch: must be {PITCH_RANGE[0]}..{PITCH_RANGE[1]} grid units")
    if hasattr(edit, "gap") and not 1 <= edit.gap <= 20:
        raise EditError(f"{op}.gap: must be 1..20 grid units")
    return edit


def edit_to_dict(edit: Edit) -> dict:
    d = {"op": OP_NAME[type(edit)], **asdict(edit)}
    return {k: list(v) if isinstance(v, tuple) else v for k, v in d.items()}


def edit_schema(ops: tuple[str, ...] | None = None) -> dict:
    """JSON Schema of one edit (any of the operators, or only `ops`), generated from the dataclasses,
    for a model's structured output. parse_edit still checks every edit (ranges, unknown names) afterwards."""
    variants = []
    for name, cls in OPS.items():
        if ops is not None and name not in ops:
            continue
        props: dict = {"op": {"type": "string", "enum": [name]}}
        required = ["op"]
        for f in fields(cls):
            kind = str(f.type)
            if kind.startswith("tuple"):
                t: dict = {"type": "array", "items": {"type": "string"}, "minItems": 1}
            elif kind == "int":
                t = {"type": "integer"}
            elif kind == "bool":
                t = {"type": "boolean"}
            else:
                t = {"type": "string"}
            if (name, f.name) in CHOICES:
                t["enum"] = sorted(CHOICES[(name, f.name)], key=str)
            if "None" in kind:
                t = {"anyOf": [t, {"type": "null"}]}
            props[f.name] = t
            if f.default is MISSING:
                required.append(f.name)
        variants.append({"type": "object", "properties": props, "required": required, "additionalProperties": False})
    return {"anyOf": variants}


def describe_ops(ops: tuple[str, ...] | None = None) -> str:
    """One line per operator (all, or only `ops`), for the model's prompt (plan step 5)."""
    lines = []
    for name, cls in OPS.items():
        if ops is not None and name not in ops:
            continue
        args = ", ".join(f.name + ("" if f.default is MISSING else f"={f.default!r}") for f in fields(cls))
        lines.append(f"{name}({args}): {' '.join(cls.__doc__.split())}")
    return "\n".join(lines)
