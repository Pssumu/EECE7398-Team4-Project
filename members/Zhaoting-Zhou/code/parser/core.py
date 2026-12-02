"""Minimal SPICE netlist parser -> netlist.json (IR v0 draft).

Scope (start card): flat netlists with R, C, L, V, I only.
Anything outside this scope raises ParseError instead of being skipped,
so the output is never a silently wrong connectivity truth.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .roles import net_roles

IR_VERSION = "0.2"

# first letter -> (device type, ordered pin names)
DEVICE_TABLE = {
    "R": ("resistor", ["p", "n"]),
    "C": ("capacitor", ["p", "n"]),
    "L": ("inductor", ["p", "n"]),
    "V": ("vsource", ["p", "n"]),
    "I": ("isource", ["p", "n"]),
}


# characters the start-card dialect (ngspice-style, whitespace-separated)
# cannot interpret safely inside a device name or node name
_BAD_NAME_CHARS = set(',()=$;"\'{}')
_DOLLAR_COMMENT = re.compile(r"(^|\s)\$.*$")

# two-terminal passives must carry a value; sources may default to 0
VALUE_REQUIRED = {"resistor", "capacitor", "inductor"}


# SPICE scale suffixes (case-insensitive; "m" is milli, "meg" is mega)
_SCALE = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6,
          "\u00b5": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
_NUMBER = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(meg|[tgkmunpf\u00b5])?([a-z\u03a9\u2126]*)$", re.I)


def spice_number(token: str) -> float | None:
    """'1k' -> 1000.0, '10fF' -> 1e-14, '2kΩ' -> 2000.0; None if not a number.

    Unit letters after the scale are ignored (values never change connectivity).
    """
    m = _NUMBER.match(token)
    if not m:
        return None
    num, scale, _unit = m.groups()
    return float(num) * (_SCALE[scale.lower()] if scale else 1.0)


def _value(tokens: list[str]) -> dict:
    """Raw text plus the first numeric token (skipping a leading DC keyword)."""
    raw = " ".join(tokens)
    rest = tokens[1:] if tokens and tokens[0].upper() == "DC" else tokens
    if not rest:
        return {"raw": raw, "number": 0.0}  # SPICE: a source without value is 0
    return {"raw": raw, "number": spice_number(rest[0])}


class ParseError(Exception):
    """Netlist cannot be parsed safely (-> parse_failed)."""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        super().__init__(f"line {line}: {message}" if line else message)


@dataclass
class Device:
    id: str
    type: str
    pins: dict[str, str]
    value: dict = field(default_factory=dict)
    line: int = 0


def _logical_lines(text: str):
    """Yield (line_no, content) after title, comments and '+' continuation.

    SPICE rule: the first line is always the title and is ignored.
    """
    current: tuple[int, str] | None = None
    for no, raw in enumerate(text.splitlines(), start=1):
        if no == 1:
            continue  # title line
        line = _DOLLAR_COMMENT.sub("", raw.split(";", 1)[0]).rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            continue
        if stripped.startswith("+"):
            if current is None:
                raise ParseError("continuation '+' with no previous line", no)
            if current[1].split()[0].lower() == ".end":
                raise ParseError("continuation '+' after .end", no)
            current = (current[0], current[1] + " " + stripped[1:].strip())
            continue
        if current is not None:
            yield current
        current = (no, stripped)
    if current is not None:
        yield current


def parse_text(text: str, source: str = "<string>") -> dict:
    warnings: list[dict] = []
    devices: list[Device] = []
    seen: dict[str, int] = {}
    ended_at: int | None = None
    for no, line in _logical_lines(text):
        tokens = line.split()
        head = tokens[0]
        if ended_at is not None:
            raise ParseError(f"content after .end (line {ended_at})", no)
        if head.startswith("."):
            if head.lower() == ".end":
                if len(tokens) > 1:
                    raise ParseError(f"unexpected tokens after .end: {tokens[1:]}", no)
                ended_at = no
                continue
            raise ParseError(f"unsupported directive {head}", no)
        kind = head[0].upper()
        if kind not in DEVICE_TABLE:
            raise ParseError(f"unsupported device {head}", no)
        dtype, pin_names = DEVICE_TABLE[kind]
        if len(tokens) < 1 + len(pin_names):
            raise ParseError(f"{head}: expected {len(pin_names)} nodes", no)
        key = head.upper()  # SPICE names are case-insensitive
        if key in seen:
            raise ParseError(f"duplicate device {head} (first on line {seen[key]})", no)
        seen[key] = no
        nodes = tokens[1 : 1 + len(pin_names)]
        for name in [head, *nodes]:
            bad = _BAD_NAME_CHARS.intersection(name)
            if bad:
                raise ParseError(f"cannot interpret {name!r} (contains {''.join(sorted(bad))})", no)
        if dtype in VALUE_REQUIRED and len(tokens) < 2 + len(pin_names):
            raise ParseError(f"{head}: missing value", no)
        if "." in head:
            raise ParseError(f"{head}: '.' is reserved for hierarchical ids", no)
        devices.append(
            Device(
                id=head,
                type=dtype,
                pins=dict(zip(pin_names, nodes)),
                value=_value(tokens[1 + len(pin_names) :]),
                line=no,
            )
        )
    if not devices:
        raise ParseError("no devices found")

    # SPICE node names are case-insensitive, but v0 keeps original names.
    # Until the dialect rule is fixed (M1-A), refuse spellings that differ
    # only by case instead of guessing whether they are the same net.
    spelling: dict[str, str] = {}
    for d in devices:
        for net in d.pins.values():
            prev = spelling.setdefault(net.lower(), net)
            if prev != net:
                raise ParseError(f"node names differ only by case: {prev!r} vs {net!r} ({d.id})", d.line)

    # ngspice treats "gnd" as an alias of node 0; other dialects may not.
    # Until the dialect is explicit (M1-A), refuse netlists that use both.
    if "0" in spelling and "gnd" in spelling:
        raise ParseError(f"both '0' and {spelling['gnd']!r} used as nodes; ground alias rule not decided yet")

    nets: dict[str, list[list[str]]] = {}
    for d in devices:
        for pin, net in d.pins.items():
            nets.setdefault(net, []).append([d.id, pin])
    for members in nets.values():
        members.sort()

    for d in devices:
        if d.value["number"] is None:
            warnings.append({"code": "value_not_numeric", "line": d.line, "device": d.id,
                             "message": f"{d.id}: value {d.value['raw']!r} is not a plain number"})

    ports: list[str] = []  # flat file: no top cell, no ports
    roles = net_roles(nets, ports)

    return {
        "ir_version": IR_VERSION,
        "source": {"file": source, "sha256": hashlib.sha256(text.encode()).hexdigest()},
        "title": text.splitlines()[0] if text else "",
        "dialect": {"name": "spice", "gnd_is_0": False},
        "top": None,  # flat file: no subckt is the top cell
        "ports": ports,
        "globals": ["0"] if "0" in nets else [],
        "devices": [
            {"id": d.id, "type": d.type, "pins": d.pins, "value": d.value,
             "params": {}, "line": d.line, "subckt": None}
            for d in devices
        ],
        "nets": {
            name: {"pins": nets[name], **({"role": roles[name]} if name in roles else {})}
            for name in sorted(nets)
        },
        "warnings": warnings,
    }


def parse_file(path: str | Path) -> dict:
    path = Path(path)
    return parse_text(path.read_text(encoding="utf-8"), source=path.name)


def dump(ir: dict, out: str | Path) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ir, indent=2) + "\n")
