"""
Automatically learned L2 rules (docs/L2_AUTO_RULES.md): a second L2 rule file, a peer of the
hand-made one (agents/rubric/l2_rules.yaml on top of rubric.yaml), not a replacement and not an
override. The hand-made rules stay the base implementation; the learned rules are added beside them.

    agents/rubric/l2_auto_rules.yaml   the learned rules (written by scripts/l2_auto/learn_rules.py)
    agents/rubric/l2_auto_rules.py     this file: the check primitives the learned rules use

How a learned rule acts. A vision model compares our drawing with the textbook original and writes
rules; it never draws. A rule is either
  - a primitive rule: `check` names one of PRIMITIVES below with its parameters. The primitive gives
    a code check (scored in the L2 score with the rule's weight, so the L2 gate can accept edits
    that satisfy it) and edit proposals (RuleRefiner turns a violation into candidate edits), so the
    rule changes what rule mode draws; or
  - a text-only rule (no `check`): its definition reaches the model prompts (critic, refiner,
    judge) like every other L2 rule, but cannot by itself get an edit accepted.

Learned ids are A1, A2, ...; they never reuse a base id (R*, SYM, GRP), so a learned rule cannot
change a base rule's check or text. The learning loop may add, modify and remove learned rules.

L2 weight adjustments (allowed by Zhaoting 2026-12-08 for L2 scoring only): an entry "W<base id>"
(e.g. WR13) sets that base rule's weight in the L2 score, within REWEIGHT_RANGE, for at most
MAX_REWEIGHTS rules that have a code check. rubric.yaml and l2_rules.yaml are not edited, and Level 1
never reads this file (it scores with rubric.yaml alone), so Level 1 is unchanged.

Two experiments (docs/L2_AUTO_RULES.md). The L2 baseline (the hand-made rules alone) is the default:
with TEAM4_L2_AUTO_RULES unset or "off", nothing in this file takes part and every hook returns what
the baseline does. The learned-rule experiment is switched on explicitly: TEAM4_L2_AUTO_RULES=on uses
agents/rubric/l2_auto_rules.yaml, TEAM4_L2_AUTO_RULES=<path> another learned rule file.

The hooks used by the shared L2 code: load_auto_rules / auto_checks (agents/rubric/l2_rules.py),
auto_propose (agents/loop/rule_agents.py), soft_budget (agents/loop/loop.py), auto_freeze_record and
freeze_auto (agents/llm/split_guard.py, scripts/pipeline/final_eval.py). Freeze records of the
experiment live in datasets/subsets/l2_auto_freeze.json, apart from the baseline's final_eval_freeze.json.

Same small YAML subset as rubric.yaml: one "key: value" per line, numbers read as floats.
"""
from __future__ import annotations

import json
import os
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from agents.ir import DeviceType, Layout, NetRole, Netlist, Structure, BlockKind, bbox, pin_position
from agents.rubric.checks import CONTROL, CheckResult, _Geo, _result, aux_devices, load_rubric, port_roles
from agents.rubric.structure_lite import MOS, rails

AUTO_RULES_FILE = Path(__file__).with_name("l2_auto_rules.yaml")
ENV = "TEAM4_L2_AUTO_RULES"
OFF = ("off", "none", "0")
ON = ("on", "1", "auto")                    # the default learned rule file
ID = re.compile(r"^A\d+$")
WID = re.compile(r"^W(R\d+)$")              # L2 weight adjustment of a base rule
REWEIGHT_RANGE = (0.5, 1.5)
REWEIGHT_STEP = 0.25                         # at most this much per edit
MAX_REWEIGHTS = 5
CORE_KEYS = ("id", "name", "definition", "weight", "check", "support", "learned_from", "updated_by")
MAX_RULES = 50                  # raised from 30 for batch-2 (batch-1 hit 30 at its 15th circuit)
AUTO_SOFT_TOLERANCE = 0.25      # soft Level 1 growth allowed for a learned rule's edit (agents/loop/loop.py)


def is_auto_id(rule_id: str) -> bool:
    return bool(ID.match(rule_id or ""))


def active_auto_ids() -> set[str]:
    """Ids of the learned rules switched on now (empty with TEAM4_L2_AUTO_RULES=off)."""
    return {r["id"] for r in load_auto_rules() if ID.match(r["id"])}


def scored_base_ids() -> set[str]:
    """Base rules with a code check in L2 (the ones whose weight changes the L2 score)."""
    from agents.rubric.checks import CHECKS
    from agents.rubric.l2_rules import L2_CHECK_OVERRIDES
    return set(CHECKS) | set(L2_CHECK_OVERRIDES)


def weight_overrides(rules: list[dict] | None = None) -> dict[str, float]:
    """{base id: L2 weight} from the W entries of the learned rule file."""
    rules = load_auto_rules() if rules is None else rules
    return {WID.match(r["id"]).group(1): float(r["weight"]) for r in rules if WID.match(str(r.get("id", "")))}


def auto_rules_path() -> Path | None:
    """The learned rule file in use, or None: the baseline (unset or "off") is the default."""
    v = (os.environ.get(ENV) or "").strip()
    if not v or v.lower() in OFF:
        return None
    return AUTO_RULES_FILE if v.lower() in ON else Path(v)


def auto_rules_enabled() -> bool:
    return auto_rules_path() is not None


def load_auto_rules(path: Path | str | None = None) -> list[dict]:
    """The learned rules (empty when switched off or the file is missing). Each must be valid."""
    p = Path(path) if path is not None else auto_rules_path()
    if p is None:
        return []
    if not p.exists():
        if path is None:
            raise FileNotFoundError(f"{ENV}={os.environ[ENV]}: no such learned rule file")
        return []
    rules = load_rubric(p)
    for r in rules:
        errs = validate(r)
        if errs:
            raise ValueError(f"learned rule {r.get('id')}: {'; '.join(errs)}")
    if sum(1 for r in rules if WID.match(r["id"])) > MAX_REWEIGHTS:
        raise ValueError(f"more than {MAX_REWEIGHTS} L2 weight adjustments")
    return rules


def params_of(rule: dict) -> dict:
    return {k: v for k, v in rule.items() if k not in CORE_KEYS}


# ----------------------------------------------------------------------------- geometry helpers

def _extent(g: _Geo) -> tuple[float, float, float, float] | None:
    ids = g.placed()
    if not ids:
        return None
    boxes = [g.bbox(i) for i in ids]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _role_ok(roles: dict, net: str, role: str) -> bool:
    r = roles.get(net)
    if r in (NetRole.SUPPLY, NetRole.GROUND):
        return False
    return role == "any" or (r is not None and r.value == role)


def _net_pins(n: Netlist, g: _Geo, net: str) -> list[tuple[int, int]]:
    return [g.pin(d.id, p) for d in n.devices if d.id in g.pl for p, nt in d.pins.items()
            if nt == net and p in _pins_of(d)]


def _pins_of(d) -> tuple[str, ...]:
    from agents.ir import SYMBOLS
    return tuple(SYMBOLS[d.type].pins) if d.type in SYMBOLS else ()


def _nearest_pin(n, g, net, x, y):
    pts = _net_pins(n, g, net)
    return min(pts, key=lambda p: abs(p[0] - x) + abs(p[1] - y)) if pts else None


def int_target(cur: float, lo: float, hi: float, cap: tuple[int, int] | None = None) -> int | None:
    """The grid value in [lo, hi] (and in `cap`) nearest to `cur`; None if the range holds none."""
    import math
    a, b = math.ceil(lo - 1e-9), math.floor(hi + 1e-9)
    if cap:
        a, b = max(a, cap[0]), min(b, cap[1])
    if a > b:
        return None
    return int(min(max(round(cur), a), b))


def _column(g: _Geo, dev: str) -> list[str]:
    """The devices drawn in one column with `dev` (same channel line), top to bottom."""
    cx = g.channel_x(dev)
    return sorted((i for i in g.placed() if g.channel_x(i) == cx), key=g.y)


def column_swap(n: Netlist, g: _Geo, a: str, b: str) -> list[dict] | None:
    """SWAP edits that exchange the whole columns of a and b, device by device from the top, when the
    two columns have the same device types in the same order (e.g. the two branches of a mirror-
    loaded stage). None when they do not match."""
    ca, cb = _column(g, a), _column(g, b)
    if set(ca) & set(cb) or len(ca) != len(cb):
        return None
    if any(n.device(x).type != n.device(y).type for x, y in zip(ca, cb)):
        return None
    return [{"op": "SWAP", "a": x, "b": y} for x, y in zip(ca, cb)]


def _attached(n: Netlist, g: _Geo, net: str) -> list[str]:
    return [d.id for d in n.devices if d.id in g.pl and net in d.pins.values()]


PASSIVES = {"resistor": (DeviceType.RESISTOR,), "capacitor": (DeviceType.CAPACITOR,),
            "inductor": (DeviceType.INDUCTOR,),
            "any": (DeviceType.RESISTOR, DeviceType.CAPACITOR, DeviceType.INDUCTOR)}


# ----------------------------------------------------------------------------- primitives
# Each primitive: check(rule_id, params, n, layout, s) -> CheckResult and
# propose(params, critique, n, layout, s) -> candidate edit batches (may be empty: score-only).

def port_side_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    ext = _extent(g)
    if ext is None:
        return _result(cid, 0, 0, [])
    x0, y0, x1, y1 = ext
    roles = port_roles(n, s)
    bx, by = 0.15 * (x1 - x0), 0.15 * (y1 - y0)
    test = {"left": lambda q: q.x < (x0 + x1) / 2 - bx, "right": lambda q: q.x > (x0 + x1) / 2 + bx,
            "top": lambda q: q.y < (y0 + y1) / 2 - by, "bottom": lambda q: q.y > (y0 + y1) / 2 + by}[p["side"]]
    items = [q for q in layout.ports if _role_ok(roles, q.net, p["role"])]
    bad = [([q.net], f"{p['role']} port {q.net} is not on the {p['side']} side") for q in items if not test(q)]
    return _result(cid, len(items) - len(bad), len(items), bad)


def port_side_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    x0, y0, x1, y1 = _extent(g)
    out = []
    for q in layout.ports:
        if q.net != c.targets[0]:
            continue
        dx = dy = 0
        if p["side"] == "left":
            dx = round(x0 - 3 - q.x)
        elif p["side"] == "right":
            dx = round(x1 + 3 - q.x)
        elif p["side"] == "top":
            dy = round(y0 - 3 - q.y)
        else:
            dy = round(y1 + 3 - q.y)
        move = {"op": "MOVE", "items": [f"port:{q.net}"], "dx": dx, "dy": dy}
        out.append([move])
        if p["side"] in ("left", "right"):
            # the port's branch may sit on the wrong side: exchange it with the outermost column of
            # the same kind on the wanted side, then (or without) moving the port
            for dev in _attached(n, g, q.net):
                cols = [i for i in g.placed() if n.device(i).type == n.device(dev).type and i != dev]
                if not cols:
                    continue
                far = min(cols, key=g.channel_x) if p["side"] == "left" else max(cols, key=g.channel_x)
                if (g.channel_x(far) < g.channel_x(dev)) != (p["side"] == "left"):
                    continue
                sw = column_swap(n, g, dev, far)
                if sw:
                    out += [sw, sw + [move]]     # the drawing's extent is unchanged, so is the move
                break
        break
    return out


def port_lead_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    roles = port_roles(n, s)
    items, bad = 0, []
    for q in layout.ports:
        if not _role_ok(roles, q.net, p["role"]):
            continue
        pin = _nearest_pin(n, g, q.net, q.x, q.y)
        if pin is None:
            continue
        items += 1
        d = abs(pin[0] - q.x) + abs(pin[1] - q.y)
        if d > p["max_length"]:
            bad.append(([q.net], f"port {q.net} is {d:g} units from its nearest pin (at most {p['max_length']:g})"))
    return _result(cid, items - len(bad), items, bad)


def port_lead_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    q = next((q for q in layout.ports if q.net == c.targets[0]), None)
    pin = q and _nearest_pin(n, g, q.net, q.x, q.y)
    if not pin:
        return []
    L = int(p["max_length"])
    cands = []
    for horiz in ((True, False) if abs(q.x - pin[0]) >= abs(q.y - pin[1]) else (False, True)):
        if horiz:
            sx = 1 if q.x >= pin[0] else -1
            nx, ny = pin[0] + sx * max(2, L), pin[1]
        else:
            sy = 1 if q.y >= pin[1] else -1
            nx, ny = pin[0], pin[1] + sy * max(2, L)
        cands.append([{"op": "MOVE", "items": [f"port:{q.net}"], "dx": nx - q.x, "dy": ny - q.y}])
    return cands


def port_level_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    roles = port_roles(n, s)
    items, bad = 0, []
    for q in layout.ports:
        if not _role_ok(roles, q.net, p["role"]):
            continue
        pin = _nearest_pin(n, g, q.net, q.x, q.y)
        if pin is None:
            continue
        items += 1
        horiz = abs(q.x - pin[0]) >= abs(q.y - pin[1])
        if (q.y != pin[1]) if horiz else (q.x != pin[0]):
            bad.append(([q.net], f"port {q.net} is not level with its pin: its lead bends"))
    return _result(cid, items - len(bad), items, bad)


def port_level_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    q = next((q for q in layout.ports if q.net == c.targets[0]), None)
    pin = q and _nearest_pin(n, g, q.net, q.x, q.y)
    if not pin:
        return []
    horiz = abs(q.x - pin[0]) >= abs(q.y - pin[1])
    e = {"op": "MOVE", "items": [f"port:{q.net}"], "dx": 0 if horiz else pin[0] - q.x,
         "dy": pin[1] - q.y if horiz else 0}
    return [[e]]


def passive_orientation_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    supply, ground = rails(n)
    fixed = supply | ground
    items, bad = 0, []
    for d in n.devices:
        if d.type not in PASSIVES[p["kind"]] or d.id not in g.pl:
            continue
        grounded = any(net in fixed for net in d.pins.values())
        if p["connection"] == "grounded" and not grounded or p["connection"] == "floating" and grounded:
            continue
        items += 1
        vertical = g.pl[d.id].rotation % 180 == 0
        if vertical != (p["orientation"] == "vertical"):
            bad.append(([d.id], f"{d.id} should be drawn {p['orientation']}"))
    return _result(cid, items - len(bad), items, bad)


def passive_orientation_propose(p, c, n, layout, s):
    d = c.targets[0]
    return [[{"op": "ROTATE", "device": d, "degrees": 90}], [{"op": "ROTATE", "device": d, "degrees": 270}]]


def _pairs(s: Structure | None) -> list[tuple[str, str]]:
    return [pr for grp in (s.symmetry if s else []) for pr in grp.pairs]


def pair_gap_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    items, bad = 0, []
    for a, b in _pairs(s):
        if a not in g.pl or b not in g.pl:
            continue
        items += 1
        gap = abs(g.channel_x(a) - g.channel_x(b))
        if not p["min_gap"] <= gap <= p["max_gap"]:
            bad.append(([a, b], f"pair {a}/{b} is {gap:g} units apart (want {p['min_gap']:g}-{p['max_gap']:g})"))
    return _result(cid, items - len(bad), items, bad)


def pair_gap_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    a, b = sorted(c.targets[:2], key=g.channel_x)
    gap = g.channel_x(b) - g.channel_x(a)
    target = int_target(gap, p["min_gap"], p["max_gap"])
    if target is None or target == gap:
        return []
    delta = round(target - gap)
    half = delta // 2
    both = [e for e in ({"op": "MOVE", "items": [a], "dx": -half, "dy": 0},
                        {"op": "MOVE", "items": [b], "dx": delta - half, "dy": 0}) if e["dx"]]
    return [both, [{"op": "MOVE", "items": [b], "dx": delta, "dy": 0}]]


def _mirrors(s):
    return [blk for blk in (s.blocks if s else []) if blk.kind in (BlockKind.CURRENT_MIRROR, BlockKind.CASCODE_MIRROR)]


def mirror_reference_side_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    items, bad = 0, []
    for blk in _mirrors(s):
        ref = [d for d, r in blk.roles.items() if r == "reference" and d in g.pl]
        outs = [d for d, r in blk.roles.items() if r == "output" and d in g.pl]
        if len(ref) != 1 or not outs:
            continue
        items += 1
        rx = g.channel_x(ref[0])
        ok = all(rx < g.channel_x(o) for o in outs) if p["side"] == "left" else all(rx > g.channel_x(o) for o in outs)
        if not ok:
            far = min(outs, key=g.channel_x) if p["side"] == "left" else max(outs, key=g.channel_x)
            bad.append(([ref[0], far], f"mirror reference {ref[0]} is not {p['side']} of its outputs"))
    return _result(cid, items - len(bad), items, bad)


def mirror_reference_side_propose(p, c, n, layout, s):
    a, b = c.targets[:2]
    if n.device(a).type != n.device(b).type:
        return []
    out = [[{"op": "SWAP", "a": a, "b": b}]]
    sw = column_swap(n, _Geo(n, layout), a, b)       # the whole branches, so the wiring stays short
    if sw and len(sw) > 1:
        out.insert(0, sw)
    return out


def stack_pitch_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    items, bad = 0, []
    for chain in (s.cascode_chains if s else []):
        ids = [i for i in chain if i in g.pl]
        for a, b in zip(ids, ids[1:]):
            items += 1
            dy = abs(g.y(b) - g.y(a))
            if not p["min_pitch"] <= dy <= p["max_pitch"]:
                bad.append(([a, b], f"{a} and {b} are {dy} units apart vertically "
                                    f"(want {p['min_pitch']:g}-{p['max_pitch']:g})"))
    return _result(cid, items - len(bad), items, bad)


def stack_pitch_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    chain = next((ch for ch in (s.cascode_chains if s else []) if set(c.targets[:2]) <= set(ch)), None)
    if not chain:
        return []
    ids = sorted((i for i in chain if i in g.pl), key=g.y)
    dy = abs(g.y(c.targets[1]) - g.y(c.targets[0]))
    from agents.dsl.edits import PITCH_RANGE
    pitch = int_target(dy, p["min_pitch"], p["max_pitch"], PITCH_RANGE)
    if pitch is None or pitch == dy:
        return []
    return [[{"op": "SPACE", "devices": ids, "axis": "y", "pitch": pitch}]]


def row_gap_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    rows: dict[int, list[str]] = {}
    for i in g.placed():
        rows.setdefault(g.y(i), []).append(i)
    items, bad = 0, []
    for ids in rows.values():
        ids.sort(key=lambda i: g.bbox(i)[0])
        for a, b in zip(ids, ids[1:]):
            items += 1
            gap = g.bbox(b)[0] - g.bbox(a)[2]
            if not p["min_gap"] <= gap <= p["max_gap"]:
                bad.append(([a, b], f"{a} and {b} on one row are {gap} units apart "
                                    f"(want {p['min_gap']:g}-{p['max_gap']:g})"))
    return _result(cid, items - len(bad), items, bad)


def row_gap_propose(p, c, n, layout, s):
    g = _Geo(n, layout)
    a, b = sorted(c.targets[:2], key=lambda i: g.bbox(i)[0])
    gap = g.bbox(b)[0] - g.bbox(a)[2]
    target = int_target(gap, p["min_gap"], p["max_gap"])
    if target is None or target == gap:
        return []
    delta = target - gap
    edge = g.bbox(b)[0]
    right = [i for i in g.placed() if g.bbox(i)[0] >= edge]
    ports = [f"port:{q.net}" for q in layout.ports if q.x >= edge]
    return [[{"op": "MOVE", "items": right + ports, "dx": delta, "dy": 0}],
            [{"op": "MOVE", "items": [b], "dx": delta, "dy": 0}]]


def bias_side_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    if s is None or not s.stages or not s.bias_devices:
        return _result(cid, 0, 0, [])
    core = [i for st in s.stages for i in st.devices if i in g.pl]
    aux = aux_devices(n, s, g)
    if not core or not aux:
        return _result(cid, 0, 0, [])
    lo, hi = min(map(g.channel_x, core)), max(map(g.channel_x, core))
    ok = (lambda x: x < lo) if p["side"] == "left" else (lambda x: x > hi)
    bad = [([i], f"{i} (bias) is not on the {p['side']} of the signal path") for i in aux if not ok(g.channel_x(i))]
    return _result(cid, len(aux) - len(bad), len(aux), bad)


def bias_side_propose(p, c, n, layout, s):
    return [[{"op": "PLACE_BIAS", "side": p["side"]}]]


def port_style_check(cid, p, n, layout, s):
    roles = port_roles(n, s)
    items = [q for q in layout.ports if _role_ok(roles, q.net, p["role"])]
    bad = [([q.net], f"{p['role']} port {q.net} should be drawn {p['style']}")
           for q in items if (q.style.value if q.style else None) != p["style"]]
    return _result(cid, len(items) - len(bad), len(items), bad)


def port_style_propose(p, c, n, layout, s):
    return [[{"op": "SET_PORT_STYLE", "net": c.targets[0], "style": p["style"]}]]


def _role_nets(n, s, role):
    roles = port_roles(n, s)
    supply, ground = rails(n)
    return sorted(net for net in n.nets() if net not in supply | ground and _role_ok(roles, net, role))


def label_role_check(cid, p, n, layout, s):
    nets = [net for net in _role_nets(n, s, p["role"]) if net not in {q.net for q in layout.ports}
            and sum(1 for d in n.devices for v in d.pins.values() if v == net) >= 2]
    wired = {w.net for w in layout.wires}
    labelled = {lb.net for lb in layout.labels}
    bad = [([net], f"{p['role']} net {net} should be drawn as name labels, not a wire")
           for net in nets if net in wired or net not in labelled]
    return _result(cid, len(nets) - len(bad), len(nets), bad)


def label_role_propose(p, c, n, layout, s):
    return [[{"op": "LABELIZE", "net": c.targets[0]}]]


def name_role_check(cid, p, n, layout, s):
    named = {lb.net for lb in layout.labels} | {q.net for q in layout.ports}
    nets = _role_nets(n, s, p["role"])
    bad = [([net], f"{p['role']} net {net} should carry a name") for net in nets if net not in named]
    return _result(cid, len(nets) - len(bad), len(nets), bad)


def name_role_propose(p, c, n, layout, s):
    return [[{"op": "NAME", "net": c.targets[0]}]]


def gate_toward_port_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    roles = port_roles(n, s)
    ports = {}
    for q in layout.ports:
        ports.setdefault(q.net, q)
    items, bad = 0, []
    for d in n.devices:
        if d.type not in CONTROL or d.id not in g.pl:
            continue
        net = d.pins.get(CONTROL[d.type])
        q = ports.get(net)
        if q is None or not _role_ok(roles, net, p["role"]):
            continue
        if g.pl[d.id].rotation % 180:          # channel not vertical: the gate points up or down
            continue
        side = g.gate_side(d.id)
        want = -1 if q.x < g.channel_x(d.id) else 1
        if side == 0 or q.x == g.channel_x(d.id):
            continue
        items += 1
        if side != want:
            bad.append(([d.id], f"the gate of {d.id} faces away from its port {net}"))
    return _result(cid, items - len(bad), items, bad)


def gate_toward_port_propose(p, c, n, layout, s):
    """Flip in place, then shift back so the channel line (and the column it shares) stays put."""
    d = c.targets[0]
    g = _Geo(n, layout)
    shift = round(2 * (g.channel_x(d) - g.pl[d].x))
    flip = {"op": "FLIP", "device": d, "direction": "horizontal"}
    return [[flip, {"op": "MOVE", "items": [d], "dx": shift, "dy": 0}] if shift else [flip], [flip]]


def aspect_check(cid, p, n, layout, s):
    g = _Geo(n, layout)
    ext = _extent(g)
    if ext is None or len(g.placed()) < 2:
        return _result(cid, 0, 0, [])
    w, h = max(1.0, ext[2] - ext[0]), max(1.0, ext[3] - ext[1])
    r = w / h
    lo, hi = p["min_ratio"], p["max_ratio"]
    if lo <= r <= hi:
        return CheckResult(cid, 1.0, 1, [])
    score = (r / lo) if r < lo else (hi / r)
    return CheckResult(cid, max(0.0, min(1.0, score)), 1,
                       [([], f"width/height {r:.2f} outside {lo:g}-{hi:g}")])


@dataclass(frozen=True)
class Primitive:
    description: str
    params: dict                      # name -> tuple of choices, or (min, max) floats
    check: Callable
    propose: Callable | None


ROLES = ("input", "output", "bias", "clock", "feedback", "any")
PRIMITIVES: dict[str, Primitive] = {
    "port_side": Primitive("Ports of a role lie on one side of the drawing (left/right/top/bottom of the parts' "
                           "centre band). Fix: move the port to that edge.",
                           {"role": ROLES, "side": ("left", "right", "top", "bottom")},
                           port_side_check, port_side_propose),
    "port_lead": Primitive("Ports of a role sit close to the pin they connect to: lead at most max_length grid "
                           "units (one device is about 4-6 units). Fix: move the port next to its pin.",
                           {"role": ROLES, "max_length": (2.0, 30.0)}, port_lead_check, port_lead_propose),
    "port_level": Primitive("Ports of a role are level with their pin, so the lead is one straight segment. "
                            "Fix: move the port to the pin's row (or column).",
                            {"role": ROLES}, port_level_check, port_level_propose),
    "passive_orientation": Primitive("Resistors/capacitors/inductors drawn vertical or horizontal; connection "
                                     "'grounded' = one terminal on a supply or ground net, 'floating' = neither. "
                                     "Fix: rotate the part.",
                                     {"kind": tuple(PASSIVES), "connection": ("grounded", "floating", "any"),
                                      "orientation": ("vertical", "horizontal")},
                                     passive_orientation_check, passive_orientation_propose),
    "pair_gap": Primitive("Matched (symmetric) pairs: horizontal distance between the two channel lines in "
                          "[min_gap, max_gap] grid units. Fix: move the halves apart/together about their axis.",
                          {"min_gap": (2.0, 40.0), "max_gap": (2.0, 60.0)}, pair_gap_check, pair_gap_propose),
    "mirror_reference_side": Primitive("Current mirrors: the diode-connected reference device sits left or "
                                       "right of the devices that copy its current. Fix: swap them.",
                                       {"side": ("left", "right")},
                                       mirror_reference_side_check, mirror_reference_side_propose),
    "stack_pitch": Primitive("Cascode / series stacks: vertical distance between consecutive devices in "
                             "[min_pitch, max_pitch] grid units. Fix: respace the stack.",
                             {"min_pitch": (2.0, 30.0), "max_pitch": (2.0, 40.0)},
                             stack_pitch_check, stack_pitch_propose),
    "row_gap": Primitive("Devices on one row: empty gap between neighbouring symbols in [min_gap, max_gap] "
                         "grid units. Fix: shift the right-hand part of the drawing.",
                         {"min_gap": (0.0, 30.0), "max_gap": (1.0, 60.0)}, row_gap_check, row_gap_propose),
    "bias_side": Primitive("Bias-generating devices (outside the signal stages) all on the given side of the "
                           "signal path. Fix: move the bias group there.",
                           {"side": ("left", "right")}, bias_side_check, bias_side_propose),
    "port_style": Primitive("Ports of a role drawn as open circles or filled dots. Fix: set the style.",
                            {"role": ROLES, "style": ("open", "filled")}, port_style_check, port_style_propose),
    "label_role": Primitive("Non-port nets of a role (e.g. bias, clock) drawn as name labels at each pin instead "
                            "of a wire. Fix: replace the wire by labels.",
                            {"role": ROLES}, label_role_check, label_role_propose),
    "name_role": Primitive("Nets of a role carry a visible name (label or port). Fix: add a name label.",
                           {"role": ROLES}, name_role_check, name_role_propose),
    "gate_toward_port": Primitive("A transistor whose gate/base is driven by a port of the role turns its gate "
                                  "toward that port. Fix: flip the transistor horizontally.",
                                  {"role": ROLES}, gate_toward_port_check, gate_toward_port_propose),
    "aspect": Primitive("Whole drawing width/height ratio of the parts within [min_ratio, max_ratio]. Score "
                        "only (no direct fix: it steers which other edits the gate accepts).",
                        {"min_ratio": (0.2, 5.0), "max_ratio": (0.3, 8.0)}, aspect_check, None),
}


def coerce_params(check: str, params: dict) -> tuple[dict, list[str]]:
    """Primitive parameters as typed values, with the errors (unknown/missing/out of range)."""
    prim = PRIMITIVES[check]
    out, errs = {}, []
    for k in params:
        if k not in prim.params:
            errs.append(f"{check}: unknown parameter {k!r}")
    for k, spec in prim.params.items():
        if k not in params:
            errs.append(f"{check}: missing parameter {k!r}")
            continue
        v = params[k]
        if isinstance(spec[0], float):
            try:
                v = float(v)
            except (TypeError, ValueError):
                errs.append(f"{check}: {k} must be a number")
                continue
            if not spec[0] <= v <= spec[1]:
                errs.append(f"{check}: {k}={v:g} outside {spec[0]:g}-{spec[1]:g}")
        else:
            v = str(v).strip().lower()
            if v not in spec:
                errs.append(f"{check}: {k}={v!r} not one of {', '.join(spec)}")
        out[k] = v
    for lo, hi in (("min_gap", "max_gap"), ("min_pitch", "max_pitch"), ("min_ratio", "max_ratio")):
        if lo in out and hi in out and not isinstance(out[lo], str) and out[lo] > out[hi]:
            errs.append(f"{check}: {lo} > {hi}")
        elif lo in out and hi in out and lo != "min_ratio" and not isinstance(out[lo], str) \
                and int_target(out[lo], out[lo], out[hi]) is None:
            errs.append(f"{check}: no whole grid value between {lo} and {hi}")
    return out, errs


def validate(rule: dict) -> list[str]:
    errs = []
    rid = str(rule.get("id", ""))
    if WID.match(rid):
        target, w = WID.match(rid).group(1), rule.get("weight")
        if target not in scored_base_ids():
            errs.append(f"{rid}: {target} has no code check in L2, its weight scores nothing")
        if not isinstance(w, (int, float)) or not REWEIGHT_RANGE[0] <= float(w) <= REWEIGHT_RANGE[1]:
            errs.append(f"{rid}: weight {w!r} outside {REWEIGHT_RANGE[0]}-{REWEIGHT_RANGE[1]}")
        extra = set(rule) - {"id", "name", "definition", "weight", "support", "learned_from", "updated_by"}
        if extra:
            errs.append(f"{rid}: unexpected fields {sorted(extra)}")
        return errs
    if not ID.match(rid):
        errs.append(f"id {rid!r} is not A<number>")
    for k in ("name", "definition"):
        if not str(rule.get(k, "")).strip():
            errs.append(f"{k} missing")
    w = rule.get("weight", 1.0)
    if not isinstance(w, (int, float)) or not 0.1 <= float(w) <= 3.0:
        errs.append(f"weight {w!r} not a number in 0.1-3")
    check = rule.get("check")
    if check:
        if check not in PRIMITIVES:
            errs.append(f"unknown check {check!r}")
        else:
            errs += coerce_params(check, params_of(rule))[1]
    elif params_of(rule):
        errs.append(f"parameters without a check: {sorted(params_of(rule))}")
    return errs


# ----------------------------------------------------------------------------- registry

def auto_checks(rules: list[dict]) -> dict:
    """{id: check(n, layout, s)} for the learned primitive rules among `rules`."""
    out = {}
    for r in rules:
        if r.get("check") in PRIMITIVES and ID.match(str(r.get("id", ""))):
            prim = PRIMITIVES[r["check"]]
            params = coerce_params(r["check"], params_of(r))[0]
            out[r["id"]] = (lambda cid, pr, pa: lambda n, layout, s=None: pr.check(cid, pa, n, layout, s))(
                r["id"], prim, params)
    return out


def auto_propose(rule: dict, critique, n: Netlist, layout: Layout, s: Structure | None) -> list[list[dict]]:
    prim = PRIMITIVES.get(rule.get("check") or "")
    if prim is None or prim.propose is None or not critique.targets and rule["check"] not in ("bias_side",):
        return []
    params = coerce_params(rule["check"], params_of(rule))[0]
    try:
        return prim.propose(params, critique, n, layout, s)
    except (KeyError, ValueError, StopIteration, TypeError):
        return []


def catalogue_text() -> str:
    lines = []
    for name, prim in PRIMITIVES.items():
        ps = ", ".join(f"{k}: {'|'.join(v) if isinstance(v[0], str) else f'number {v[0]:g}-{v[1]:g}'}"
                       for k, v in prim.params.items())
        lines.append(f"  {name}({ps}): {prim.description}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- writing the file

HEADER = """# Learned L2 rules (docs/L2_AUTO_RULES.md). Written by scripts/l2_auto/learn_rules.py: a vision model
# compares our drawing with the textbook original and adds, modifies or removes rules here. A peer of
# agents/rubric/l2_rules.yaml (the hand-made base rules), read by agents/rubric/l2_rules.py
# load_l2_rules(); ids A1, A2, ... never change a base rule. `check` names a primitive in
# agents/rubric/l2_auto_rules.py (scored and fixed by code); no `check` = text-only (model prompts).
# W<base id> entries (e.g. WR13) change that base rule's weight in the L2 score only (never Level 1).
# TEAM4_L2_AUTO_RULES=off leaves this file out. YAML subset: one "key: value" per line.
"""


def _clean(v) -> str:
    if isinstance(v, float):
        return f"{v:g}"
    return re.sub(r"\s+", " ", str(v)).replace("#", "No.").strip()


def dump_auto_rules(rules: list[dict], path: Path | str | None = None, note: str = "") -> Path:
    p = Path(path) if path is not None else (auto_rules_path() or AUTO_RULES_FILE)
    lines = [HEADER.rstrip("\n")]
    if note:
        lines.append(f"# {_clean(note)}")
    for r in rules:
        lines.append("")
        lines.append(f"- id: {r['id']}")
        for k in ("name", "definition", "check"):
            if r.get(k):
                lines.append(f"  {k}: {_clean(r[k])}")
        for k, v in params_of(r).items():
            lines.append(f"  {k}: {_clean(v)}")
        lines.append(f"  weight: {float(r.get('weight', 1.0)):g}")
        for k in ("support", "learned_from", "updated_by"):
            if r.get(k) not in (None, ""):
                lines.append(f"  {k}: {_clean(r[k])}")
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)                         # never a half-written rule file
    return p


# ----------------------------------------------------------------------------- hooks for the shared L2 code

def merge_auto_rules(merged: dict) -> None:
    """Add the learned rules to load_l2_rules()'s {id: rule} (agents/rubric/l2_rules.py): W<id> entries
    set a base rule's L2 weight, A<n> rules are appended; a learned id never replaces a base id."""
    for r in load_auto_rules():
        if (m := WID.match(r["id"])):
            if m.group(1) not in merged:
                raise ValueError(f"{r['id']}: no base rule {m.group(1)}")
            merged[m.group(1)]["weight"] = float(r["weight"])
            continue
        if r["id"] in merged:
            raise ValueError(f"learned rule {r['id']} reuses an id of the base rules")
        merged[r["id"]] = dict(r)


class SoftBudget:
    """The L2 gate allowance for learned-rule edits (agents/loop/loop.py). An edit proposed for a
    learned rule may grow the soft Level 1 metrics by up to AUTO_SOFT_TOLERANCE (the L1 gate's 25 %)
    over the L2 start instead of the gate's 10 %. After one is accepted, later edits keep their 10 %
    over what it reached, but no edit goes past the 25 % budget over the start."""

    def __init__(self, gate_cfg, start_metrics: dict, auto_ids: set[str]):
        from dataclasses import replace
        self.cfg, self.start, self.ids = gate_cfg, dict(start_metrics), auto_ids
        self.ref = dict(start_metrics)
        self.auto_cfg = replace(gate_cfg, soft_tolerance=max(gate_cfg.soft_tolerance, AUTO_SOFT_TOLERANCE))

    def gate_args(self, rule_id: str):
        """(gate config, soft_ref) for a critique of this rule."""
        if rule_id in self.ids:
            return self.auto_cfg, self.start
        t, cap = self.cfg.soft_tolerance, self.auto_cfg.soft_tolerance
        keys = set(self.ref) | set(self.start)
        return self.cfg, {k: min(self.ref.get(k, 0) * (1 + t), self.start.get(k, 0) * (1 + cap)) / (1 + t) for k in keys}

    def accepted(self, rule_id: str, metrics: dict) -> None:
        if rule_id in self.ids:
            self.ref = {k: max(self.ref.get(k, 0), metrics.get(k, 0)) for k in set(self.ref) | set(metrics)}


def soft_budget(gate_cfg, start_metrics: dict) -> SoftBudget | None:
    """None in the baseline (no learned rule switched on): the loop then gates exactly as before."""
    ids = active_auto_ids()
    return SoftBudget(gate_cfg, start_metrics, ids) if ids else None


AUTO_FREEZE_FILE = Path(__file__).resolve().parents[2] / "datasets" / "subsets" / "l2_auto_freeze.json"
FREEZE_KEY = "agents/rubric/l2_auto_rules.yaml"     # the learned rule file's hash in a freeze record


def _sha256(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def auto_freeze_record(name: str) -> dict | None:
    """The experiment's freeze record `name` (datasets/subsets/l2_auto_freeze.json), checked, or None
    when there is no such record (split_guard then refuses as before). The base rule files must match
    the hashes recorded, and the learned rule file in use must match the one frozen."""
    from agents.llm.split_guard import TestSetLeak, file_hashes
    records = json.loads(AUTO_FREEZE_FILE.read_text(encoding="utf-8")) if AUTO_FREEZE_FILE.exists() else {}
    rec = records.get(name)
    if rec is None:
        return None
    path = auto_rules_path()
    if path is None:
        raise TestSetLeak(f"final evaluation {name!r} freezes learned rules: set {ENV}=on or to the frozen file")
    base = {k: v for k, v in rec["files"].items() if k != FREEZE_KEY}
    now = file_hashes()
    if now != base:
        raise TestSetLeak(f"final evaluation {name!r}: base rule files changed since the freeze: "
                          f"{sorted(f for f in now if now[f] != base.get(f))}")
    if _sha256(path) != rec["files"][FREEZE_KEY]:
        raise TestSetLeak(f"final evaluation {name!r}: learned rule file {path} is not the one frozen")
    return rec


def refuse_baseline_record(name: str) -> None:
    """A baseline freeze record holds only with the learned rules off."""
    if auto_rules_enabled():
        from agents.llm.split_guard import TestSetLeak
        raise TestSetLeak(f"final evaluation {name!r} is a baseline record: unset {ENV} or set it to off")


def freeze_auto(name: str, commit: str) -> None:
    """Record the base rule hashes plus the learned rule file in use, in l2_auto_freeze.json."""
    import time
    from agents.llm.split_guard import FREEZE_FILE, file_hashes
    path = auto_rules_path()
    if path is None or not path.is_file():
        raise SystemExit(f"set {ENV}=on or to a learned rule file to freeze the learned-rule experiment")
    load_auto_rules(path)
    base = json.loads(FREEZE_FILE.read_text(encoding="utf-8")) if FREEZE_FILE.exists() else {}
    records = json.loads(AUTO_FREEZE_FILE.read_text(encoding="utf-8")) if AUTO_FREEZE_FILE.exists() else {}
    if name in records or name in base:
        raise SystemExit(f"freeze record {name!r} exists already")
    records[name] = {"files": {**file_hashes(), FREEZE_KEY: _sha256(path)}, "commit": commit,
                     "frozen": time.strftime("%Y-%m-%d"), "log": f"results/runs/{name}/model_prompts.jsonl"}
    AUTO_FREEZE_FILE.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print(f"frozen {name}: {records[name]['files']} at {commit[:10]}")
