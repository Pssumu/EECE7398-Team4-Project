# Minimal verifier (M1-C, IR layer)

Status: **draft, 2026-12-02**. The IR layer works on the RC and CMOS-inverter samples
plus a fault set (`tests/test_verify.py`). The **layout input format is provisional**
(§2): it stands in until the geometry conventions are agreed with Yaohui (M1-B). The SVG
layer is not started (it needs M1-B too).

```
python -m verify <netlist.json> <layout.json> [-o report.json]   # exit 0 pass, 1 fail, 2 unverifiable
```

```python
from verify import verify
report = verify(netlist, layout, svg=None)
```

## 1. What it checks

Truth = `netlist.json` (IR v0, checked with `ir.check` first). The drawing's connectivity
is rebuilt **only from geometry and visible text**; the verifier never reads a `net`
field from the layout (work plan principle 3; a test plants a lying `net` field).

Order: device set → rebuild by union-find (§3) → exact comparison per net (§4) → labels
and external ports.

## 2. Layout input (PROVISIONAL, `layout_version` `"0.1-draft"`)

```json
{
  "layout_version": "0.1-draft",
  "devices":   [{"id": "R1", "type": "resistor", "pins": {"p": [10, 20], "n": [20, 20]}}],
  "wires":     [{"id": "w1", "from": [0, 10], "to": [0, 20]}],
  "junctions": [[20, 20]],
  "labels":    [{"text": "out", "at": [30, 20]}]
}
```

- All coordinates are **integer grid points**; anything else → `unverifiable`.
- `devices[*].pins` are the pin anchor points. In the real pipeline these come from the
  shared symbol library + placement/rotation/mirror (M1-B); here they are given directly.
- `wires` are straight segments (any direction). Polylines are several wires.
- `type` is optional; if given it must equal the netlist type.
- Only `verify/layout.py` knows this format. When M1-B fixes the real one, only that
  loader changes.

## 3. Rebuilding connectivity (`verify/geometry.py`)

Candidate points = wire endpoints, junction dots, pin anchors, label anchors. Wires that
cross anywhere else never connect. At each point P count **arms**: a wire passing through
P gives 2, a wire ending at P gives 1, a pin anchored at P gives 1.

| At P | Result |
|---|---|
| junction dot | everything at P connected (dot with ≤ 2 arms → warning `redundant_junction`; dot on nothing → `floating_junction`) |
| ≤ 2 arms, no dot | connected (end-to-end, corner, straight split, pin on a wire end, two pins touching) |
| 3 arms, no dot | `ambiguous_t` — nothing connected there. This includes a pin landing on the middle of a wire |
| 4 wire arms forming two straight lines, no dot | crossing: each line continues, the two do **not** connect. A label there → `label_at_crossing` |
| 4 arms including a pin, no dot | `pin_at_crossing` |
| anything else, no dot | `ambiguous_point` |

Because arms are counted per point, a crossing gives the same result whether neither,
one or both wires are split there (tested: unsplit / one-split / both-split, with and
without a dot).

Also: collinear wires sharing more than one point → `overlap_wire` (and read as one
wire); zero-length wire → `zero_length_wire`; wires touching no pin or label →
`floating_wire`; a wire end on nothing → warning `dangling_wire_end`.

**Labels** attach to what is at their anchor (label on nothing → `floating_label`).
Labels with the same text are one net: the first version draws flattened schematics, so
the sheet is one scope.

## 4. Comparison with the netlist (`verify/compare.py`)

- **Device set:** `missing_device`, `extra_device`, `type_mismatch`, `missing_pin`, `extra_pin`.
- **Interchangeable pins:** only R/C/L ends. If drawing a resistor the other way round
  fits the rest of the drawing better, its pins are relabelled before comparing. MOS D/S
  are **not** interchangeable.
- **`open`:** one netlist net is drawn as several pieces (includes undrawn pins).
- **`short`:** one drawn piece contains pins of several netlist nets.
- **`wrong_pin`:** extra diagnosis on top of open/short. Two pins of a device each sit on
  the other one's net, e.g. a MOS with D and S swapped. Reported with the instance, the
  pins, and expected/actual nets.
- **Labels:** a label that names a net must be on that net (`label_mismatch`). A label
  that names no net is `unknown_label`. Every external port (`ports`) needs a label
  (`missing_port_label`).

## 5. Report (`report_version` `"0.1"`)

| Field | Meaning |
|---|---|
| `ir_status` | `pass` (no errors) / `fail` / `unverifiable` (netlist not valid IR, or layout cannot be read; `reason` says why) |
| `svg_status` | always `unverifiable` for now, with `svg_reason` |
| `exact_match` | true iff `ir_status == "pass"` |
| `nets_total`, `nets_matched`, `net_match_rate` | per-net exact match: a net matches if one drawn piece has exactly its pins |
| `errors` | `{type, message, instance?, pin(s)?, net(s)?, expected?, actual?, at?}` |
| `warnings` | drawing issues that do not change connectivity |
| `summary` | short text for the agent / a human, at most 20 error lines |

## 6. Tests (`tests/test_verify.py`)

- Correct drawings pass: RC divider (two T junctions with dots, `0` label); CMOS
  inverter (hand-written truth `tests/data/verify/inverter.netlist.json`, label-merged
  `vdd`/`0`, one T with a dot).
- R drawn reversed still passes; a lying `net` field cannot hide an open.
- Faults caught: deleted wire, moved pin, extra wire (with dots → `short`; without →
  `ambiguous_t`), MOS D/S swapped (`wrong_pin`), missing dot, swapped labels, label on the
  wrong net, unknown/floating label, missing/extra device, wrong type, missing pin,
  collinear overlap, floating wire/junction, zero-length wire, unlabelled port.
- Crossings: 3 split variants × dot/no dot; pin on a crossing.
- Unverifiable: invalid IR, wrong `layout_version`, non-integer coordinate, duplicate wire id.

## 7. To agree with Yaohui (M1-B) before this is final

1. The real layout/SVG format (replaces §2), including how pin anchors are computed
   from the symbol library.
2. The point rules in §3, especially: a pin landing on the middle of a wire counts as a
   T and needs a dot; same-text labels merge across the whole sheet.
3. Grid unit, and whether diagonal wires are allowed (the verifier accepts them now).
