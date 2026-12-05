# Minimal verifier (M1-C, IR layer)

> **project/ copy** (2026-12-03) of `members/Zhaoting-Zhou/code/docs/verifier.md`. In `project/` the package is `acceptance/` (`python -m acceptance`). Since 2026-12-03 the **SVG layer exists** (`acceptance/svg.py`; rules in its docstring: ids, off_grid, pin_misaligned, missing/extra_junction, viewbox_clip, viewbox_margin warning, plus every connectivity kind rebuilt from the drawn geometry; SVG-layer diffs have stage `render`, body kinds `layout`), `acceptance/convert.py` turns an `agents/ir.py` Layout into the layout input with the shared junction rule (`agents/junctions.py`), and the CLI accepts either layout format. `svg_reason` `not_implemented` is replaced by `svg_unreadable`. The summary line now starts with `IR PASS/FAIL` and names the SVG layer. Changes: `docs/change_logs/2026-12-03_shared_work/`. Later the same day (Codex review, Yaohui's answers): new IR kinds `port_not_connected`, `label_conflict`; new SVG kinds `pin_detached`, `label_detached`, `leader_touches_net`; new `svg_reason` values `svg_unsupported`, `font_unmeasurable`; text measured with DejaVu Sans (`metrics.svg.text_measure`); an unreadable input file gives exit 2 (unverifiable), not 3. Round 3 (Codex re-review): IR and SVG kind `missing_junction` (same-net crossing without a dot; IR stage `route`); SVG kinds `grid_mismatch` and warning `font_assumed`; the layout input may carry an optional `grid`; all ids in an SVG must be unique; an SVG that cannot be read or decoded leaves the IR layer judged (exit 2). Round 4: the SVG must stay inside a **whitelisted subset** (elements `svg g line polyline polygon rect(rx=0) circle ellipse path text`; attributes `id class transform style data-*`, geometry, and the properties `stroke fill stroke-width stroke-opacity fill-opacity opacity stroke-linecap stroke-linejoin stroke-miterlimit visibility display font-family font-size text-anchor fill-rule`; colours `none`, `#rgb`, `#rrggbb`, basic names, `transparent`; plain-number lengths; `style` as `name: value` pairs, each once, no `!important`; strict path grammar; curves only in device symbols; text styles only at defaults). Anything else -> `svg_unsupported` (`font_unmeasurable` for text styles). Full list: the docstring of `acceptance/svg.py`. Round 5: path data starts with M/m; a painted element with no electrical role must not touch the circuit; SVG device polarity is checked; an external port reached only by legal implied bodies needs no label (IR and SVG layers, as in the Layout gate). Round 6: no nested data-kind groups; `label-leader` only inside label groups; one device group per device, `data-type` required (nmos/pmos/npn/pnp for MOS/BJT with a known polarity).

Status: **draft, 2026-12-02**. The IR layer works on the RC and CMOS-inverter samples
plus a fault set (`tests/test_verify.py`). The **layout input format is provisional**
(§2): it stands in until the geometry conventions are agreed with Yaohui (M1-B). The SVG
layer is not started (it needs M1-B too).

```
python -m verify <netlist.json> <layout.json> [--svg drawing.svg] [-o report.json]
# exit 0 requested layers pass, 1 a layer fails, 2 none fails but one is unverifiable, 3 verifier crashed
```

```python
from verify import verify
report = verify(netlist, layout, svg=None)
```

## 1. What it checks

2026-12-03 follow-up: a label leader is checked against the full visible pin
lead of another drawn electrical piece, not just its outer endpoint. For
interchangeable R/C/L terminals, when local orientation inference does not
match the complete pin partition, an exact graph match is attempted with fixed
device identities, fixed polarized pins and known net labels. The search is
bounded (300 graph nodes and 10,000 feasibility checks); if it cannot prove a
match, the original conservative diagnostics are retained, so some large or
ambiguous but valid drawings may still be rejected. This is not a guarantee
that all passive chains can be resolved within the bound.
The leader-contact test uses line centre geometry; stroke-width clearance for
nearby but non-intersecting strokes remains a separate readability limitation.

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
- `body` (MOS only, optional): `"drawn"` (default) or `"implied"` = the body is left out on
  purpose, with no `b` anchor (rule B + M1, `notes/SHARED_WORK_CN.md` item 1 decision 2). The
  verifier puts an implied body back on the drawn piece that carries the default rail's name
  (NMOS → the one `ground` net, PMOS → the one `supply` net, from the truth's `role` hints).
  If there are several ground (supply) nets it reports `body_must_be_drawn` (M1); if the
  body's truth net is not that rail, `body_not_on_rail`. Either way the pin stays unattached,
  so the net is also reported `open`.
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

## 5. Report (`report_version` `"0.2"`)

Agreed 2026-12-03 (`notes/SHARED_WORK_CN.md`, item 5(a)). Used for final acceptance only
(shared fixtures, the end-to-end run, the batch); Alessio's agent feedback loop and Yaohui's
route-candidate gates keep their own interfaces for now.

| Field | Meaning |
|---|---|
| `report_version` | `"0.2"`; frozen as `1.0` after the end-to-end run (item 4), independent of the netlist IR version |
| `ir_status`, `svg_status` | `pass` / `fail` / `unverifiable`, each layer judged on its own: an IR failure does not stop the SVG layer |
| `ir_reason`, `svg_reason` | machine-readable code when `unverifiable`, else `null`: `not_requested`, `missing_svg`, `not_implemented`, `invalid_netlist`, `layout_unreadable`, `unsupported_version` |
| `metrics` | `{"ir": {nets_total, nets_matched, net_match_rate}}` (`null` when unverifiable); a net matches if one drawn piece has exactly its pins |
| `diffs` | every finding, errors and warnings (see below); a layer fails iff it has a diff with `severity: "error"` |
| `summary` | short text for the agent / a human, at most 20 error lines |

Each diff:

| Field | Required | Meaning |
|---|---|---|
| `kind` | yes | `open`, `short`, `wrong_pin`, `ambiguous_t`, … (table `STAGE` in `verify/core.py`); SVG layer adds `missing_junction`, `extra_junction`, `pin_misaligned`, `viewbox_clip` |
| `layer` | yes | `ir` / `svg` |
| `severity` | yes | `error` / `warning` |
| `stage` | yes | the one stage that should change: `parse` / `layout` / `route` / `render` / `unknown` (Alessio's `placement`→`layout`, `routing`→`route`, `names`→`layout` or `render`) |
| `message` | yes | what is wrong, in words |
| `hint` | no | what to change |
| location | by kind | flat fields: `at: [x, y]` (grid), `points`, `net` + `pins` (open), `nets` (short), `device`, `label`, `wires`, `element_ids` (SVG) |
| `pins` | by kind | `[{"device": "M2", "pin": "D"}]` (objects, since hierarchical names contain `.`) |
| `expected`, `actual` | by kind | e.g. `open.actual` = the drawn pieces, each a list of pins |

A missing dot that causes an open is reported twice: `missing_junction` (cause, SVG layer)
and `open` (consequence). Readers must accept unknown kinds: a new kind is a minor version,
renaming or removing a field or changing its meaning is a major version.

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
