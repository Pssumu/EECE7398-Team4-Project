# Netlist dialects and v1 capability matrix (M0)

> **project/ copy** (2026-12-03) of `members/Zhaoting-Zhou/code/docs/netlist_dialects.md`. Implemented in `netlist_ir/parser.py`. Differences from the text below, pending Zhaoting's confirmation: `M`/`Q` lines are supported (polarity from `.model`, else the model name, else `unknown` → refused by the adapter); an R/C/L without a value is a warning (`value_missing`), not an error; a top port that touches no device is dropped with a warning (`unused_port`); a diode model without `.model` is a warning (`model_not_defined`). Changes: `docs/change_logs/2026-12-03_shared_work/`.

Status: **draft, 2026-12-02**. Points 1–2 of §5 approved by Zhaoting (IR owner); 3–4 still open.
Input: the 12 Analog Canvas samples in [`../tests/data/samples/`](../tests/data/samples/README.md).
Rule from the work plan: v1 only implements what the samples (and the hand-written
tests) actually use. Anything else is rejected with a specific reason (`parse_failed`),
never guessed.

## 1. What the samples contain

Counts are over all 12 files (157 non-empty lines after the title).

| Feature | Count | Files | Notes |
|---|---|---|---|
| Empty first line (title) | 12 | 12 | SPICE rule: line 1 is the title and is ignored |
| `.subckt` / `.ends` | 14 / 14 | 12 | Every file wraps the circuit in a subckt; `.ends` repeats the name |
| No `.end` | — | 12 | File just stops after `.ends` |
| Top cell named `dut` | — | 11 | `tapx4d26wf` uses `sigma_adc`; `ag-1605/1635` also define `opamp` |
| `X…` sky130 MOS (`XM…`) | 67 | 7 | `sky130_fd_pr__nfet_01v8` ×42, `pfet_01v8` ×25; always 4 nodes D G S B |
| `X…` sky130 BJT (`XQ…`) | 7 | 5 | `pnp_05v5_W0p68L0p68` ×6 (3 nodes), `npn_05v5_W1p00L1p00` ×1 (4 nodes) |
| `X…` user subckt instance | 2 | 2 | `X1 … opamp` in `ag-1605`, `ag-1635` |
| `R` | 37 | 8 | |
| `C` | 11 | 4 | |
| `V` / `I` | 3 / 2 | 2 / 2 | Form `name p n DC value`; one lower-case `vs` |
| `D` | 1 | 1 | Model from `.model … D(...)` |
| `J` | 1 | 1 | Model `NJF` from `.model … NJF(...)` |
| `F` (CCCS) | 1 | 1 | Controls through an inserted 0 V sense source (§3.4) |
| `.model` | 2 | 1 | Inside the subckt |
| `.global` | 1 | 1 | `.global VDD` in `ag-1605`; `opamp` uses `VDD` without a port |
| `key=value` params | all X lines | — | `l w nf m`; `m=1` everywhere |
| Value suffixes | — | — | `k` `p` `u` `m` `fF` `kΩ` `Ω` `GΩ` |
| Node names with `+`/`-` | — | 1 | `VCM-VGS22`, `VCM+VGS23` in `amsnet-749` |
| Node `0` or `gnd` | 0 | 0 | Ground is always a named port (`VSS`, `VEE`, …) |
| Comments, `+` continuation, `.include/.lib/.param`, `M`/`Q` lines, `E/G/H`, `{}` | 0 | 0 | Not seen at all |

## 2. Capability matrix (v1)

**S** = supported, **R** = rejected with a reason in v1, **K** = kept as metadata only (does not affect connectivity).

### 2.1 File structure

| Item | v1 | Rule |
|---|---|---|
| Title line | S | Line 1 always ignored, even if it looks like a device |
| `*` / `;` / `$` comments, `+` continuation | S | Already in the start-card parser; covered by tests |
| `.end` | S | Optional |
| `.subckt NAME ports…` / `.ends [NAME]` | S | `.ends NAME` must match the open subckt, else R |
| Nested `.subckt` definition | R | Not in samples |
| Top cell | S | If the file has devices outside any subckt, the file level is the top. Otherwise the top is the **one** subckt that no other subckt instantiates; its ports are the circuit's external ports. Zero or several candidates → R (`ambiguous_top`), unless given `--top NAME` |
| Unused extra subckt | R | A defined subckt that is neither the top nor instantiated |
| Recursive instantiation | R | |
| `.global NET…` | S | That name means one net in every scope. It does **not** equal node `0` |
| `.model NAME TYPE(params)` | S | Only for polarity/type lookup of `D`, `J`. Params kept as text (K). Duplicate name → R |
| `.include` `.lib` `.param` `.if` `.option` analysis cards (`.tran` …) | R | |
| `{…}` expressions, quoted strings | R | Already rejected by the bad-character check |

### 2.2 Devices

| Line | Type in IR | Pins (in order) | v1 |
|---|---|---|---|
| `R` `C` `L` | resistor / capacitor / inductor | `p n` | S, value required |
| `V` `I` | vsource / isource | `p n` | S; `DC` keyword optional; value optional (default 0) |
| `D` | diode | `a k` | S; model must exist and be type `D` |
| `J` | jfet | `d g s` | S; polarity from model type `NJF` → n, `PJF` → p; missing/other model → R |
| `F` | cccs | `p n` + control `V` name | S; control source must exist (§3.4) |
| `X… <sky130 nfet/pfet>` | mosfet | `d g s b` | S; polarity n/p from model name |
| `X… <sky130 npn_05v5*>` | bjt | `c b e s` | S; polarity npn |
| `X… <sky130 pnp_05v5*>` | bjt | `c b e` | S; polarity pnp |
| `X… <user subckt>` | — (flattened) | subckt port order | S; node count must equal port count |
| `X… <anything else>` | — | — | R (`unknown_subckt`) |
| `M` `Q` lines, `E` `G` `H`, `B` `K` `S` `W` `T` | — | — | R in v1 (not in samples; `M`, `Q`, `E`, `G`, `H` are first in line for M2) |

The sky130 table lives in one place in the code (model-name pattern → type, polarity,
pin list), so a new PDK cell is one row. **Pin orders above still need one check
against the sky130 PDK cell definitions before M1 code depends on them.**

### 2.3 Names and values

| Item | v1 | Rule |
|---|---|---|
| Device / node names | S | Case-insensitive in SPICE. IR keeps the original spelling; two spellings that differ only by case → R (existing rule) |
| `+` `-` inside node names | S | Only a line *starting* with `+` is a continuation |
| Duplicate device name in one scope | R | |
| Node `0` / `gnd` | S | `0` is the global ground. `gnd` is **not** merged with `0` unless a dialect flag says so; using both without the flag → R (existing rule) |
| `vdd` / `vss` / `vcc` / `vee` | S | Never merged with anything by name; `role` hint only (M1) |
| Numeric values | K | Number + optional SPICE scale (`f p n u m k meg g t`, case-insensitive, `m` = milli) + optional unit letters ignored (`Ω`, `ohm`, `F`, `V`, `A`). IR stores the raw text and the number; unparseable number → `null` + warning, not a failure (values never change connectivity) |
| `key=value` params (`l w nf m`) | K | Stored per device. `m>1` is kept as `multiplicity`; drawn as one symbol |

## 3. Semantics that need care

### 3.1 Flattening (v1 outputs flattened schematics only)
- Instance IDs are hierarchical paths: `X1.XM3`. Top-cell devices keep their bare name.
- Inside an instance, a node is: a **port** → bound to the parent net it is connected to;
  a **global** → the global net; otherwise a local net named `X1.net0`.
- Same-named ports of two instances (`X1.OUT`, `X2.OUT`) are never merged by name;
  only the binding decides.

### 3.2 External ports
The top cell's port list is the circuit's I/O. In `ag-1605` the top `dut` exposes
`VSS Vout`, while `VDD` exists only as a global inside `opamp`. The IR marks top
ports as `external: true`; a global that is not a top port is still a real net.

### 3.3 No ground node
None of the samples use `0`. Ground/supply meaning comes only from port names
(`VSS`, `VEE`, `VEE2`, …). The parser does not invent a ground; the `role` hint
(M1) gives layout a best guess with a confidence value.

### 3.4 Current-sense source (`i2n-236`)
Analog Canvas splits a branch with a 0 V source named `V__icm_sense_<hash>` so that
`F1` can sense its current. Electrically this is a real element between two different
nets (`net1` and `__icm_sense_node_…`). **v1 keeps it as an ordinary vsource**
(truth first) and adds `role: current_sense` so the drawer may show it as an ammeter.
The parser never merges the two nets.

## 4. Smoke-test expectation for the samples

After M1/M2, every sample must either parse or fail with a reason from this matrix.
With the matrix above, all 12 are expected to **parse**:

| File | Needs |
|---|---|
| amsnet-749, ar-3919 | top-cell detection; `+`/`-` names; sky130 pnp |
| amsnet-771, dtdv69ap92, kcenscf4hr, pazc8qrrzy | sky130 MOS; `I` source |
| ar-3999 | sky130 npn (4-pin); `Ω` values; lower-case `vs` |
| i2n-236 | `F` + sense source |
| i2n-1040 | `.model`, `D`, `J`, sky130 pnp |
| ag-1605 | `.global`, user subckt, flattening |
| ag-1635 | user subckt, flattening |
| tapx4d26wf | top cell not named `dut`; `fF`, `GΩ` |

Today (start-card parser) all 12 fail on line 2 (`.subckt` / `.global` unsupported), as expected.

## 5. Decisions and open points

Decided by Zhaoting (2026-12-02):
1. Current-sense source: kept as an ordinary vsource for now (§3.4).
2. Top cell: auto-detected; `--top` only as an override (§2.1).

Still open:

3. Keep `M`/`Q`/`E`/`G`/`H` rejected until the public set shows them (plan rule), or add them
   in M2 right away because textbook circuits almost always use `M`/`Q` lines?
4. Check the sky130 pin orders (§2.2) against the PDK before M1 (Zhaoting is checking).
