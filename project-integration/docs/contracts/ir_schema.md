# `netlist.json` — IR v0 (`ir_version` 0.2)

> **project/ copy** (2026-12-03) of `members/Zhaoting-Zhou/code/docs/ir_schema.md`. In `project/` the code is `netlist_ir/` (parser, roles, check, adapter); the checker now also enforces R6 `0`+`gnd` without `gnd_is_0` and R8 control in the same hierarchy scope. Changes: `docs/change_logs/2026-12-03_shared_work/`.

Status: **v0 draft approved by Zhaoting, 2026-12-02** (IR owner; work plan §0, M1-A).
Decisions are in §8. Still a 0.x draft: it is frozen as 1.0 only after the first real
end-to-end run (M1-D).

- Machine-readable schema: [`../schemas/netlist.schema.json`](../schemas/netlist.schema.json)
  (JSON Schema 2020-12).
- Checker: `python -m ir <file.json> …` runs the schema **and** the cross-reference rules
  of §5 (`ir.check()` / `ir.validate()` in Python).
- Worked example: [`../schemas/examples/hier_example.sp`](../schemas/examples/hier_example.sp)
  → [`hier_example.netlist.json`](../schemas/examples/hier_example.netlist.json)
  (flattened by hand, checked against the rules; the parser cannot produce it yet).
- Input dialects and the capability matrix: [`netlist_dialects.md`](netlist_dialects.md).

## 1. Purpose and versioning

`netlist.json` is the **connectivity truth** for the whole pipeline: structure, layout,
routing and the verifier all read it. The parser either writes a document that passes
`ir.check` or fails with `parse_failed`; it never writes a partly-right document.

- `ir_version` `0.x` = v0 drafts. Any change to this file or the schema bumps it.
- After the first real end-to-end run (M1-D) the format is frozen as `1.0`. From then on
  a breaking change needs a new major version and Zhaoting's approval recorded in the PR.
- Readers must refuse an `ir_version` they do not know.

## 2. Top level

| Field | Type | Meaning |
|---|---|---|
| `ir_version` | `"0.2"` | |
| `source` | `{file, sha256}` | input file name and SHA-256 of its text (to detect a stale IR) |
| `title` | string | SPICE line 1, kept as is |
| `dialect` | `{name, gnd_is_0}` | how node names were read. `name` is `"spice"` only for now. `gnd_is_0` true means `gnd` was merged into `0`; default false (§4.3) |
| `top` | string \| null | name of the top `.subckt`; `null` for a flat file |
| `ports` | list of net names | external ports **in the top cell's port order**; empty for a flat file |
| `globals` | list of net names | nets that exist in every scope: `0` (if used) and every `.global` name that is used |
| `devices` | list of device | every primitive device after flattening (§3) |
| `nets` | object: net name → net | every net (§4) |
| `warnings` | list of `{code, message, line?, device?}` | things that do not change connectivity (e.g. `value_not_numeric`). Errors are never warnings |

No other top-level fields are allowed.

## 3. Devices

Common fields:

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | unique **hierarchical path**: top-cell devices keep their name (`R1`); a device inside instance `X1` is `X1.XM3`; nested: `X1.X2.R4`. `.` is reserved as the separator, so a SPICE name containing `.` is rejected |
| `type` | yes | one of the types below |
| `pins` | yes | pin name → net name. The pin set is fixed per type (table below); missing or extra pins fail the schema |
| `line` | yes | 1-based line in the source file of the device line (for a flattened device: its line inside the `.subckt` definition) |
| `subckt` | yes | name of the `.subckt` the line is in; `null` for file level |
| `polarity` | per type | see table |
| `model` | per type | model or PDK cell name as written (`sky130_fd_pr__nfet_01v8`, `NJF` model name) |
| `value` | per type | `{raw, number}`: `raw` = the value tokens as written, joined by one space; `number` = SI value of the first numeric token after an optional `DC`, or `null` (+ warning) if not a plain number. A source without a value is `{"raw": "", "number": 0.0}` (SPICE default) |
| `params` | no | `key=value` parameters, keys lower-case, values as written (`l`, `w`, `nf`, `m`) |
| `multiplicity` | no | integer ≥ 1 from `m=`; absent means 1. Drawn as one symbol |
| `control` | cccs only | `id` of the controlling vsource (same hierarchy prefix as the cccs) |
| `role` | no | `"current_sense"`: a 0 V vsource that only exists so a `F` can sense a current (dialect doc §3.4). Drawing hint only; connectivity unchanged |

Types (only what the v1 capability matrix supports; adding a type bumps `ir_version`):

| `type` | Pins | `polarity` | `model` | `value` |
|---|---|---|---|---|
| `resistor` `capacitor` `inductor` | `p n` | — | — | required |
| `vsource` `isource` | `p n` | — | — | required |
| `cccs` (`F`) | `p n` | — | — | required (gain); `control` required |
| `diode` | `a k` | — | required | — |
| `jfet` | `d g s` | `n` \| `p` | required | — |
| `mosfet` | `d g s b` | `n` \| `p` \| `unknown` | required | — |
| `bjt` | `c b e` + optional `s` (substrate) | `npn` \| `pnp` \| `unknown` | required | — |

`polarity: unknown` is allowed for `mosfet` and `bjt` only (plan M1-A: draw a neutral
symbol, count "symbol decidable" separately from "connectivity kept").

## 4. Nets

```json
"VSS": {"pins": [["F1", "n"], ["X1.XM1", "b"], ["X1.XM1", "s"]],
        "role": {"kind": "ground", "confidence": 0.8}}
```

| Field | Required | Meaning |
|---|---|---|
| `pins` | yes | non-empty list of `[device id, pin name]`, sorted, no duplicates |
| `role` | no | layout hint `{kind, confidence}`; `kind` ∈ `supply ground bias io signal`, `confidence` ∈ [0, 1]. **Never** used for connectivity or for merging nets |

### 4.1 Net names

- Names are kept as written (case included). Two names that differ only by case are
  rejected by the parser until a dialect says they are the same.
- Top-cell nets and globals keep their name: `VSS`, `mid`, `VDD`, `0`.
- A net local to an instance is prefixed with the instance path: `n1` inside `X1` → `X1.n1`.
- A subckt **port** inside an instance takes the name of the parent net it is bound to
  (in the example, `amp`'s `OUT` inside `X1` is `mid`). Two instances' same-named ports
  are therefore never merged by name; only the binding decides.
- If a written top-level name would collide with a generated local name (a top net
  literally called `X1.n1`), the parser fails (`parse_failed`, `net_name_collision`)
  instead of renaming.

### 4.2 Globals

`0` is always global. A `.global` name is one net in every scope. A `.global` name that no
device uses is dropped with a warning. A global is **not** ground unless it is `0`.

### 4.3 Ground

Only `0` is ground. `gnd` stays a separate net unless the dialect is set explicitly with
`gnd_is_0: true` (then it is merged into `0` and no net named `gnd` may remain). Using
both `0` and `gnd` without the flag is `parse_failed`. `vdd`/`vss`/… are never merged
with anything by name; layout gets them only as a `role` hint.

### 4.4 Role hints (`parser/roles.py`)

Rules run on the lower-cased **last segment** of the net name (`X1.vbias` → `vbias`);
the first match wins; a net that matches nothing gets **no** `role` (absent = no hint).

| Order | Name pattern | `kind` | `confidence` |
|---|---|---|---|
| 1 | `0` | ground | 1.0 |
| 2 | `gnd` `agnd` `dgnd` `vss` `vssa`… (+ digits) | ground | 0.9 |
| 3 | `vdd` `vcc` `vpp` `avdd` `dvdd` `vdda`… (+ digits) | supply | 0.9 |
| 4 | `vee` (+ digits) — a rail, but may be the negative supply | supply | 0.6 |
| 5 | `bias…` `vbias…` `ibias…` `vb[n/p]N` `ib[n/p]N` `vcmN` | bias | 0.7 |
| 6 | any other **top-cell port** | io | 0.8 |
| 7 | top-level (not subckt-local) name like `in` `out` `vin` `vout` `vo` `inp` … | io | 0.5 |

Only names and port membership are used; device connections are not (a vsource from a
net to ground could be a supply or an input, so it would be a guess). Roles never merge
nets: `VSS` and `gnd` both get `ground` and stay two nets (tested).

## 5. Rules the schema cannot express (checked by `ir.check`)

| # | Rule |
|---|---|
| R1 | Device `id`s are unique, also ignoring case |
| R2 | Net names are unique ignoring case |
| R3 | `devices[*].pins` and `nets[*].pins` describe exactly the same set of (device, pin, net) — each direction is checked |
| R4 | Canonical order: `nets` keys sorted and each `pins` list sorted (Python code-point order, so upper case before lower case) — two runs on the same input give byte-identical files |
| R5 | Every name in `ports` and `globals` is a net; `top: null` ⇒ `ports` is empty |
| R6 | `gnd_is_0` ⇒ no net `gnd`; if net `0` exists it is in `globals` |
| R7 | An `id` containing `.` has a non-null `subckt` |
| R8 | A `cccs`'s `control` is the `id` of an existing `vsource` |
| R9 | `role: current_sense` only on a `vsource` with value 0 |
| R10 | A warning's `device` names an existing device |

Not checked here (verifier's job, M1-C): whether the drawing matches this file.

## 6. Changes from 0.1 (start-card parser)

| 0.1 | 0.2 |
|---|---|
| `source`: file name string | `{file, sha256}` |
| `value`: list of raw tokens | `{raw, number}` |
| `nets`: name → list of `[dev, pin]` | name → `{pins, role?}` (room for hints without a breaking change later) |
| — | `dialect`, `top`, `ports`, `globals`, `warnings`, per-device `subckt`, `params` |

The start-card parser already writes 0.2 for flat R/C/L/V/I netlists and its output passes
`ir.check` (tests in `tests/test_ir.py`). It writes `role` hints (§4.4). It does not yet write hierarchy or the
other device types — that is M2.

## 7. Example (excerpt)

From [`hier_example.netlist.json`](../schemas/examples/hier_example.netlist.json):

```json
{"id": "X1.XM1", "type": "mosfet", "polarity": "n", "model": "sky130_fd_pr__nfet_01v8",
 "pins": {"d": "mid", "g": "IN", "s": "VSS", "b": "VSS"},
 "params": {"l": "0.15", "w": "1", "nf": "1", "m": "2"}, "multiplicity": 2,
 "line": 4, "subckt": "amp"}
```

`X1` binds `amp`'s ports `IN OUT VSS` to `IN mid VSS`, so `amp`'s `OUT` becomes `mid`
and `amp`'s local `n1` becomes `X1.n1`.

## 8. Decisions (Zhaoting, 2026-12-02)

1. **`nets` is an object** `{pins, role?}`, not 0.1's plain list, so fields can be added
   without breaking readers.
2. **`role` is filled by the parser in M1**, from port names and device connections,
   always with a confidence value. Structure/layout may ignore it; it never affects
   connectivity.
3. **The 4-pin sky130 npn's substrate pin is `s`.** The pin order itself still waits for
   Zhaoting's check against the PDK (dialect doc §5 item 4); if the order changes, the
   name stays `s`.
4. **`ports` keeps the top cell's port order.**
5. **Name collisions fail** (`parse_failed`, `net_name_collision`); the parser never renames.
6. Before freezing 1.0, ask teammates at the Wednesday sync which per-device fields layout
   still needs (e.g. a symbol hint). Anything they need is added as a 0.x bump.
