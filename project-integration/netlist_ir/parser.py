"""SPICE netlist -> netlist.json (IR v0, ir_version 0.2): the connectivity truth.

Copied from members/Zhaoting-Zhou/code/parser/core.py (start-card parser: flat R/C/L/V/I) and
extended on 2026-12-03 to the v1 capability matrix (docs/contracts/netlist_dialects.md) and the
decisions in members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 1:

  file structure   title line, * ; $ comments, + continuation, .end
                   .subckt NAME ports... / .ends [NAME]   (no nesting, .ends name must match)
                   .global NETS                           (one net in every scope; not ground)
                   .model NAME TYPE(...)                  (type lookup for D, J, M, Q)
  devices          R C L V I                              (value optional for R/C/L: warning)
                   D (diode)   J (jfet)   F (cccs + control source)
                   M d g s b model                        (polarity: .model type, else model name)
                   Q c b e [s] model [area]               (polarity: .model type, else model name)
                   X... sky130_fd_pr__nfet_* / pfet_*     -> mosfet d g s b
                   X... sky130_fd_pr__pnp_05v5*           -> bjt c b e
                   X... sky130_fd_pr__npn_05v5*           -> bjt c b e s
                   X... <subckt defined in the file>      -> flattened (hierarchical ids X1.R1)
  top cell         the file level if it has devices, else the one subckt nobody instantiates
                   (top= overrides)

Anything else raises ParseError naming the line: the output is never a silently wrong truth.
The parser writes what the file says. Whether the rest of the pipeline can draw it (4-pin BJT,
JFET, CCCS, unknown polarity) is the adapter's question (netlist_ir/adapter.py).
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from decimal import Decimal
from dataclasses import dataclass, field
from pathlib import Path

from .roles import net_roles

IR_VERSION = "0.2"

TWO_PIN = {
    "R": "resistor",
    "C": "capacitor",
    "L": "inductor",
    "V": "vsource",
    "I": "isource",
}
# two-terminal passives normally carry a value; a missing one is a warning, not an error,
# because values never change connectivity (the 189 dataset netlists have no values at all)
VALUE_EXPECTED = {"resistor", "capacitor", "inductor"}

# sky130 PDK cells written as X instances: model-name pattern -> (type, polarity, pins in order).
# One row per cell family, so a new PDK cell is one line. Pin orders: dialect doc section 2.2.
SKY130 = [
    (re.compile(r"^sky130_fd_pr__nfet_", re.I), "mosfet", "n", ["d", "g", "s", "b"]),
    (re.compile(r"^sky130_fd_pr__pfet_", re.I), "mosfet", "p", ["d", "g", "s", "b"]),
    (re.compile(r"^sky130_fd_pr__pnp_05v5", re.I), "bjt", "pnp", ["c", "b", "e"]),
    (re.compile(r"^sky130_fd_pr__npn_05v5", re.I), "bjt", "npn", ["c", "b", "e", "s"]),
]

# .model types the parser understands
MODEL_TYPES = {"D": "diode", "NJF": "jfet", "PJF": "jfet", "NMOS": "mosfet", "PMOS": "mosfet",
               "NPN": "bjt", "PNP": "bjt"}

# characters the dialect cannot interpret safely inside a device name or node name
_BAD_NAME_CHARS = set(',()=$;"\'{}')
_DOLLAR_COMMENT = re.compile(r"(^|\s)\$.*$")

# SPICE scale suffixes (case-insensitive; "m" is milli, "meg" is mega)
# as powers of ten, so "100u" is exactly 1e-4 and not 100 * 1e-6 = 9.999999999999999e-05
_SCALE = {"t": 12, "g": 9, "meg": 6, "k": 3, "m": -3, "u": -6,
          "µ": -6, "n": -9, "p": -12, "f": -15}
_NUMBER = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(meg|[tgkmunpfµ])?([a-zΩΩ]*)$", re.I)


def spice_number(token: str) -> float | None:
    """'1k' -> 1000.0, '10fF' -> 1e-14, '2kΩ' -> 2000.0; None if not a number.

    Unit letters after the scale are ignored (values never change connectivity). The micro prefix
    may be written µ (U+00B5) or μ (U+03BC). Overflow and underflow are judged on the exact decimal
    text, so a tiny non-zero value is never read as 0 (Codex re-review 2026-12-03, finding 12).
    """
    m = _NUMBER.match(token.replace("\u03bc", "\u00b5").replace("\u039c", "\u00b5"))
    if not m:
        return None
    num, scale, unit = m.groups()
    if not scale and unit[:1].lower() == "e":
        return None                     # "2e", "2ex": a broken exponent, not 2 with a unit
    try:
        text = Decimal(num)                         # exact, no context rounding
        shift = _SCALE[scale.lower()] if scale else 0
    except (ArithmeticError, KeyError):
        return None
    if text.is_zero():
        return 0.0
    sign, digits, exp = text.as_tuple()
    exp10 = exp + shift + len(digits) - 1          # the value is about 10 ** exp10
    if exp10 > 400 or exp10 < -400:
        return None                                 # far outside float: overflow or underflow
    value = float(Decimal((sign, digits, exp + shift)))   # exact shift of the exponent, then one rounding
    if not math.isfinite(value) or value == 0.0:
        return None                     # overflow (would be JSON Infinity) or underflow to 0
    return value


def _value(tokens: list[str]) -> dict:
    """Raw text plus the first numeric token (skipping a leading DC keyword)."""
    raw = " ".join(tokens)
    rest = tokens[1:] if tokens and tokens[0].upper() == "DC" else tokens
    if not rest:
        return {"raw": raw, "number": 0.0}  # SPICE: a source without value is 0
    return {"raw": raw, "number": spice_number(rest[0])}


class ParseError(Exception):
    """Netlist cannot be parsed safely (-> parse_failed). `code` is machine-readable."""

    def __init__(self, message: str, line: int | None = None, code: str = "parse_failed"):
        self.line = line
        self.code = code
        super().__init__(f"line {line}: {message}" if line else message)


@dataclass
class _Line:
    """One device line inside a scope (file level or a .subckt), before flattening."""
    no: int
    name: str
    kind: str                       # "device" | "instance"
    nodes: list[str]
    rest: list[str]                 # tokens after the nodes (model / subckt name, values, k=v)
    dev: dict = field(default_factory=dict)   # device fields known before flattening


@dataclass
class _Subckt:
    name: str
    ports: list[str]
    line: int
    body: list[_Line] = field(default_factory=list)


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


def _split_params(tokens: list[str], no: int) -> tuple[list[str], dict[str, str]]:
    """Positional tokens and key=value parameters ('w = 1u' is joined first). Keys lower-case."""
    joined = re.sub(r"\s*=\s*", "=", " ".join(tokens)).split()
    pos, params = [], {}
    for t in joined:
        if "=" in t:
            k, v = t.split("=", 1)
            k = k.lower()
            if not re.fullmatch(r"[a-z][a-z0-9_]*", k) or not v:
                raise ParseError(f"cannot read parameter {t!r}", no)
            params[k] = v
        else:
            pos.append(t)
    return pos, params


def _check_names(names: list[str], no: int) -> None:
    for name in names:
        bad = _BAD_NAME_CHARS.intersection(name)
        if bad:
            raise ParseError(f"cannot interpret {name!r} (contains {''.join(sorted(bad))})", no)


def _multiplicity(params: dict, no: int) -> int | None:
    if "m" not in params:
        return None
    try:
        m = int(params["m"])
    except ValueError:
        raise ParseError(f"m={params['m']!r} is not a whole number", no) from None
    if m < 1:
        raise ParseError(f"m={m} must be at least 1", no)
    return m if m > 1 else None


def _polarity(model: str, dtype: str, models: dict) -> str:
    """mosfet n/p/unknown, bjt npn/pnp/unknown: a .model card wins, else the model name."""
    card = models.get(model.lower())
    if card is not None:
        mt = card["type"]
        if MODEL_TYPES.get(mt) != dtype:
            raise ParseError(f"model {model!r} is a .model of type {mt}, not a {dtype}", card["line"])
        return {"NMOS": "n", "PMOS": "p", "NPN": "npn", "PNP": "pnp"}[mt]
    low = model.lower()
    if dtype == "mosfet":
        if re.search(r"pmos|pfet|pch", low):
            return "p"
        if re.search(r"nmos|nfet|nch", low):
            return "n"
    else:
        if "pnp" in low:
            return "pnp"
        if "npn" in low:
            return "npn"
    return "unknown"


def _device_line(no: int, tokens: list[str], subckts_seen: set[str]) -> _Line:
    """Read one element line into a _Line (model lookups and flattening come later)."""
    head = tokens[0]
    kind = head[0].upper()
    _check_names([head], no)
    if "." in head:
        raise ParseError(f"{head}: '.' is reserved for hierarchical ids", no)
    pos, params = _split_params(tokens[1:], no)
    _check_names(pos, no)

    if kind in TWO_PIN:
        if len(pos) < 2:
            raise ParseError(f"{head}: expected 2 nodes", no)
        return _Line(no, head, "device", pos[:2], pos[2:],
                     {"type": TWO_PIN[kind], "pin_names": ["p", "n"], "params": params})
    if kind == "D":
        if len(pos) < 3:
            raise ParseError(f"{head}: a diode needs A K and a model", no)
        return _Line(no, head, "device", pos[:2], pos[2:],
                     {"type": "diode", "pin_names": ["a", "k"], "model": pos[2], "params": params})
    if kind == "J":
        if len(pos) < 4:
            raise ParseError(f"{head}: a JFET needs D G S and a model", no)
        return _Line(no, head, "device", pos[:3], pos[3:],
                     {"type": "jfet", "pin_names": ["d", "g", "s"], "model": pos[3], "params": params})
    if kind == "F":
        if len(pos) != 4:
            raise ParseError(f"{head}: a CCCS needs N+ N- Vcontrol gain", no)
        return _Line(no, head, "device", pos[:2], pos[3:],
                     {"type": "cccs", "pin_names": ["p", "n"], "control": pos[2], "params": params})
    if kind == "M":
        if len(pos) < 5:
            raise ParseError(f"{head}: a MOS needs D G S B and a model (4 nodes)", no)
        if len(pos) > 5:
            raise ParseError(f"{head}: unexpected tokens after the model: {pos[5:]}", no)
        return _Line(no, head, "device", pos[:4], pos[4:],
                     {"type": "mosfet", "pin_names": ["d", "g", "s", "b"], "model": pos[4], "params": params})
    if kind == "Q":
        if len(pos) < 4 or len(pos) > 6:
            raise ParseError(f"{head}: a BJT needs C B E [S] and a model [area]", no)
        # 3 or 4 nodes is decided once every .model is known (_resolve_bjt)
        return _Line(no, head, "device", [], pos, {"type": "bjt", "params": params, "unresolved": True})
    if kind == "X":
        if len(pos) < 2:
            raise ParseError(f"{head}: an instance needs nodes and a subckt name", no)
        *nodes, sub = pos
        for pat, dtype, pol, pins in SKY130:
            if pat.match(sub):
                if len(nodes) != len(pins):
                    raise ParseError(f"{head}: {sub} takes {len(pins)} nodes ({' '.join(pins)}), got {len(nodes)}", no)
                return _Line(no, head, "device", nodes, [sub],
                             {"type": dtype, "pin_names": pins, "model": sub, "polarity": pol, "params": params})
        return _Line(no, head, "instance", nodes, [sub], {"subckt": sub, "params": params})
    raise ParseError(f"unsupported device {head}", no, code="unsupported_device")


def _resolve_bjt(ln: _Line, models: dict) -> None:
    """Q c b e [s] model [area]: pick 3 or 4 nodes. Each reading is judged on its own: the token in
    its model position must be a BJT model (a .model card of type NPN/PNP, or, without a card, a
    non-numeric name; with 4 nodes an undeclared model must say npn/pnp in its name), and the only
    tail field allowed is a numeric area. Both readings possible -> refused (ambiguous), so a 4-pin
    BJT can never pass as a 3-pin one by accident (Codex re-review 2026-12-03, finding 7)."""
    pos, no = ln.rest, ln.no

    def num(t):
        return spice_number(t) is not None

    def declared(t):
        return t.lower() in models

    def bjt_model(t, loose):
        if declared(t):
            return MODEL_TYPES.get(models[t.lower()]["type"]) == "bjt"
        if "npn" in t.lower() or "pnp" in t.lower():
            return True
        return loose and not num(t)

    readings = []
    if len(pos) == 4 and bjt_model(pos[3], True):
        readings.append((pos[:3], pos[3:]))                      # c b e model
    if len(pos) == 5:
        if bjt_model(pos[3], True) and num(pos[4]):
            readings.append((pos[:3], pos[3:]))                  # c b e model area
        if bjt_model(pos[4], False):
            readings.append((pos[:4], pos[4:]))                  # c b e s model
    if len(pos) == 6 and bjt_model(pos[4], False) and num(pos[5]):
        readings.append((pos[:4], pos[4:]))                      # c b e s model area
    if len(readings) != 1:
        why = "both a 3-pin (with area) and a 4-pin reading fit" if readings else "cannot tell the nodes from the model"
        raise ParseError(f"{ln.name}: {why} in {' '.join(pos)!r}; write the model so only one reading fits",
                         no, code="ambiguous_bjt")
    nodes, rest = readings[0]
    ln.nodes, ln.rest = nodes, rest
    ln.dev.update({"pin_names": ["c", "b", "e", "s"][:len(nodes)], "model": rest[0]})
    ln.dev.pop("unresolved")


def _read(text: str):
    """Pass 1: scopes. Returns (top_lines, subckts, globals, models)."""
    top: list[_Line] = []
    subckts: dict[str, _Subckt] = {}
    globals_: list[tuple[str, int]] = []
    models: dict[str, dict] = {}
    current: _Subckt | None = None
    ended_at: int | None = None
    names_in_scope: dict[str | None, dict[str, int]] = {None: {}}
    for no, line in _logical_lines(text):
        tokens = line.split()
        head = tokens[0]
        low = head.lower()
        if ended_at is not None:
            raise ParseError(f"content after .end (line {ended_at})", no)
        if low == ".end":
            if len(tokens) > 1:
                raise ParseError(f"unexpected tokens after .end: {tokens[1:]}", no)
            if current is not None:
                raise ParseError(f".end inside .subckt {current.name} (missing .ends)", no)
            ended_at = no
            continue
        if low == ".subckt":
            if current is not None:
                raise ParseError(f".subckt inside .subckt {current.name} (nested definitions are not supported)", no)
            if len(tokens) < 2:
                raise ParseError(".subckt needs a name", no)
            name = tokens[1]
            ports = tokens[2:]
            if any(p.lower() == "params:" or "=" in p for p in ports):
                raise ParseError(f".subckt {name}: parameters are not supported", no)
            _check_names([name, *ports], no)
            if name.lower() in {s.lower() for s in subckts}:
                raise ParseError(f".subckt {name} defined twice", no)
            if len({p.lower() for p in ports}) != len(ports):
                raise ParseError(f".subckt {name}: a port is listed twice", no)
            current = _Subckt(name, ports, no)
            subckts[name] = current
            names_in_scope[name] = {}
            continue
        if low == ".ends":
            if current is None:
                raise ParseError(".ends without .subckt", no)
            if len(tokens) > 1 and tokens[1].lower() != current.name.lower():
                raise ParseError(f".ends {tokens[1]} does not close .subckt {current.name}", no)
            current = None
            continue
        if low == ".global":
            if len(tokens) < 2:
                raise ParseError(".global needs at least one net", no)
            _check_names(tokens[1:], no)
            globals_.extend((g, no) for g in tokens[1:])
            continue
        if low == ".model":
            m = re.match(r"^\.model\s+(\S+)\s+([A-Za-z]+)\s*(\(.*\))?\s*$", line, re.I)
            if not m:
                raise ParseError(f"cannot read .model line {line!r}", no)
            mname, mtype = m.group(1), m.group(2).upper()
            if mname.lower() in models:
                raise ParseError(f".model {mname} defined twice", no)
            if mtype not in MODEL_TYPES:
                raise ParseError(f".model {mname}: type {mtype} is not supported", no, code="unsupported_model")
            models[mname.lower()] = {"name": mname, "type": mtype, "line": no}
            continue
        if head.startswith("."):
            raise ParseError(f"unsupported directive {head}", no, code="unsupported_directive")
        ln = _device_line(no, tokens, set(subckts))
        scope = current.name if current else None
        seen = names_in_scope[scope]
        if ln.name.upper() in seen:
            raise ParseError(f"duplicate device {ln.name} (first on line {seen[ln.name.upper()]})", no)
        seen[ln.name.upper()] = no
        (current.body if current else top).append(ln)
    if current is not None:
        raise ParseError(f".subckt {current.name} has no .ends", current.line)
    for ln in [*top, *(x for sc in subckts.values() for x in sc.body)]:
        if ln.dev.get("unresolved"):
            _resolve_bjt(ln, models)
    _check_scope_spelling(top, subckts, globals_)
    return top, subckts, globals_, models


def _check_scope_spelling(top: list[_Line], subckts: dict, globals_: list) -> None:
    """Before flattening: in one scope, a node, a port and a .global name that differ only by case
    are refused (the dialect keeps names case-sensitive but will not guess). A subckt port may not
    be node 0 or a .global name if the subckt is instantiated (it would rebind a net that exists in
    every scope); a subckt that is never instantiated can only be the top, where it is harmless."""
    gl = {}
    for g, no in globals_:
        if g == "0":
            raise ParseError(".global 0: node 0 is already global", no)
        prev = gl.setdefault(g.lower(), g)
        if prev != g:
            raise ParseError(f".global names differ only by case: {prev!r} vs {g!r}", no)
    # a port that is 0 or a .global is refused only where the subckt is instantiated (it would rebind
    # that net); the chosen top may expose a global net under its own name (Codex re-review, finding 8)
    used = {ln.dev["subckt"].lower() for sc in subckts.values() for ln in sc.body if ln.kind == "instance"}
    used |= {ln.dev["subckt"].lower() for ln in top if ln.kind == "instance"}
    scopes = [(None, [], top)] + [(sc.name, sc.ports, sc.body) for sc in subckts.values()]
    for name, ports, body in scopes:
        where = f"subckt {name}" if name else "the file level"
        for p in ports if name is not None and name.lower() in used else ():
            if p == "0" or p in {g for g, _ in globals_}:
                raise ParseError(f"{where}: port {p!r} is node 0 or a .global name; it would rebind a net "
                                 f"that exists in every scope", subckts[name].line)
        seen = {g.lower(): g for g in gl.values()}
        for p in ports:
            prev = seen.setdefault(p.lower(), p)
            if prev != p:
                raise ParseError(f"{where}: port {p!r} and {prev!r} differ only by case", subckts[name].line)
        for ln in body:
            for node in ln.nodes:
                prev = seen.setdefault(node.lower(), node)
                if prev != node:
                    raise ParseError(f"{where}: node {node!r} and {prev!r} differ only by case "
                                     f"(a port, a .global or another node)", ln.no)


def _pick_top(top_lines, subckts, top: str | None):
    """(top name or None for the file level, the lines of the top scope, its ports)."""
    used = {ln.dev["subckt"].lower() for s in subckts.values() for ln in s.body if ln.kind == "instance"}
    used |= {ln.dev["subckt"].lower() for ln in top_lines if ln.kind == "instance"}
    if top is not None:
        match = [s for s in subckts.values() if s.name.lower() == top.lower()]
        if not match:
            raise ParseError(f"top {top!r} is not a .subckt in the file", code="ambiguous_top")
        if top_lines:
            raise ParseError("the file level has devices, so it is the top; top= cannot be used",
                             code="ambiguous_top")
        chosen = match[0]
    elif top_lines:
        chosen = None
    else:
        roots = [s for s in subckts.values() if s.name.lower() not in used]
        if len(roots) != 1:
            raise ParseError(f"cannot tell the top cell: candidates {[s.name for s in roots] or 'none'}; "
                             f"pass top=NAME", code="ambiguous_top")
        chosen = roots[0]
    # every other subckt must be reached from the top (an unused definition is refused)
    reach: set[str] = set()
    stack = [ln.dev["subckt"] for ln in (chosen.body if chosen else top_lines) if ln.kind == "instance"]
    by_low = {s.name.lower(): s for s in subckts.values()}
    while stack:
        name = stack.pop().lower()
        if name in reach or name not in by_low:
            continue
        reach.add(name)
        stack.extend(ln.dev["subckt"] for ln in by_low[name].body if ln.kind == "instance")
    unused = [s.name for s in subckts.values() if s is not chosen and s.name.lower() not in reach]
    if unused:
        raise ParseError(f"subckt(s) {unused} are defined but never used by the top", code="unused_subckt")
    if chosen is None:
        return None, top_lines, []
    return chosen.name, chosen.body, list(chosen.ports)


def parse_text(text: str, source: str = "<string>", top: str | None = None) -> dict:
    top_lines, subckts, globals_list, models = _read(text)
    if not top_lines and not subckts:
        raise ParseError("no devices found")
    top_name, top_body, ports = _pick_top(top_lines, subckts, top)
    by_low = {s.name.lower(): s for s in subckts.values()}
    global_names = {g for g, _ in globals_list}
    warnings: list[dict] = []
    devices: list[dict] = []
    written_top_nets: set[str] = set()     # names written in the top scope (for collisions)
    generated: dict[str, tuple] = {}       # generated local name -> (prefix, node, line)

    def flatten(body: list[_Line], prefix: str, bind: dict[str, str], scope: str | None, stack: tuple):
        def net_of(node: str, no: int) -> str:
            if node in bind:
                return bind[node]
            if node == "0" or node in global_names:
                return node
            if not prefix:
                written_top_nets.add(node)
                return node
            name = prefix + node
            origin = generated.setdefault(name, (prefix, node, no))
            if origin[:2] != (prefix, node):
                # e.g. local node "X2.n" in X1 and local node "n" in X1.X2 both give X1.X2.n
                raise ParseError(f"net name {name!r} is generated for two different local nets "
                                 f"({origin[0]}{origin[1]!r} on line {origin[2]} and {prefix}{node!r})",
                                 no, code="net_name_collision")
            return name

        for ln in body:
            if ln.kind == "instance":
                sub = by_low.get(ln.dev["subckt"].lower())
                if sub is None:
                    raise ParseError(f"{ln.name}: subckt {ln.dev['subckt']!r} is not defined in the file "
                                     f"and is not a known PDK cell", ln.no, code="unknown_subckt")
                if sub.name.lower() in stack:
                    raise ParseError(f"subckt {sub.name} contains itself ({' > '.join([*stack, sub.name.lower()])})",
                                     ln.no, code="recursive_subckt")
                if ln.dev["params"]:
                    raise ParseError(f"{ln.name}: instance parameters are not supported", ln.no)
                if len(ln.nodes) != len(sub.ports):
                    raise ParseError(f"{ln.name}: {len(ln.nodes)} nodes for subckt {sub.name}, which has "
                                     f"{len(sub.ports)} ports ({' '.join(sub.ports)})", ln.no)
                inner_bind = {p: net_of(n, ln.no) for p, n in zip(sub.ports, ln.nodes)}
                flatten(sub.body, prefix + ln.name + ".", inner_bind, sub.name, (*stack, sub.name.lower()))
                continue
            dev = ln.dev
            dtype = dev["type"]
            d: dict = {"id": prefix + ln.name, "type": dtype}
            if dtype in ("mosfet", "bjt"):
                d["polarity"] = dev.get("polarity") or _polarity(dev["model"], dtype, models)
            if dtype == "jfet":
                card = models.get(dev["model"].lower())
                if card is None or card["type"] not in ("NJF", "PJF"):
                    raise ParseError(f"{ln.name}: JFET model {dev['model']!r} needs a .model of type NJF or PJF",
                                     ln.no)
                d["polarity"] = "n" if card["type"] == "NJF" else "p"
            if dtype == "diode":
                card = models.get(dev["model"].lower())
                if card is not None and card["type"] != "D":
                    raise ParseError(f"{ln.name}: model {dev['model']!r} is a .model of type {card['type']}, not D",
                                     ln.no)
                if card is None:
                    warnings.append({"code": "model_not_defined", "line": ln.no, "device": d["id"],
                                     "message": f"{d['id']}: diode model {dev['model']!r} has no .model card"})
            if "model" in dev:
                d["model"] = dev["model"]
            d["pins"] = {p: net_of(n, ln.no) for p, n in zip(dev["pin_names"], ln.nodes)}
            if dtype in TWO_PIN.values() or dtype == "cccs":
                d["value"] = _value(ln.rest)
                if dtype in VALUE_EXPECTED and not ln.rest:
                    # "R1 a 1k" (a node lost to a comment or a line break) must not become a net "1k"
                    if any(spice_number(x) is not None and not x.isdigit() for x in ln.nodes):
                        raise ParseError(f"{ln.name}: node {ln.nodes[-1]!r} looks like a value; a node is missing",
                                         ln.no)
                    d["value"] = {"raw": "", "number": None}
                    warnings.append({"code": "value_missing", "line": ln.no, "device": d["id"],
                                     "message": f"{d['id']}: no value given"})
                elif d["value"]["number"] is None:
                    warnings.append({"code": "value_not_numeric", "line": ln.no, "device": d["id"],
                                     "message": f"{d['id']}: value {d['value']['raw']!r} is not a plain number"})
            elif len(ln.rest) > 1 and dtype in ("diode", "bjt"):
                extra = ln.rest[1:]
                if len(extra) == 1 and spice_number(extra[0]) is not None:
                    dev["params"] = {**dev["params"], "area": extra[0]}
                else:
                    raise ParseError(f"{ln.name}: unexpected tokens {extra}", ln.no)
            elif len(ln.rest) > 1:
                raise ParseError(f"{ln.name}: unexpected tokens after the model: {ln.rest[1:]}", ln.no)
            if dtype == "cccs":
                d["control"] = prefix + dev["control"]
            d["params"] = dict(dev["params"])
            mult = _multiplicity(d["params"], ln.no)
            if mult is not None:
                d["multiplicity"] = mult
            d["line"] = ln.no
            d["subckt"] = scope
            devices.append(d)

    flatten(top_body, "", {}, top_name, (top_name.lower(),) if top_name else ())
    if not devices:
        raise ParseError("no devices found")

    # a written top-level name may not collide with a generated local name (decision 8.5)
    for name, (_, _, no) in generated.items():
        if name in written_top_nets or name in global_names:
            raise ParseError(f"net name {name!r} is written at the top level and also generated for "
                             f"a subckt-local net", no, code="net_name_collision")

    # cccs control: an existing vsource with the same hierarchy prefix
    by_id = {d["id"]: d for d in devices}
    for d in devices:
        if d["type"] != "cccs":
            continue
        ctl = by_id.get(d["control"])
        if ctl is None or ctl["type"] != "vsource":
            raise ParseError(f"{d['id']}: control {d['control']!r} is not a voltage source in the same scope", d["line"])
        if ctl["value"]["number"] in (0, 0.0):
            ctl["role"] = "current_sense"

    # SPICE node names are case-insensitive, but v0 keeps original names: refuse spellings
    # that differ only by case instead of guessing whether they are the same net
    spelling: dict[str, str] = {}
    for d in devices:
        for net in d["pins"].values():
            prev = spelling.setdefault(net.lower(), net)
            if prev != net:
                raise ParseError(f"node names differ only by case: {prev!r} vs {net!r} ({d['id']})", d["line"])
    for p in ports:
        if p.lower() in spelling and spelling[p.lower()] != p:
            raise ParseError(f"port {p!r} and node {spelling[p.lower()]!r} differ only by case")

    # ngspice treats "gnd" as an alias of node 0; other dialects may not (ir_schema 4.3)
    if "0" in spelling and "gnd" in spelling:
        raise ParseError(f"both '0' and {spelling['gnd']!r} used as nodes; the ground alias rule is not set "
                         f"(gnd_is_0 is false)", code="ground_alias")

    nets: dict[str, list[list[str]]] = {}
    for d in devices:
        for pin, net in d["pins"].items():
            nets.setdefault(net, []).append([d["id"], pin])
    for members in nets.values():
        members.sort()

    # a top port that touches no device cannot be a net (a net needs a pin): keep the
    # connectivity truth, drop it from `ports`, say so
    for p in [p for p in ports if p not in nets]:
        warnings.append({"code": "unused_port", "message": f"top port {p!r} touches no device; left out of ports"})
    ports = [p for p in ports if p in nets]

    globals_out = (["0"] if "0" in nets else [])
    for g, no in globals_list:
        if g in nets and g not in globals_out:
            globals_out.append(g)
        elif g not in nets:
            warnings.append({"code": "unused_global", "line": no, "message": f".global {g} is not used by any device"})

    roles = net_roles(nets, ports)
    warnings.sort(key=lambda w: (w.get("line", 0), w["code"], w.get("device", "")))
    return {
        "ir_version": IR_VERSION,
        "source": {"file": source, "sha256": hashlib.sha256(text.encode()).hexdigest()},
        "title": text.splitlines()[0] if text else "",
        "dialect": {"name": "spice", "gnd_is_0": False},
        "top": top_name,
        "ports": ports,
        "globals": globals_out,
        "devices": devices,
        "nets": {
            name: {"pins": nets[name], **({"role": roles[name]} if name in roles else {})}
            for name in sorted(nets)
        },
        "warnings": warnings,
    }


def parse_file(path: str | Path, top: str | None = None) -> dict:
    path = Path(path)
    return parse_text(path.read_text(encoding="utf-8"), source=path.name, top=top)


def dump(ir: dict, out: str | Path) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ir, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
