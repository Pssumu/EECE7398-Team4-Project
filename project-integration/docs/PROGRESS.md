# Progress log: Agents module (Alessio Marella)

What has been done so far, how to rerun it, and the open questions.
The full plan is in [../DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md).

Last updated: 2026-12-02

| # | Step | Plan step it serves | Status |
|---|---|---|---|
| A | Shared data format (Python dataclasses) | 1 | Done, v0.1 |
| B | Getting schematic pictures for the gallery circuits | 2, 5, 6 | Done |
| C | 100-circuit validation set (`validation100`) | 2, 6 | Superseded by F (folder no longer in `data/`) |
| D | Razavi textbook reference set (`razavi27`) | 2, 6, 7 | Superseded by F (folder no longer in `data/`) |
| E | Original source netlists and figures | 2 | Done (extended in F) |
| F | Provenance audit + human-made datasets `verified100` and `razavi_cmos96` | 2, 6, 7 | Done (`verified100` became `verified93` in H) |
| G | SPICE netlists for both datasets (`spice/<id>.sp`) | 1, 2, 4 | Done |
| H | Keep only fully SPICE-compatible samples: `verified93` + `razavi_cmos96` (189 circuits) | 1, 2, 4 | Done |
| I | SPICE reader + gallery adapter (gallery drawing → our `Netlist` + `Layout`), checked on all 189 | 2, 6 | Done |
| J | Rubric review against the literature, Razavi's text and his figures → rubric v0.2 (R1–R15) | 2, 5, 7 | Done |
| K | Rubric code checks R1–R6, R11–R13, validated on 189 gallery layouts with broken copies | 2, 4, 6 | Done |
| L | Two layout fields; checks R14, R15 and code parts of R7, R9 (R8 left to vision); all validated | 1, 2, 6 | Done |
| M | Edit language: 14 typed operators; every broken copy repaired by its edits | 3, 4, 6 | Done |
| N | Agent loop with stand-ins (mock Env, gate, rule-based agents); break-and-recover 899/949 | 4, 6 | Done |
| O | Symmetry and grouping made correctness constraints in the gate | 2, 4 | Done |
| P | Symmetry and grouping as structural correctness (SYM, GRP), calibrated against the human figures; gate: never worse | 2, 4, 7 | Done |
| Q | Model layer part 1: Claude wrapper on the subscription (cache, usage log), critique format, vision critic; checked on 5 pictures | 5 | Done |
| R | Model layer part 2: sign in with your own Claude account, R4 PMOS-tail fix, full rule definitions in the prompts, textbook symbols in the stand-in renderer, model refiner, loop with model agents (3/3 repaired, replay from cache) | 5 | Done |
| S | Model layer part 3: pairwise vision judge (both orders); known-answer check 28/28 originals win, 4/4 identical pairs "no difference"; optional judge step in the gate (off by default); review page `judge_check.html` | 5, 6, 7 | Done |
| T | The critic on its own (one picture, no code findings): described the break in 24 / 28 broken copies (2 partly, 2 R13 missed); loose rule numbers | 5, 7 | Done |
| U | The loop with the judge in the gate: 3/3 still repaired; judge accepted 3 of 10 (2 better, 1 no better by eye), its checked refusals right; review page `model_loop_judge.html` | 5, 6 | Done |
| V | Names placed by code, clear of the drawing: names touching something 1,352 → 7 of 3,356; the gate counts what is left; old pictures kept for replays; review page `text_clearance.html` | 4, 5 | Done |
| W | The L1 stage (proposal stage 5) with stand-ins for the initial placement and the recommendations, and a router that avoids running on another net: every circuit from its SPICE netlist; code-only L1 halves the weighted Level 1 problems (3,102 → 1,504); model agent on 3 circuits; broken-copy repair 935 → 961; review page `l1_check.html` | 4, 5, 6 | Done |
| X | The placement as one plan (proposal stage 3, now written on Qian's behalf): symmetric blocks as one mirror image, switches lying flat, capacitors ground end down, clock names recognised; a 20-circuit prototyping set (12/4/4, textbook) that makes `check_l1.py` a 2-minute run; on the 20, weighted problems after L1 165 → 143; review page `l1_check_proto20.html` | 2, 4, 5 | Done |
| Y | Stage 2 as a graph method: typed device-net graph, block library matched by subgraph isomorphism (pairs, split pairs, cross-coupled pairs, cascodes), signal-flow layering into stages, coupled groups, every block kind of the proposal but CMFB, `structure.json` per circuit; same result as the rules where they were right; on the 20, problems after L1 143 → 130 | 2 | Done |
| Z | A Manhattan maze router (Lee's algorithm with A*: never through a symbol, along another net or over its pins; the default) and stage 3's column ordering by barycentric sweeps as the edit REORDER, which both L1 agents apply; on the 20, problems after L1 130 → 81, only crossings left | 3, 4, 5 | Done |
| Z2 | A fully differential circuit as one mirror image: a later stage driven by the two mirrored nodes joins the symmetry group and is placed outward from the axis (ag-364 now as Razavi draws it); on the 20, problems placed 172 → 157 | 2, 3 | Done |
| Z3 | The minimum for L1: the gate keeps the grid (rows, columns, edge ports), the router keeps wires between the rails, REORDER keeps edge ports; the proposal's score as an option, compared blind (`l1_objective_ab.html`); on the 20, after L1 81 → 96 with orderly drawings; report `agents_report.docx` | 3, 4, 5 | Done |
| Z4 | Claude as the L1 agent: it drives the stage through six tools (look, picture, try_edits, keep, revert, finish) served by our own MCP server; the code vetoes only correctness (connectivity, SYM/GRP, geometric edits); on the 20, after L1 96 (code-only) → 70, 9 circuits clean, rubric 0.943 → 0.953, ~4 min, Claude Code's estimate $3.64; page `l1_claude_proto20.html` | 5 | Done |
| Z5 | Straight-line placement rules (shunt parts on their line, parallel parts aligned, coupling parts between what they join), a jog recommendation, and stage 6's strict verification: the netlist read back from the drawing, matched pin by pin, with hints per stage; every gate allows no new short; Claude gets it as a seventh tool; methods report `methods_report.docx` | 3, 5, 6 | **Done** |
| Z6 | Stage 6 as the proposal describes it, as a stand-in (Zhaoting keeps ownership): typed, pin-aware graph matching of the read-back netlist (VF2, no name trusted, drain and source kept apart), feedback grouped by the stage to change, the metric comparison against baseline and previous iteration, and the fallback policy on each stage's output in the pipeline; on the 20, read-back and graph match agree on all 20, every renamed copy matches, every drain/source swap is refused | 6 | Done (stand-in) |
| Z7 | Stage 1 as the proposal describes it, as a stand-in (Zhaoting keeps ownership): the .subckt hierarchy flattened in SPICE's naming (X1.M1, X1.n1) and kept in netlist.json (`Netlist.hierarchy`), .global nets, the root subckt found on its own, errors that name the line, and `python -m agents.spice IN.sp -o netlist.json`; the 189 dataset circuits read exactly as before | 1 | Done (stand-in) |
| Z8 | New requirement from the professor: the model learns new drawing rules by comparing final schematics with the originals, using a training set for extraction and a held-out test set it never sees (similar characteristics, different schematics); written into the status report and the plan | 5, 7 | Not started |
| Z9 | Stage 4's evaluation as the proposal describes it, as a stand-in (Yaohui keeps ownership): congestion (RUDY-style tiles), routing complexity (wire length over the Manhattan bound), symmetry and grouping quality as metrics, their findings as hints for the agents, and SVG output; the code-only L1 agent answers every hint; given to it as an option, on the 20: 94 → 92 weighted problems, 27 % slower | 4 | Done (stand-in) |
| Z10 | proto20 as a dataset folder laid out like the sets (`data/subsets/proto20/`: index.json/.csv, browse.html, the sets' CSVs, original/png/svg/spice copied), built by `scripts/make_subset_folder.py`, one level down so the whole-dataset scripts never count it twice | data | Done |
| Z11 | The L1 comparison (`l1_claude_proto20.html`) re-evaluated with the stand-ins for stages 1, 4 and 6: every number reproduced, Claude replayed from the cache (no new calls); graph match 17 / 19 / 20; stage 4 shows the code-only agent leaving 3 congested tiles (placed 1, Claude 0); code-only with hints 92 | 5, 4, 6 | Done |
| Z12 | Stages 4 and 6 drive the code-only L1 search: stage 4's hints on, the verifier's shorts first (a gain by themselves), congestion and detours in the tie-break; on the 20, 94 → 90 weighted problems, last short gone (graph match 20 of 20), congested tiles 3 → 2 | 4, 5, 6 | Done |
| Z13 | Claude L1 with the new hints: `look` shows shorts first, stage 4's hints and the crowding measures; stopped for the day; to be run from scratch (all 20) tomorrow | 5 | In progress |

**Standing rules for every dataset**
1. **Human-made only:** each circuit needs the source dataset's original netlist, made by people, and its original figure, a real textbook or paper figure. The two must also be confirmed to agree. Which sources qualify, and the evidence: [SOURCES.md](../datasets/SOURCES.md).
2. **Pictures:** the gallery picture comes from the site. Download the SVG and convert it locally to PNG (the site serves SVG only). Never re-render gallery circuits ourselves. **The gallery picture is an AI redraw**; the human drawing is `original/<id>/figure.*`. One approved exception (2026-11-30): the pairwise judge's known-answer test draws a gallery layout and its broken copy with our renderer, so both pictures of a pair come from one renderer. These test drawings are kept in `runs/judge_pairs/` and in the review pages built from them (`data/judge_check.html`), and are never used as the dataset's picture. The same holds for the check of our renderer's text placement (step V, 2026-12-01): `runs/text_clearance/` and `data/text_clearance.html`. The L1 check (step W) only measures the gallery drawings, routed by our router, and draws only our own layouts.
3. **SPICE netlists, fully compatible only:** every circuit gets `spice/<id>.sp`, converted from the original netlist. Only the syntax changes, and nothing is filled in. A circuit whose original can't be written in SPICE exactly as given is left out (step H). The original file stays in `original/<id>/`.

---

## A. Shared data format

**What:** the three JSON files of the pipeline, written as Python dataclasses. This is my own version. The team's format may use different names, but the information is the same, so it can be aligned later.

| File | Question it answers | Main classes |
|---|---|---|
| `netlist.json` | What connects to what? Ground truth, never edited after parsing. | `Netlist`, `Device` (`pins: {"D": "N1", "G": "INP", ...}`) |
| `structure.json` | What are the parts for? | `Block`, `Stage`, `SymmetryGroup`, `cascode_chains`, `bias_devices`, `net_roles` |
| `layout.json` | Where is each part drawn? The only file the agents change. | `Placement`, `PortPlacement`, `Rail`, `NetLabel`, `Wire` (router only) |

**Conventions**
- Integer grid units; x grows to the right, **y grows downward** (same as SVG and the gallery), so "top" = smallest y.
- Orientation: mirror first, then rotation (0/90/180/270, clockwise).
- Pin positions are fixed per symbol in `SYMBOLS`: NMOS drain on top, PMOS source on top, gate on the left. `pin_position()` and `bbox()` apply mirror and rotation.
- MOS bulk pin (B) is optional, since textbook figures usually omit it.
- `check_netlist`, `check_structure` and `check_layout` return a list of problems in plain English (`[]` = OK).

**Files**
- [../agents/ir.py](../agents/ir.py): the dataclasses, symbol geometry, JSON save/load, consistency checks
- [../agents/examples.py](../agents/examples.py): 5-transistor OTA written by hand (same circuit as AMSchem Fig. 2)
- [../fixtures/five_t_ota/](../tests/fixtures/five_t_ota/): its three JSON files
- [../tests/test_ir.py](../tests/test_ir.py): 7 tests (round trip, checks, pin geometry), all passing

**Rerun**
```
python tests/test_ir.py
python scripts/make_fixtures.py
```

---

## B. Getting schematic pictures

**Problem:** the gallery download (`gallery-download/`) holds only JSON project files, no pictures.

**Finding:** the Analog Canvas site renders every circuit to SVG on request. The URL pattern, found in the site's frontend code, is:
```
https://analog-canvas.tokenzhang.com/api/gallery/{id}/preview.svg?v={previewRevision}&render=formula-label-v5
```
`id` and `previewRevision` are in `gallery-download/index.json`. There is no PNG or WebP endpoint (404).

**So we do not render gallery circuits ourselves.** We download the SVG, which shows exactly what is stored in the gallery, and convert it to a PNG on a white background for the vision model. (Step F found that the dataset redraws were drawn by an AI agent; the human drawing is the source figure.)
- Code: `fetch_picture()` in [../scripts/select_validation_set.py](../scripts/datasets/select_validation_set.py)
- Libraries: `resvg-py` (`pip install resvg-py`) for SVG to PNG, Pillow (installed with matplotlib) for the white background

**Still needed later:** a renderer for *our own* layouts (the agents' output). That will be Yaohui's Schemdraw step, or a stand-in renderer in plan step 4.

---

## C. 100-circuit validation set (`validation100`)

**Gallery facts:** 8,211 circuits, all drawn with the site's `razavi-textbook-v1` drawing style. That is a style name, not the book of origin. Sources: AnalogGenie, AnalogRetriever, Image2Net, AMS-Net and CircuitThink (all "redrawn"), plus community uploads.

**Selection rules**
- Human-made: not flagged `aiGenerated`, author not an AI model (Claude / GPT / Gemini)
- AMS-Net left out: it overlaps AMSchem-Bench (AMSnet 2.0), so it stays clean for a later comparison
- One sheet (no hierarchy), netlist extractable (`netlistable`)
- Only primitive devices: MOS, BJT, R, C, L, diode, sources (no op-amp boxes, logic gates, switches)
- At least 2 MOS transistors; duplicates (same name + same parts) removed
- Difficulty tiers by device count, as in AMSchem-Bench: easy ≤ 9, medium 10–19, hard 20–40
- Within each tier: round-robin over circuit families, least-used source first, then human-curated entries

**Result:** 2,488 eligible, 100 picked.
- Tiers: 34 easy, 33 medium, 33 hard
- Families, about 3 per tier each: op-amp/OTA, bandgap, LDO, comparator, oscillator, RF, switched-capacitor, filter, bias/mirror, basic amplifier, other
- Sources: community 25, AnalogGenie 23, Image2Net 23, AnalogRetriever 16, CircuitThink 13
- 21 carry a human curation mark (`fixedBy`)
- Re-running with seed 7 reproduces the same 100 (verified)

**Files in [validation100/](validation100/):** `index.json`, `index.csv`, `svg/`, `png/`, `browse.html`, and `original/` (step E)

**Rerun**
```
python scripts/select_validation_set.py              # existing pictures are skipped
```

**Caveats**
- **Corrected in F:** the 75 redrawn circuits were drawn by an AI agent, not by people. The 25 community circuits have no original netlist. 16 use AnalogRetriever's LLM-made netlists. Only 5 of the 100 meet the new rule.
- Family labels are keyword guesses from tags (for example, a charge pump was labelled "filter"). They are used only to spread the selection.

---

## D. Razavi textbook reference set (`razavi27`)

**What:** every eligible gallery circuit whose name or description cites Razavi, under the same filters as `validation100`. These are textbook figures and end-of-chapter problems, the reference for Level 2 conventions.

**Result: 27 circuits** (not 28). One Razavi circuit, "differential pair with diode-connected load", is marked not netlistable by the gallery, so the filters drop it. My earlier count of 28 forgot that filter.
- Overlap with `validation100`: 0
- All community uploads, so there is no source dataset to fetch originals from (step E)
- Tiers: 22 easy, 5 medium, 0 hard
- Content: 20 are "razavi problems 6.x" (Chapter 6, frequency response), usually CS / cascode stages with their parasitic capacitors drawn in. The rest are figures 2.53(a), 5.49 and 6.29(a), problem 8.9, a feedback circuit and an offset-cancelling sense amplifier.
- **Limitation:** small and skewed toward single-stage circuits. Good for device-level and block-level conventions (R1–R4, R6), weak for stage-level ones (R5, R7, R8).
- **Superseded by F:** none of the 27 has an original netlist. Also, AnalogGenie *does* record the book: its #1–444 are Razavi's CMOS book, with page numbers. So F builds `razavi_cmos96` from the real textbook figures.

**Files in [razavi27/](razavi27/):** `index.json`, `index.csv`, `svg/`, `png/`, `browse.html`

**Rerun**
```
python scripts/select_validation_set.py --razavi
```

---

## E. Original source netlists and figures

**What:** for every redrawn circuit, download the source dataset's own netlist and figure, pinned to fixed revisions. Each circuit gets `original/<id>/` with `netlist.*`, `figure.*` and `source.json`, plus `ports.txt` (AnalogGenie), `record.json` (CircuitThink) or `boxes.json` (Image2Net).

| Gallery id | Source | Netlist | Figure | License |
|---|---|---|---|---|
| `ag-N` | AnalogGenie (GitHub) | `Dataset/N/N.cir` | `BookN.png` (textbook figure) | MIT |
| `ar-N` | AnalogRetriever (HuggingFace) | `spice/spiceN.txt` | `images/imgN.jpg` | masala-chai-derived |
| `ct-NNN` | CircuitThink (GitHub) | `circuit_data.json` entry, custom format | `image/NNN.png` | Apache-2.0 |
| `i2n-N` | Image2Net (GitHub) | **none published** | `device_identification/N.png` | Apache-2.0 |
| others | community uploads | none | none | |

**Result for `validation100`** (75 redrawn circuits). "Core devices" means MOS, BJT, R, C, L and diodes, compared between the source netlist and the gallery drawing.

| Source | Circuits | Source netlist | Source figure | Core devices match |
|---|---|---|---|---|
| AnalogGenie | 23 | 23 | 23 | 20 |
| CircuitThink | 13 | 13 | 13 | 13 |
| AnalogRetriever | 16 | 16 | 16 | 5 |
| Image2Net | 23 | 0 | 23 | (no netlist) |
| community | 25 | 0 | 0 | |

**What the mismatches mean** (checked by eye against the source figures):
- **AnalogRetriever:** its source netlists are often wrong. ar-1697's figure has 2 NMOS + 3 capacitors; its netlist has an NMOS + a PMOS and no capacitors. The dataset README says its netlists are LLM-generated or LLM-repaired. The gallery redraw matches the figure.
- **AnalogGenie:** modelling conventions. In ag-190 the book figure has a current source I_REF, and the AnalogGenie netlist writes it as a resistor from VDD. The gallery redraw matches the figure.
- Independent sources (bias / stimulus) often differ between source and redraw, so they are reported separately and not counted as a mismatch.

**Conclusion (revised in F):**
- The earlier recommendation ("ground truth from the gallery JSON") is withdrawn. The gallery drawing is an AI redraw.
- The ground truth is now the source netlist, restricted to sources whose netlists are human-made and to circuits the site check confirms.
- "Image2Net publishes no netlists" was wrong: its `validation/golden/` set has 122 verified netlists.

**Files in [validation100/original/](validation100/original/):** per-circuit folders, `summary.json`, `summary.csv`, and `compare.html`. Open `compare.html` in a browser to see the gallery redraw next to the source figure, plus the source netlist, for every circuit.

**Rerun**
```
python scripts/fetch_originals.py data/validation100 data/razavi27     # files already on disk are reused
```

---

## F. Provenance audit and the human-made datasets

**Request:** use only human-generated data with the original netlist and genuine images, after checking every available source of information (READMEs, papers, site docs).

**What was checked** (full evidence in [SOURCES.md](../datasets/SOURCES.md)):
- **The gallery:**
  - every metadata field;
  - the site's public code and docs (`cascode-ai/analog-canvas`);
  - its per-circuit check of redraw vs dataset netlist (`/api/gallery/sources/<key>/comparisons`).
- **Each source dataset:** README, dataset card, data notes and paper.
  - AnalogGenie: `data_categorization.md`, paper.
  - Image2Net: README, validation README, paper.
  - CircuitThink: README; the paper is behind a bot wall.
  - AnalogRetriever: card and paper; also Masala-CHAI's paper.
  - AMS-Net: paper and site.

**Main findings**
1. **Gallery redraws are drawn by an AI agent** (`pnpm draw:batch` running `claude -p`), checked against the dataset netlist. So no gallery redraw is a human drawing. The human drawings are the source figures.
2. **Qualifying sources:**
   - **AnalogGenie:** textbook/paper screenshots; schematics "manually drawn in an industry-standard circuit design tool"; page number and Cadence screenshot per circuit.
   - **Image2Net:** only its manually verified validation set.
3. **Left out:**
   - AnalogRetriever: GPT-made netlists.
   - CircuitThink: netlist origin undocumented.
   - AMS-Net: held out; partly algorithmic.
   - Community: no originals.
4. **Wrong source netlists are common** even in good datasets: the site check finds 206 of 1,029 AnalogGenie netlists wrong. So a circuit must also have the site verdict `match`: an agent's reading of the figure and the human netlist agree.

**Datasets built** (both disjoint from each other):

| Dataset | Circuits | Tiers (easy / medium / hard) | Sources |
|---|---|---|---|
| [verified100/](verified100/) | 100 | 43 / 43 / 14 | AnalogGenie 92 (Allen-Holberg 25, Razavi RF 17, Johns-Martin 15, Gray-Meyer 14, Camenzind 2, papers 19); Image2Net 8 |
| [razavi_cmos96/](../datasets/razavi_cmos96/) | 96 | 83 / 13 / 0 | every qualifying figure of Razavi, *Design of Analog CMOS Integrated Circuits* 2nd ed. (AnalogGenie #1–444), with page numbers |

- 241 circuits qualify in total. Hard circuits are scarce: all 14 qualifying ones are in `verified100`. The tiers are therefore not balanced 34/33/33.
- **Every one of the 196 circuits has:**
  - the original netlist;
  - the original figure (it opens as an image; size and sha256 are recorded);
  - site verdict `match`;
  - our own device-count check agreeing.
- AnalogGenie circuits also have `page.txt` and `cadence.png`.
- Spot-checked by eye: ag-986 is Allen & Holberg Fig. 6.5-16; i2n-2097 is a bandgap figure from a paper.

**Files**
- In each dataset folder:
  - `index.json` and `index.csv`, now with `book`, `page`, `site_verdict`, `source_netlist`, `source_figure`;
  - `svg/` and `png/` (gallery AI redraw);
  - `original/<id>/`;
  - `browse.html` (source figure next to the redraw);
  - `original/compare.html`.
- Shared cache in `data/sources/`: site verdicts, and the Image2Net figure-to-golden map.
- Code:
  - [../scripts/select_verified_set.py](../scripts/datasets/select_verified_set.py): new;
  - [../scripts/fetch_originals.py](../scripts/datasets/fetch_originals.py): extended with the site check, AnalogGenie page/Cadence files, Image2Net golden netlists and the figure check.

**Rerun**
```
python scripts/select_verified_set.py            # data/verified100 (seed 7); since step H: data/verified93
python scripts/select_verified_set.py --razavi   # data/razavi_cmos96
```

**Open issue for plan step 2**
- The human layouts exist only as raster figures. The gallery redraws have coordinates but are AI layouts, and they rearrange the figure.
- So "human drawings should score high" can't be tested with the code checks directly.
- Options:
  1. Score the source figures with the vision model.
  2. Annotate device boxes and orientations on the source figures. Image2Net already has boxes.
  3. Treat the redraws as a baseline, not as the human reference.

**Old sets:** `validation100` and `razavi27` are no longer used. Their folders are no longer in `data/` (gone before step G).

**Note (step H):** `verified100` is now `verified93`. 7 Image2Net circuits were left out as not fully SPICE-compatible.

---

## G. SPICE netlists

**Request:** the netlists must be in SPICE format.

**Starting point:** neither source publishes SPICE.
- AnalogGenie `.cir` files are Cadence/Spectre syntax: `M0 (D G S B) pmos4`.
- Image2Net golden files are JSON.
- Both use the same pin orders. These come from the authors' own code: AnalogGenie `SPICE2GRAPH_full.py`, and Image2Net `validation/utils_ged.py`, which writes its JSON back as `NAME (nets) type` lines.
- So the conversion is a pure syntax change.

**What a file looks like** (`spice/<id>.sp`, plain ASCII):
```
* ag-9: AnalogGenie #9 - Common-source stage with PMOS current-source load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 58
* Original netlist (AnalogGenie, made by people): original/ag-9/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/<rev>/Dataset/9/9.cir
* ... (pin-order note)
.subckt ag_9 VDD VSS VIN1 VOUT1 VB1
M0 VOUT1 VB1 VDD VDD pmos4
M1 VOUT1 VIN1 VSS VSS nmos4
.ends ag_9
.end
```

**Conversion rules**

| Item | Rule |
|---|---|
| Ports | From AnalogGenie `PortN.txt` → `.subckt` pin list. Image2Net has no port list, so its files are flat (no `.subckt`). |
| MOS | `M D G S B nmos4/pmos4`. (First version: 91 Image2Net transistors with no body pin were written with bulk = source. Step H removed those circuits instead, and `to_spice.py` now refuses such netlists.) |
| BJT | `Q C B E model`. AnalogGenie's substrate is always `0`, which is also SPICE's default for a 3-node Q, so it is not written. Same meaning, and readers that only know 3-node Q (e.g. PySpice) read it correctly. |
| Diode | `D anode cathode diode` |
| R, C, L | `R n1 n2`, no values (the sources have none) |
| Current source | `I n+ n-`; current flows n+ → source → n- (Image2Net `In` → `Out`) |
| Names | AnalogGenie names kept (M0, Q1, …). Image2Net devices have no names: M0, M1, …, R0, … in file order. |
| Net names | Kept, except that Spectre escapes are removed (`Vout\+` → `Vout+`, one circuit). Checked: no characters SPICE can't take, and no two names that differ only in case (SPICE ignores case). |

**Checks** (all 196 passed at the time; repeated on the final 189 in step H)
1. Each file is read back and compared device by device, pin by pin, with the original: 196/196 identical, ports included.
2. Independent parser: PySpice 1.5 parses every file. The result equals the original read the way each dataset's authors read it: 196/196. Run in a throwaway virtual environment, so nothing was installed in the project's Python.
3. `tests/test_spice.py`: the rules above on small examples, plus the dataset read-back (3 tests). `tests/test_ir.py`: 7 pass.
4. Both sets rebuilt from scratch with `select_verified_set.py`: same circuits in the same order.

**Also fixed while doing this**
- `ag-1046` had no `page.txt`: its repo file is `Pagenumber.txt`, without the number. It holds the paper: Babayan-Mashhadi & Lotfi, TVLSI 2014. `fetch_originals.py` now tries that name too.
- `ag-734`: the repo also has `Book_simplified_734.png`, a block-diagram version of the same figure. Our `figure.png` is the transistor-level one, which matches the netlist (checked by eye). No change needed.

**Not done**
- The files are structural: no values and no `.model` cards, so a simulator will not run them as they are. Placeholder values could be added if a tool needs them, clearly marked.
- ngspice was not tried in this step; it was run in step H.

**Files**
- [../scripts/to_spice.py](../scripts/datasets/to_spice.py): new.
- [../tests/test_spice.py](../tests/test_spice.py): new.
- `select_verified_set.py` now writes `spice/` and an `index` column `spice`, and links each SPICE file in `browse.html`.

**Rerun:** `python scripts/to_spice.py` (all datasets; also runs inside `select_verified_set.py`).

---

## H. Keep only fully SPICE-compatible samples

**Request:** keep the samples that are fully compatible with SPICE.

**What "fully compatible" means here** (code: `to_spice.incompatibilities`)
- Every device is a SPICE primitive (M, Q, D, R, C, L, I, V).
- Every pin SPICE needs is given by the source. Nothing is filled in.
- Net and device names work as they are: no characters SPICE can't take, and no names that differ only in case.
- And ngspice itself accepts the file (check 3 below).

**Result:** 7 circuits were not fully compatible, and all are Image2Net: their golden netlists give MOS transistors with 3 pins, without the body. In step G the body was filled in as tied to the source; that is a guess, so these circuits are now left out.

| Left out | Tier | MOS without body (of all MOS) |
|---|---|---|
| i2n-1887 | easy | 2 of 2 |
| i2n-2064 | easy | 7 of 7 |
| i2n-1861 | medium | 10 of 10 |
| i2n-774 | medium | 12 of 12 |
| i2n-1750 | medium | 14 of 14 |
| i2n-1869 | hard | 23 of 23 |
| i2n-2097 | hard | 23 of 23 |
| total | | 91 |

Everything else passes:
- every AnalogGenie circuit, which always gives the body pin;
- i2n-1889, which gives every body pin.

The AnalogGenie BJT substrate (`0`) is still not written. That is exactly SPICE's own default, so nothing is guessed.

**Datasets now**

| Dataset | Circuits | Tiers (easy / medium / hard) | Sources |
|---|---|---|---|
| [verified93/](../datasets/verified93/) (was `verified100`) | 93 | 41 / 40 / 12 | AnalogGenie 92, Image2Net 1 (i2n-1889) |
| [razavi_cmos96/](../datasets/razavi_cmos96/) | 96 | 83 / 13 / 0 | unchanged: all pass |

- **The kept circuits are the same as before**, minus the 7. The selection was not redone: a fresh selection from the filtered pool would have swapped 2 more circuits (ag-586, ag-991) for new ones.
- **The folder is named by the count,** like `razavi_cmos96`. `index.json` records `selected_n: 100` and `left_out_not_spice_compatible` with the reason for each circuit.
- **No top-up.** 45 compatible, non-Razavi circuits remain unused in the pool, so `verified93` could be topped up to 100 if wanted.
- **Hard tier:** 12 hard circuits remain, which is every qualifying one.

**Checks** (all on the final 189 circuits)
1. **Read-back:** each `.sp` file reads back identical to its original: 189/189.
2. **PySpice:** parses each file to the same devices and nodes as the original, read the way the dataset's authors read it: 189/189.
3. **ngspice 34**, the shared library, installed only in a throwaway virtual environment:
   - Each file is loaded, with test-only R/C/L/I values and `.model` cards added to an in-memory copy, never to the files.
   - ngspice's own expanded listing is then compared with the file: same devices, same nodes, no errors or warnings. 189/189.
   - Negative control: 3 deliberately broken files (3-pin MOS, unknown model, resistor missing a node) were all caught, and a good one passed.
4. **Tests:** `tests/test_spice.py` has 4 tests. A netlist missing a body pin is refused, and every dataset circuit has a SPICE file that reads back equal to its original. `tests/test_ir.py`: 7 pass.
5. **Rebuild:** a dry run and a full rebuild both give exactly the old list minus the 7, in the same order.

**Changes**
- `to_spice.py` no longer fills anything in. A netlist that isn't fully compatible gets no file, only the reasons.
- `select_verified_set.py`:
  - after selection, it drops the circuits that aren't fully compatible;
  - it names the folder by the count kept;
  - it caches the original netlists it checks in `data/sources/netlists/`.
- `data/verified100/` was renamed to `data/verified93/`, and the 7 circuits' files were removed (gallery pictures, originals, SPICE). A rerun downloads them again if ever needed.
- `validation100/` and `razavi27/` were already gone from `data/` when this step started; they were not deleted here.

**Rerun**
```
python scripts/select_verified_set.py            # data/verified93 (selects 100 with seed 7, keeps 93)
python scripts/select_verified_set.py --razavi   # data/razavi_cmos96
```

---

## I. SPICE reader and gallery adapter

**Goal:** load both sides of every dataset circuit into our own format. That means our SPICE netlist (from the human original) and the gallery drawing. Then check that they are the same circuit.

**What was built**

| File | What it does |
|---|---|
| [../agents/spice.py](../agents/spice.py) | `read_spice(path)` → `Netlist`. Handles `.subckt`, continuation lines, comments, and the M/Q/D/R/C/L/V/I/X elements. Unsupported elements raise an error rather than being dropped. As in SPICE, the first line is the title. Supply and ground nets are recognised by name. |
| [../agents/eval/gallery_adapter.py](../agents/eval/gallery_adapter.py) | `load_gallery(entry)` → `Netlist`, `Layout` and a geometry report. |
| [../agents/eval/netlist_match.py](../agents/eval/netlist_match.py) | `same_circuit(a, b)`: graph isomorphism with the site's rules. |
| [../scripts/check_gallery_adapter.py](../scripts/check_gallery_adapter.py) | Runs the check on every dataset and writes `data/<set>/gallery_check.csv`. |

**How the gallery stores connections** (rules taken from the site's own code, `cascode-ai/analog-canvas` @ 5ac8f45, not guessed)
- **Pieces of a net:** a net is saved as one anchor pin. Its other members are found by following:
  - every wire, from its start to its final endpoint (bend points are drawing only);
  - every `unrouted` link: connected but not drawn, e.g. the hidden body pin of a 3-pin MOS symbol;
  - every `contacts` group: pins that touch directly.
- **Joining pieces by name:** separate pieces are one net when they share a label or marker name in the same scope, or a circuit-pin name. A circuit pin counts as a local name unless it stands on a supply marker. Names are compared trimmed and lower-case.
  - The first version keyed circuit-pin names separately from labels, so a "CLK" port and a "CLK" label stayed apart. That was the cause of 27 early mismatches.
- **Unbound body pins:** a MOS body with no binding goes to the drawing's default body net, else to VDD for PMOS and ground for NMOS.
- **Pin names:** R/C/L pins `1`/`2` → P/N. Current-source pins `+`/`−` → P/N; the gallery prints `I + −`, which is SPICE's n+ n−.

**Geometry: our symbols changed to match the gallery's**
- The gallery's built-in (Razavi-style) symbols differ slightly from ours:
  - the MOS drain and source sit 1 grid unit right of the centre;
  - a BJT base is 3 units out;
  - an inductor is 6 units long;
  - a diode lies horizontally.
- `agents/ir.py` now uses exactly the gallery's pin positions, so gallery layouts carry over with no rounding. The textbook orientation (NMOS drain up, PMOS source up, gate left) was already the same. Three expected values in `tests/test_ir.py` changed accordingly.
- **Orientation:** the gallery applies rotation first and then the mirror; ours mirrors first. The adapter converts: gallery (rotation θ, mirror) = ours (−θ, same mirror), and "both" = a 180° turn.
  - A test checks this against the gallery's own formula for every rotation, mirror and pin.

**Results** (all 189 circuits; per-circuit detail in `gallery_check.csv`)

| Check | Result |
|---|---|
| Gallery drawing = SPICE netlist, by the site's rules (names ignored, drain/source interchangeable, MOS body left out, ground and supply names shared) | **189/189** |
| The same, also comparing the MOS body | 180/189. The 9 others are body-to-source ties in the original that the AI redraw draws as the default rail (e.g. ag-84 M3/M4). This is a redraw choice, and the reason the site leaves the body out. |
| Touching pins land on the same point (checks orientation and pin positions) | 565/565 |
| Wire segments horizontal or vertical | 5,934 of 6,018. The other 84 are the X-shaped crossover wires the gallery draws for cross-coupled pairs. |
| `check_netlist` / `check_layout` on the gallery output | Only flags those 84 diagonal segments (27 circuits) |

**Can the comparison fail?** (negative controls)
- Moving one pin to another net in each SPICE netlist: 189/189 caught.
- Different circuits with identical device counts: 123/129 pairs told apart. The 6 others really are the same topology; their original netlists match each other too. Examples: the same PTAT reference in Gray-Meyer (ag-858) and Razavi (ag-376); Razavi's ag-52/54/63, which differ only in which node is called the output (ports are not compared).

**Found in the data:** ag-601's AnalogGenie port file names VLOGICA1/VLOGICB1, but its devices use LOGICA1/LOGICB1, a typo in the human original. Our SPICE file keeps it as it is. It does not affect the comparison.

**Limits of the layout part**
- Placements, orientations, wires (with bend points), ports and labels are converted.
- A port's side (left/right) is a simple guess from its position.
- Ground and supply markers become `NetLabel`s, since our format has no power-symbol type.
- Net labels use the position the site stores for them.
- Rails are left empty: the gallery draws supply symbols, not rail lines.

**Tests:** [../tests/test_gallery_adapter.py](../tests/test_gallery_adapter.py) has 4 tests: the reader, the comparison rules, orientation against the gallery's formula, and all 189 circuits. `test_ir.py` (7) and `test_spice.py` (4) pass.

**Rerun:** `python scripts/check_gallery_adapter.py`

---

## J. Rubric review

**Question:** is the rubric exhaustive? No. It was missing basic legibility, compactness and several textbook conventions. It was reviewed against every source available, and the resulting rubric v0.2 (R1–R15, with sources per rule) is in [../DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) step 2.

**Sources read**

| Source | What it gave |
|---|---|
| Razavi, *Design of Analog CMOS Integrated Circuits* 2nd ed. (text, 801 pages, searched) | Explicit drawing rules; see quotes below |
| 9 Razavi figures from `razavi_cmos96`, looked at one by one | Conventions he follows without stating them; see below |
| Analog Canvas `docs/agent/circuit-style-knowledge.md` (the guide its AI drawer follows) and `docs/specs/razavi-visual-contract.md` | Structure conventions; compactness targets measured, it says, on human-drawn gallery circuits; junction-dot rule |
| AMSchem (paper in the project folder) | Drawing principles: functional grouping, signal direction, symmetry, port placement and distribution, labelling, separate signal/bias/feedback paths, exposure of feedback connections, treatment of global nets, branch ordering. 18 building-block guides. Readability metrics (crossings, bends, relative placement, orientation, overlap). Human 5-point rating on five aspects |
| EESchematic | Hand-scored "aesthetics": symmetry, alignment, clarity. Per-block placement guidelines |
| Schemato | No explicit rules: learns style from human LTspice drawings and scores similarity to a reference. Supports our point that reference-free scoring is missing |
| Team proposal | Level 1 metrics (crossings, wires through symbols, overlaps, label overlaps, wire length, bends, area) belong to the gate. Level 2 = ISSCC/JSSC and Razavi conventions |

**What Razavi says** (book page = PDF page − 19)
- p. 9, Sec. 2.1.3: "The source of the PMOS device is positioned on top as a visual aid because it has a higher potential than its gate."
- p. 9: "Since in most circuits the bulk terminals of NMOS and PMOS devices are tied to ground and VDD, respectively, we usually omit these connections in drawing."
- p. 9: he prefers symbols with an arrow on the source over switch symbols "because the visual distinction between S and D proves helpful in understanding the operation of circuits".
- p. 34, Sec. 2.4.3: "In our circuit diagrams, we usually draw the PMOS devices with their source terminals on top … because the former are at a more positive voltage." Also: unless stated otherwise, NMOS bulk goes to the most negative supply and PMOS bulk to the most positive.
- Redrawing to reveal a familiar block: p. 128 (Gilbert cell "for simplicity"), p. 277 ("Redrawing the circuit … we recognize that this topology is identical to the CS stage"), p. 623 (LC oscillator redrawn twice).

**What Razavi's figures show** (ag-344, 329, 364, 84, 381, 251, 383, 142, 405)
- **Rails:** VDD is a thick bar across the top, labelled at its right end. Ground is a separate symbol under each branch, all at about the same height; there is no ground rail.
- **Rows and columns:** each current branch is one vertical column. Corresponding devices of parallel branches share a row. PMOS rows sit above NMOS rows (ag-344, ag-364, ag-381).
- **Differential circuits** are mirror images about one vertical axis, with the tail source centred below. Inputs sit on the outer sides, and outputs are on both sides or between the branches (ag-364, ag-84). Cascaded stages run left to right (ag-142, ag-405).
- **Mirrors:** the diode-connected reference has a short closure wire, and a shared gate line joins a row of devices (ag-344).
- **Ports:** signal inputs and outputs end in open circles; bias inputs end in filled dots at the outer end of their gate line (all figures).
- **Auxiliary circuits** sit in their own column on one side: bias on the left in ag-344, start-up on the right in ag-383.
- **Feedback** runs as a separate wire outside the forward path, e.g. below it (ag-251, ag-405). Repeated stages are identical and evenly spaced (ag-405).
- **Wires:** a dot at each T-join; crossings carry no dot.
- **Key internal nodes are named** (X, Y, P).

**Changes to the rubric** (v0.1 → v0.2)
- **Refined:**
  - R1: VDD bar plus ground symbols under each branch, instead of a ground rail.
  - R2: adds PMOS above NMOS in a branch.
  - R3: differential circuits put inputs and outputs on both sides; v0.1 required outputs on the right.
  - R4: adds the tail source on the axis and current-mirror layout.
  - R6: any series branch, not only cascodes.
  - R7: either side, not "usually left".
  - R8: code can check part of it.
  - R9: adds naming of important internal nodes.
  - R10: adds recognisable building blocks.
- **New:**
  - R11 row alignment;
  - R12 wiring conventions;
  - R13 compactness;
  - R14 port styles;
  - R15 body connections drawn only when not to the rail.
- **Moved out of the rubric:**
  - clutter (crossings, overlaps, wires through symbols, label overlaps), which goes to the Level 1 non-regression gate, as the proposal assigns;
  - closeness to the original figure, which becomes an evaluation measure for the AMSchem comparison;
  - arrow-on-source symbols, which is a rendering requirement.
- **Needs two new layout fields** before it can be checked: the port style (open or filled) for R14, and the MOS symbol variant (3- or 4-terminal) for R15. The gallery has both (`port` vs `port-filled`, `textbook-3terminal`), so the adapter can fill them.

---

## K. Rubric code checks

**Built**

| File | What it does |
|---|---|
| [../agents/rubric/checks.py](../agents/rubric/checks.py) | One function per convention: `check(netlist, layout, structure)` → a 0–1 score (fraction of items passed, or "does not apply") plus the devices that break it, with the reason. `score_all` gives the weighted mean. |
| [../agents/rubric/rubric.yaml](../agents/rubric/rubric.yaml) | The 15 criteria: scope, checker type, weight (all 1.0 for now), implemented or pending |
| [../agents/rubric/structure_lite.py](../agents/rubric/structure_lite.py) | **Stand-in** for Qian's structure analysis, filling our `Structure` format so it can be swapped later. It finds net roles by name, differential pairs (with a tail), tails, current mirrors, symmetric pairs above a pair, stages (gate-driven from the inputs), and pass switches. |
| [../agents/eval/perturb.py](../agents/eval/perturb.py) | Broken copies, one per rule: flip a MOS, swap supply and ground, mirror the drawing, turn a pair device around, swap stages, shift a branch or row device, add a four-way join, spread the drawing. Also two controls: move or mirror the whole drawing. Only positions and orientations change. Also for plan step 6. |
| [../scripts/run_rubric.py](../scripts/run_rubric.py) | Scores all 189 gallery layouts (`data/<set>/rubric_scores.csv`) and runs the validation (`data/rubric_summary.json`) |

**Scores on the 189 gallery layouts** (AI redraws, so a baseline, not the human figures)

| Rule | Applies to | Mean | Perfect |
|---|---|---|---|
| R1 supply top / ground bottom | 189 | 0.98 | 177 |
| R2 orientation, higher potential higher | 184 | 0.99 | 178 |
| R3 signal flow | 154 | 0.99 | 147 |
| R4 symmetry | 50 | 0.86 | 28 |
| R5 stages | 41 | 0.87 | 26 |
| R6 branch columns | 156 | 0.95 | 138 |
| R11 rows | 103 | 0.97 | 88 |
| R12 wiring | 189 | 0.99 | 130 |
| R13 compactness | 189 | 0.90 | 17 |
| Overall | 189 | 0.96 (min 0.77) | |

R13 is rarely perfect because the redraws sit at the guide's minimum area use (36%), not its 45% aim.

**Validation**
- **Broken copies,** only on circuits that satisfy the rule fully: the broken copy scores lower in **every case for all nine rules**. The exception is R3 under mirroring, where 32 circuits are unchanged. Those are exactly the circuits whose only ports are mirrored differential pairs, which stay mirrored: correct, not a miss.
- **Controls:** moving the whole drawing changes no score on any circuit. Mirroring it changes no symmetric score (R4, R6, R11).

**False alarms found by looking at the worst cases, and fixed** (each now has a test)

| Seen on | Problem | Fix |
|---|---|---|
| Our own 5-transistor OTA example | R6 = 0: since the symbol change in step I, a mirrored MOS's drain/source line moves the other way, so M1/M3 were no longer one column. A real defect in our example. | Example placements corrected (columns at x = 7, 13, axis 10); fixtures regenerated |
| ag-1015 and others (R1 perfect: 157 → 177 after the fix) | VSS rails flagged as supplies at the bottom: the gallery tags every rail label "vdd" | Ground names always win; the adapter now also converts power-labelled rails into our `Rail` (119 drawings draw VDD as a bar, Razavi-style) |
| Razavi ag-386, 388, 389, 394; RF mixer ag-496 | Clocked or LO-driven switches drawn horizontally failed R2/R6. Razavi draws them that way. | Pass switches (clock/LO gate, neither end on a rail) exempt |
| ag-698, ag-389 | A load capacitor counted as a branch link | Capacitors left out of R6 |
| ag-388, ag-263 | Switch + dummy, and two MOS on an output node, taken for differential pairs | A pair needs exactly one tail (not a capacitor) on an internal, non-port node |
| Razavi ag-364 | R4 wanted cascode pairs as mirror images. Razavi draws them with both gates toward the shared bias line. | Only the differential pair must be mirrored (gates outward) |
| ag-887 folded cascode; Razavi ag-329 | Branches centred beside the input pair, not on its axis: the recommended folded-cascode layout | A second axis allowed for the pairs hanging off the input pair |
| Razavi ag-14, ag-201 | "PMOS above NMOS" broke on a PMOS degenerating an NMOS source | Replaced by Razavi's own principle, higher potential drawn higher, read from which transistor ends meet |
| ag-1046 | Differential inputs judged against the whole drawing's centre, though the input stage sits beside the latch | Ports judged against the axis of the pair they connect to |
| ag-1133 | Devices sharing only a gate line taken as a row | A row needs the same gate and source net |
| ag-142 (Razavi) | "Equal input leads" failed where both inputs come from the left | Applied only when the inputs are on opposite sides |

**Remaining low scores look genuine.**
- ag-986: R5 flags it because the redraw stacks the two stages in two rows, unlike the textbook (Allen & Holberg Fig. 6.5-16, noticed in step F).
- ag-344: a four-way join at the output.
- Folded or latch circuits drawn off-axis.

**Limits**
- The structure analysis is a stand-in: name-based roles and simple pair and stage rules.
- R4's mirror closure wire and shared gate line, and R13's "repeated stages evenly spaced", are not checked yet.
- R1 judges a ground symbol against the nearest ground pin, not the wire it actually ends.

**Tests:** [../tests/test_rubric.py](../tests/test_rubric.py) has 6 tests: structure of the OTA, the hand-drawn OTA scoring well, every break lowering its rule, controls, the fixed false alarms, and the rubric file. All other tests pass (7 + 4 + 4).

**Rerun:** `python scripts/run_rubric.py`

---

## L. R14, R15 and the code parts of R7–R9

**Format** (`agents/ir.py`): two optional layout fields, so old files still load.
- `PortPlacement.style`: `open` or `filled`.
- `Placement.show_body`: whether a MOS body terminal is drawn.

The gallery adapter fills both:
- `port` → open and `port-filled` → filled;
- the body counts as drawn when a wire or a touching pin reaches it (13 of 1,256 transistors), not when it is only an "unrouted" link.

**Checks added** (`agents/rubric/checks.py`)

| Rule | What the code checks | Refined after looking at real figures |
|---|---|---|
| R14 port styles | Signal inputs, outputs and clocks as open circles; bias inputs as filled dots | – |
| R15 body connections | A body off the rail is drawn; a body on the rail is not | Razavi ag-22 draws both bodies dashed, the rail one for contrast. A rail body may therefore be shown when the circuit also has a body off the rail. |
| R7 auxiliary circuits (code part) | Devices with no current path to any signal stage all sit on one side of the signal path | Allen & Holberg Fig. P6.3-13 (ag-988) draws bias device M10 next to M11, the other half of its mirror. A mirror half of a signal-path device is not counted, because R4/R11 want mirror halves side by side. "Auxiliary" now means no current path (through transistors and passives) to a stage. Before, ag-220's second tail source behind a degeneration resistor was wrongly called auxiliary. |
| R9 important nodes named (code part) | Every node passing one stage's output to the next carries a name label | Tail nodes dropped: Razavi names P in ag-364 but not in ag-84, ag-142 or ag-329. X and Y are named in ag-142 and ag-364, and the redraws keep those names. |
| R8 feedback | **No code check.** | The first proxy (bridging elements drawn horizontally) is contradicted by Razavi ag-276, where the feedback divider is vertical and only the return wire runs along the bottom. Feedback is a routing pattern, so R8 stays with the vision model, as in the original plan. |

The stand-in structure analysis also changed:
- passives now join a stage through any pin, and through other passives;
- R5 judges stage positions by transistors only, since compensation capacitors sit between stages. This restored R5 to 27 perfect.

**Scores on the 189 gallery layouts**

| Rule | Applies to | Mean | Perfect |
|---|---|---|---|
| R7 | 5 | 0.80 | 4 |
| R9 | 39 | 0.48 | 18 |
| R14 | 172 | 0.79 | 103 |
| R15 | 189 | 0.997 | 188 |
| Overall (13 code checks) | 189 | 0.94 (min 0.73) | |

- **R14:** the redraws draw bias inputs as open circles in 158 of 214 cases, where Razavi uses filled dots. So R14 measures a real stylistic gap between the AI redraws and Razavi.
- **R9:** most redraws name few internal nodes.
- **R15:** the one imperfect circuit, ag-1072, hides a body tied to DCout, which is not a rail.

**Validation**
- Broken copies (move an auxiliary device into the signal path, remove a node's label, swap a port's style, show or hide one body) are caught on every circuit that satisfied the rule: R7 4/4, R9 18/18, R14 103/103, R15 188/188.
- The rules from step K are unchanged and still caught every time; R3 keeps its 32 by-design cases.
- Moving the drawing changes no score. Mirroring it changes none of R4, R6, R7, R9, R11, R14, R15.

**Tests:** `tests/test_rubric.py` now has 7 tests, the new one covering R7, R9, R14, R15 and their exceptions. `test_ir` (7), `test_spice` (4) and `test_gallery_adapter` (4) pass.

**Where step 2 stands**
- **Done:** 13 code checks (R1–R7, R9, R11–R15).
- **Moves to the vision model (step 5):** R8, R10, and the vision halves of R7 and R9.
- **Open:**
  - **Weights:** all 1.0. Calibrate them after the human study.
  - **Scoring the human figures:** the open issue from step F. The checks run on layouts, and the human drawings exist only as images.

---

## M. The edit language

**What it is:** the only way the agents may change a layout. An edit is a small typed record that a model sends as JSON, e.g. `{"op": "FLIP", "device": "M3", "direction": "vertical"}`.
- Edits name devices, nets and stages. Positions are only small grid offsets or derived from other devices.
- No edit can touch a wire or change which net a pin is on, so **connectivity cannot change by construction**.

**Built**

| File | What it does |
|---|---|
| [../agents/dsl/edits.py](../agents/dsl/edits.py) | The 14 operators as typed records; `parse_edit()` (strict: unknown operator, missing or unknown field, wrong type or value, out-of-range offset → rejected with a reason); `describe_ops()` gives one line per operator, for the model's prompt in step 5 |
| [../agents/dsl/apply.py](../agents/dsl/apply.py) | `apply(edits, netlist, layout, structure)` → new layout plus the rejected edits with reasons; `apply_one()`; optional all-or-nothing batches |
| [../agents/dsl/geometry.py](../agents/dsl/geometry.py) | Orientation algebra (screen flips and rotations on our rotate-after-mirror convention), drain/source line, gate side. Now shared with `perturb.py` instead of duplicated there. |
| [../agents/eval/oracle.py](../agents/eval/oracle.py) | For a broken copy, the edits (as model JSON) that undo the break. Also the upper bound for plan step 6. |
| [../scripts/check_dsl.py](../scripts/check_dsl.py) | Breaks and repairs every gallery layout |

**Operators**

| Operator | Effect | Rejected when |
|---|---|---|
| `MOVE(items, dx, dy)` | Shift devices, `port:`, `label:` or `rail:` items | unknown item; offset beyond ±60 |
| `ALIGN(devices, axis, ref)` | One row (same y) or one column (same drain/source line) | ref not among the devices |
| `MIRROR(a, b, gates)` | Mirror images about the pair's current axis, same row; gates outward/inward/as the left one | the structure does not mark a and b as a symmetric pair; different types; no structure given |
| `FLIP(device, direction)` / `ROTATE(device, degrees)` | Reflect or turn in place | – |
| `SWAP(a, b)` | Exchange position and orientation | different device types |
| `ORDER_STAGES(order, gap)` | Re-pack the stages left to right, each kept intact | order is not each stage once |
| `STACK(devices, pitch)` | One column, top to bottom | neighbours share no node (not in series) |
| `PLACE_BIAS(side, gap)` | Auxiliary devices, as a group, to one side | no auxiliary devices or no stages |
| `SPACE(devices, axis, pitch)` | Even spacing in current order | – |
| `LABELIZE(net)` | A label on each pin, the net's wires removed | supply or ground; fewer than two pins |
| `NAME(net)` | One name label | already named; unknown net |
| `SET_PORT_STYLE(net, style)` | Open circle or filled dot | no port on the net |
| `SHOW_BODY(device, show)` | Draw or hide a MOS body | not a MOS |

Rules that apply to every edit:
- An edit that changes nothing is rejected.
- An edit that would add a `check_layout` problem is rejected. Problems already there, such as a source drawing's diagonal crossover wires, are not held against it. The first version blamed style edits for those and rejected 45 valid repairs.
- A geometric edit drops all wires, because only the router writes wires and it must run again. Name labels sitting on a pin travel with their device.
- `NAME`, `SET_PORT_STYLE` and `SHOW_BODY` were added to the plan's ten operators because rubric v0.2 needs them (R9, R14, R15).

**Validation: can every rubric break be repaired?** For each of the 189 gallery layouts and each rule it satisfied, the layout was broken (`perturb.py`), the oracle's repair edits were sent as JSON through the parser, and the rule rescored.

| Rule | Broken | Repaired | Edits | Rejected |
|---|---|---|---|---|
| R1 | 177 | 177 | 348 | 0 |
| R2 | 178 | 178 | 178 | 0 |
| R4 | 28 | 28 | 28 | 0 |
| R5 | 27 | 27 | 27 | 0 |
| R6 | 138 | 138 | 138 | 0 |
| R7 | 4 | 4 | 4 | 0 |
| R9 | 18 | 18 | 18 | 0 |
| R11 | 88 | 88 | 88 | 0 |
| R14 | 103 | 103 | 103 | 0 |
| R15 | 188 | 188 | 188 | 0 |
| **Total** | **949** | **949** | **1,120** | **0** |

- Every netlist was untouched, and every repaired layout added no `check_layout` problem.
- **Not repairable by a local edit, by design:**
  - R3: the whole drawing mirrored;
  - R12: four-way joins are wiring, which belongs to the router;
  - R13: the whole drawing spread out.

  The vision critic or the router handles those.

**Tests:** [../tests/test_dsl.py](../tests/test_dsl.py) has 8 tests: the parser's rejections, every operator's effect and its rejections, labels following their device, wires dropped or kept, the netlist never touched, and partial vs all-or-nothing batches. All other tests pass: rubric 7, format 7, SPICE 4, converter 4.

**Rerun:** `python scripts/check_dsl.py`

---

## N. The agent loop with stand-ins

**Built** (`agents/loop/`)

| File | What it does |
|---|---|
| [../agents/loop/interfaces.py](../agents/loop/interfaces.py) | What the loop needs. `Env`: `route`, `metrics`, `verify`, `render`, the teammates' modules. `Critic` and `Refiner`, our agents. Plus `Critique`, a problem tied to netlist ids. Swapping in the real modules means implementing these. |
| [../agents/loop/mocks.py](../agents/loop/mocks.py) | `MockEnv`, stand-ins until the real modules exist. **Router:** per net, points carrying the net's name (labels, ports, rails) count as joined; the rest are joined by the shortest L-shaped wires, with the bend chosen to cross fewer parts and other nets. **Verify:** each net's pins joined by its own wires, labels, ports and rails. **Level 1 metrics:** wires touching other nets, crossings, wires through symbols, part overlaps, label clashes (hard); wire length, bends, area (soft). **Renderer:** matplotlib. |
| [../agents/loop/gate.py](../agents/loop/gate.py) | Accept a candidate only if, in order: connectivity holds; no hard Level 1 metric is above the starting layout's; soft ones are at most 10 % above; and the rubric improves |
| [../agents/loop/rule_agents.py](../agents/loop/rule_agents.py) | `RuleCritic` turns every code-check violation into a critique, most severe first. `RuleRefiner` gives candidate edit batches per critique, computed from the current layout only. This is also baseline B3 (code-only search). |
| [../agents/loop/loop.py](../agents/loop/loop.py) | `run()`: critic → grounding filter (drops critiques naming unknown devices or nets, contribution C2) → refiner → apply → route → verify → gate. Keeps the best layout. Stops on no critiques, 2 rounds without improvement, or 6 rounds. Every attempt is a JSONL line. |
| [../scripts/run_loop.py](../scripts/run_loop.py) | Break-and-recover on the gallery layouts → `data/loop_recovery.json` |

**The stand-ins work on real drawings:** all 189 gallery layouts, routed by the mock router, pass the mock verify.
- First run: 187/189. Two drawings have two VDD rails, which the router rightly treats as one supply, but the verifier did not.

**How the repair works: no AI model yet.** Three pieces of ordinary code:
1. **Critic = the rubric checks themselves.** They list every violation with the parts involved.
2. **Refiner = a hand-written table of repair rules,** one per rubric rule. For example: transistor upside down → try FLIP or ROTATE; pair's gates inward → MIRROR with gates outward; device off its row → ALIGN to its partner's row; bias port open → SET_PORT_STYLE filled.
3. **Gate:** each candidate edit is re-routed, verified and rescored, and kept only if the score rises and nothing else got worse.

The "score" is the rubric's overall score: the mean of the 13 code checks.

Example (ag-84):
- original 0.997; one transistor flipped on purpose, so the broken copy scores 0.979;
- critic: "R2: NMOS not drawn upright with source down";
- refiner: FLIP M1 vertical;
- gate: 0.979 → 0.994, accepted; nothing else to fix, stop.

0.994 rather than 0.997 because the loop redraws the wires with the stand-in router, and R12/R13 look at wires.

**What this does and does not show.**
- **The test is partly circular:** the critic is the same code that computes the score, and the drawings were broken in exactly the ways those checks detect.
- **It shows** that the edit language and the gate can fix whatever the checks detect, without breaking connectivity.
- **It does not show** that the drawings look better to people. That needs the model-based critic (step 5), which can see what the code cannot, and the human study and vision judge (step 7).
- **This loop is the code-only baseline B3** that the full system must beat.

**Results: break and recover**, starting from each broken copy, never shown the original.

| Rule | Broken | Repaired by the loop | Oracle (upper bound) |
|---|---|---|---|
| R1 supply/ground | 177 | 171 | 177 |
| R2 orientation | 178 | 170 | 178 |
| R4 symmetry | 28 | 26 | 28 |
| R5 stages | 27 | 18 | 27 |
| R6 branch columns | 138 | 127 | 138 |
| R7 auxiliary side | 4 | 4 | 4 |
| R9 named nodes | 18 | 18 | 18 |
| R11 rows | 88 | 76 | 88 |
| R14 port styles | 103 | 103 | 103 |
| R15 bodies | 188 | 186 | 188 |
| **Total** | **949** | **899 (95 %)** | **949** |

- **Connectivity and Level 1:** connectivity held in **949/949**, and no hard Level 1 metric got worse than the start in **949/949**.
- **Overall score:** 631 runs ended at or above the original drawing's overall score. The loop also fixes things the original got wrong, such as bias port styles.
- **Cost:** 2,019 accepted edits from 8,804 attempts, 58 s for all 949 cases.
- **Every miss is a Level 1 rejection.** The repair would route worse than the broken start, with more bends, wire contacts, crossings or wires through symbols. That is the trade-off the gate exists to enforce (C3). The real router will move these numbers.

**Fixed while getting there**
- **R1 needs two fixes at once.** A swapped pair of rails cannot be fixed one at a time: moving VDD up alone lands its label on the ground label still up there. The refiner now also proposes all supply and ground fixes in one batch. R1 went from 11/25 to 24/25 in the sample. This is why candidates are batches; a model refiner will need the same.
- **R5:** first try moving the out-of-order stage back beside its neighbour; re-packing all stages comes second. Re-packing disturbs other conventions.
- **The gate now compares Level 1 with the starting layout** (the Level 1 output this stage receives), as the plan says, not with the latest layout. The latter makes acceptance depend on the order of edits.

**Tests:** [../tests/test_loop.py](../tests/test_loop.py) has 6 tests:
- every gallery layout routes and verifies;
- verify catches a cut net; each metric counts what it should;
- the gate's order (connectivity, then Level 1, then Level 2, with the 10 % soft tolerance);
- the grounding filter drops a hallucinated device;
- the loop repairs four broken copies with Level 1 never worse and a complete JSONL log;
- a good layout stays good, and rendering works.

All other suites pass: edit language 8, rubric 7, format 7, SPICE 4, converter 4.

**Rerun:** `python scripts/run_loop.py` (all cases) or `--per-rule 25` (quick).

---

## O. Symmetry and grouping are correctness, not looks

**Decision (Alessio, 2026-11-29):** the symmetry and grouping of matched structures are part of the schematic's correctness.
- **Symmetry:** a differential pair or mirror drawn as mirror images says those devices are matched (offset, CMRR). Razavi's half-circuit analysis relies on the symmetric drawing (book p. 113).
- **Grouping:** a stage drawn together says which devices form it.
- A drawing that scatters a matched pair misrepresents the design even with every wire right. The proposal agrees: it lists the "symmetry-preservation score for matched structures" under Level 1.

**The gap this closed.** In step N, symmetry (R4) and grouping (R5) were just terms in the averaged rubric score, so an edit could break a matched pair and still be accepted if it gained enough elsewhere.

**Change.** The gate (`agents/loop/gate.py`) now checks, in order:
1. connectivity;
2. **symmetry (R4 pairs mirrored, R11 matched devices on one row) and grouping (R5 stages, R7 auxiliary circuitry): none may get worse than in the current layout**;
3. Level 1 not worse than the starting layout;
4. rubric score up.

Improving symmetry or grouping still counts in the score.

**Effect on the break-and-recover run (949 cases)**
- 898 repaired (was 899). Connectivity and Level 1 still held in all 949.
- **507 candidate edits** were rejected for breaking symmetry (R11 311, R4 114) or grouping (R5 76, R7 6). Example: in ag-1015 the R6 repair `STACK` would pull a matched device off its row, so the loop now uses an alignment that keeps the row.
- Most of the 507 would have failed anyway (lower overall score) and are now rejected for the right reason. Accepted edits fell from 2,019 to 2,012: those few were cases where the old gate let a gain elsewhere pay for broken symmetry or grouping.

**Plan updated:** research framing, C3, the step 4 gate, a note under the rubric table, and a line for Yaohui: his symmetry-preservation score and my R4/R11 mean the same thing, so the team should agree on one implementation.

**Tests:** `test_gate_order` covers breaking R4 or R5 being rejected even when the score rises, improving them being accepted, and connectivity still coming first. All loop tests pass.

---

## P. Symmetry and grouping as structural correctness (SYM, GRP)

**Goal (Alessio, 2026-11-30):** symmetry and grouping should be part of the correctness of the schematic, not only "never worse" on four rubric scores. Plan:
1. split R4, R5, R7 and R11 into a correctness core and a style part;
2. check the core against the human figures;
3. decide how strict the verdict is.

**Correction to my earlier message:** the 189 drawings the rubric scores are the gallery redraws, which an AI agent drew (step F), not the human figures. So the calibration compares each redraw that fails the core with its human source figure (`data/<set>/original/<id>/figure.*`), by eye.

### The core checks (`agents/rubric/structural.py`)

- **SYM (symmetry of matched structures):**
  - each matched pair on one row;
  - the half circuits not crossed (each pair's first-half device on the side of the differential pair's first-half device);
  - the differential pair drawn as mirror images.
- **GRP (grouping):** each stage occupies its own region (the box around its transistors). No transistor of another stage, and no bias transistor, sits inside it. Fully differential circuits drawn outward from the middle use one region per half.
- **Style parts, still in the rubric score:**
  - R4: gates outward, tail centred, pairs on the shared axis;
  - R5: stages left to right and side by side;
  - R7: bias on one side;
  - R11: now only devices on one bias line (same gate and source) share a row. The matched pairs moved to SYM, so they are not counted twice.

### Calibration against the human figures

On the 189 redraws: SYM applies to 50 and fails 10; GRP applies to 113 and fails 5. That is 14 circuits (ag-986 and ag-1041 fail both). **In all 14, the human figure does the same thing.** Not one redraw broke a symmetry or grouping that the human figure had.

| Cause | Circuits (human figure) |
|---|---|
| The textbook staggers a matched pair over two rows and/or draws both gates on one side (to avoid crossings) | ag-1028, ag-1039, ag-1031 (Allen & Holberg), ag-1041 (self-biased amp) |
| The textbook crosses the half circuits: cross-coupled pairs with crossed drains, a folded cascode whose M1 feeds the far branch | ag-573, ag-1051, ag-1098, ag-1039 latch, ag-986 |
| The stand-in recogniser calls something a matched pair that is not one | ag-650 (Schmitt trigger, R1 = 20k vs R2 = 10k), ag-1038 (sampling switches M7/M8, stacked) |
| The stand-in's stages differ from the textbook's grouping | ag-983 (a resistor breaks the chain, so M3/MC3 land in stage 2), ag-927 (the CMFB circuit shifts the axis, so the halves of stage 2 are not split), ag-1041 (the textbook's preamp box includes M5/M6), ag-1080 (the source draws three separate panels) |
| The textbook itself interleaves | ag-986 (gain-boosting amplifiers drawn between the main branches) |

**Decision (Alessio, 2026-11-30): "never worse", not pass/fail.** A pass/fail verdict would call textbook figures incorrect.
- Correctness = the wiring is right, and the SYM and GRP fault counts may never grow.
- The fault counts are reported as correctness measures next to connectivity.

### Gate and loop

- **`gate.py`, constraints in order:**
  1. connectivity;
  2. SYM and GRP faults each not more than in the current layout;
  3. Level 1 not worse than the start.
- **Improvement, correctness first:** fewer SYM/GRP faults (accepted even if the style score drops), else a higher rubric score. This replaces step O's rule-score constraint on R4/R11/R5/R7, which also froze habits that textbooks break.
- **`loop.py`:** computes the faults for each candidate, logs them, and returns `faults` / `start_faults`.
- **`rule_agents.py`:**
  - The critic lists SYM/GRP faults before any rubric critique.
  - The refiner proposes, for SYM: `ALIGN` row, `SWAP` (crossed halves), `MIRROR`/`FLIP` (not mirrored). For GRP: `MOVE` out of the region, `PLACE_BIAS`, `ORDER_STAGES`.

### Validation

- **Breaks:** SYM `break_matched_row` (one device of a matched pair 3 units up) is caught in 40/40 cases. GRP `device_into_stage` (a transistor of another stage or of the bias circuitry moved into a stage's region) is caught in 23/23.
- **Controls:** moving and mirroring the whole drawing changed nothing.
- **Edit language (oracle):** 992/992 repaired, none rejected (SYM 40, GRP 23).
- **Break-and-recover (rule-based agents, mock Env):**

| Rule | Broken | Repaired by the loop |
|---|---|---|
| SYM | 40 | 34 |
| GRP | 23 | 17 |
| R11 (now bias-line rows only) | 68 | 54 |
| Other rubric rules | 861 | 823, the same as step N |
| **Total** | **992** | **928 (94 %)** |

- Connectivity, Level 1 and the SYM/GRP fault counts held in all 992 runs.
- **Misses:** the 12 SYM/GRP misses are all candidates rejected by Level 1 (mostly wires touching another net's pin) or by the other structural check.
- **Rejections:** 1,487 candidate edits were rejected for adding a fault, most of them the loop's own one-device GRP moves and R11 row alignments. 135 edits were accepted because they removed a fault.

**Tests:** new `tests/test_structural.py` (5): no faults on the example OTA; each SYM fault caught; a device inside another stage caught; mirroring the drawing changes nothing; the Allen & Holberg stagger is reported. `test_loop` covers the new gate order and a SYM break-and-recover case. All test files pass.

**Still open:** the stand-in's mistakes (unequal "matched" pairs, switch pairs, stages split across a resistor) belong to Qian's structure analysis. When it arrives, SYM and GRP read it unchanged.

---

## Q. Model layer, part 1: Claude wrapper, critique format, vision critic

**Provider:** Alessio's Claude subscription through Claude Code's non-interactive mode (`claude -p`), no API key (decided 2026-11-30).

### What was built

| File | What it does |
|---|---|
| [../agents/llm/claude_cli.py](../agents/llm/claude_cli.py) | `ClaudeCLI.ask(prompt, schema, system, images)` → JSON checked against the schema. Every answer is cached in `runs/llm_cache/<hash>.json` (hash of model, effort, prompt, schema, system prompt and picture bytes). Each live call is logged in `runs/llm_usage.jsonl`. `offline=True` reads only the cache. Finds `claude.exe` in the VS Code extension (or `CLAUDE_BIN`). |
| [../agents/critic/prompts/critic_system.md](../agents/critic/prompts/critic_system.md) | The critic's system prompt. It must check every numbered code finding against the picture (confirm, or reject with a reason), then add problems only a picture shows. SYM and GRP are presented as correctness (severity high). |
| [../agents/critic/vision_critic.py](../agents/critic/vision_critic.py) | `VisionCritic`, a drop-in for `RuleCritic` (same `critique()` interface). Builds the prompt: the netlist, the stand-in's structure (marked "can be wrong"), the conventions, and the code findings numbered. `CRITIQUE_SCHEMA`: critiques `{rule, targets, message, severity, source, code_ref}` plus `rejected_code_findings`. A confirmed finding keeps the code check's wording, so the refiner can act on it. SYM and GRP sort first. |
| [../scripts/check_vision_critic.py](../scripts/check_vision_critic.py) | Runs the critic on 5 gallery pictures (the site's PNGs, not re-rendered) → `data/vision_critic_check.json` |

**Keeping each call clean:**
- Each call runs in an empty temporary folder outside the project.
- Our system prompt replaces Claude Code's.
- Only the Read tool is available (to open the picture); no MCP servers, no skills, no saved session.
- A leak test asked the model to list everything it had been given. No project notes, memory, CLAUDE.md or connectors reached it. Claude Code attaches only the account email and basic environment details (normal for the user's own login; the test answer containing the email was deleted).

### Results on 5 pictures (Opus 5.5, effort medium)

| Circuit | Code findings | Confirmed | Rejected | Picture-only critiques |
|---|---|---|---|---|
| ag-142 | 2 | 0 | 2 (R13) | 3 (R12 unequal input leads, R3) |
| ag-364 | 7 | 5 | 2 (R13) | 3 (R4, R14) |
| ag-1028 | 13 | 10 | 3 (R4 tail, R13) | 1 (R12 crossings) |
| ag-650 | 4 | 0 | 4 | 1 (R9) |
| ag-983 | 21 | 4 | 17 (GRP, R5, R13) | 3 (GRP bias cell, R7, R12) |
| **Total** | **47** | **19** | **28** | **11** |

**The checks behind "done when":**
- Every answer was schema-valid, every code finding was answered, and every name was a real netlist name.
- 5 live calls took 119 s in total and 11k output tokens. Claude Code's cost estimate is $0.41, which comes out of the subscription's usage, not billed.
- The second run came entirely from the cache: 0.8 s, no calls.

### What the critic found

- **It catches the stand-in's misreadings, with correct reasons:**
  - ag-650: "M1/M2 is not a true differential pair: one input, M2's gate is driven by N1, R1 and R2 differ (20kΩ vs 10kΩ)";
  - ag-983: "M3/MC3 are the first stage's cascode load, not a second stage" (all 14 GRP/R5 findings from that misreading rejected).
- **It found a bug in my R4 check:** "for a PMOS tail, sitting above the pair is correct" (ag-1028, M8 over M6/M7). R4 wants every tail below its pair, which is wrong for PMOS (and PNP) pairs. To fix.
- **It rejects R13 (compactness) everywhere:** 11 of 11 findings. The thresholds may be too strict, or the critic too lenient. To settle in the human study.
- **It contradicts a known textbook habit:** on ag-364 it calls the cascode pairs with both gates on the left an R4 problem, though Razavi draws them that way. The prompt gives only rule names, not the exceptions we validated. Next: give it the full rule definitions from the plan's table.
- **It flags a textbook choice as a grouping problem:** on ag-983 the bias cell MB1–MB5 sits in the middle of the first stage, which is high severity under GRP. The Allen & Holberg figure does the same.

**Tests:** new `tests/test_llm.py` (5, offline, never call Claude): cache hit and offline miss, binary override, prompt contents, schema and mapping, critic with a stub model. All other test files still pass.

**Not done yet in step 5:** the language-model refiner, the pairwise judge (R10), and the critic inside the loop (it plugs in as `VisionCritic(render=default_render(env))`).

---

## R. Model layer, part 2: your own Claude sign-in, sharper critic, model refiner, the loop with model agents

### Sign in with your own Claude account (Alessio, 2026-11-30)

`python scripts/claude_account.py status | login | logout | setup-token [--profile NAME]` ([../agents/llm/account.py](../agents/llm/account.py)):
- **Uses Claude Code's own sign-in.** It hands off to `claude auth ...`, so the browser sign-in works for Pro, Max, Team and Enterprise plans. Our code never sees or stores a password or token.
- **`--profile NAME`** keeps a separate sign-in in `~/.nsv-claude/profiles/NAME`, in the home folder, never in the project. This lets a teammate use their own account on a shared machine. Scripts pick the profile from `NSV_CLAUDE_PROFILE`.
- **`setup-token`** is for a machine without a browser: it prints a long-lived token to set there as `CLAUDE_CODE_OAUTH_TOKEN`.
- **Before the first live call, the wrapper checks the sign-in.**
  - Not signed in: it stops with "run `python scripts/claude_account.py login`".
  - Signed in with an API-billing login: it refuses unless `auth="api_key"`.
  - Account mode removes `ANTHROPIC_API_KEY` / `ANTHROPIC_AUTH_TOKEN` from the call, so a stray key can never switch the run to API billing (tested with a fake key).
- **Each person uses their own account.** Anthropic does not allow passing a claude.ai sign-in on to others.
- **Calls now run in Claude Code's `--safe-mode`:** no CLAUDE.md, memory, skills, hooks or MCP servers; the sign-in still works. A live test confirmed the model saw no project context. The usage log records the sign-in method and plan, never the email.

### Sharper critic

- **Fixed: the R4 PMOS-tail bug the critic found.** The tail now sits on its rail side: below an NMOS/NPN pair, above a PMOS/PNP pair.
  - On the 189 redraws, R4's mean rose from 0.860 to 0.946 and its perfect count from 28 to 42. That false alarm hit 14 circuits.
  - Every break is still caught (42/42).
  - The oracle needed the exact inverse for one newly testable case (ag-640: flip the mirrored device back, rather than MIRROR).
- **Full rule definitions, with the validated textbook exceptions, are now in `rubric.yaml`** (`definition:` per rule) and in `structural.DEFINITIONS` for SYM/GRP. Both prompts read them:
  - same-side cascode gates;
  - PMOS tails above;
  - the folded-cascode second axis;
  - staggered pairs are still SYM but flagged as a textbook choice;
  - no "crossed halves" for cross-coupled pairs;
  - switches and unequal values are not matched pairs.
- **Rerun on the same 5 pictures** (first run kept as `data/vision_critic_check_v1.json`):
  - ag-364: it no longer calls Razavi's same-side cascode gates a flaw.
  - ag-142: it drops "unequal input leads", which apply only when the inputs are mirrored.
  - ag-983: the bias cell in the middle of the first stage becomes an R7 (low) note instead of GRP (high).
  - Picture-only critiques fell from 11 to 5. All answers were valid, with no unknown names.

### The stand-in renderer draws textbook symbols

In the loop, the critic looks at our picture of the agent's own layout. The stand-in drew boxes, which cannot show whether a transistor is upside down. [../agents/loop/symbols.py](../agents/loop/symbols.py) now draws:
- MOS with gate plate, channel and source arrow (out for NMOS, into the channel for PMOS), and the body when drawn;
- BJTs, resistors (zigzag), capacitors (two plates), inductors, diodes and sources;
- dots at wire joins and none at crossings.

Each symbol goes through the same mirror/rotation as its pins. Yaohui's renderer replaces it later. Gallery circuits still use only the site's pictures.

### Model refiner

[../agents/refiner/llm_refiner.py](../agents/refiner/llm_refiner.py), a drop-in for `RuleRefiner`.
- **Input:** one critique, the netlist and structure, every part's position with absolute pin coordinates, ports, labels and rails, the rule definitions, the operator list, and how the gate decides.
- **Output:** up to 3 candidate edit batches. The JSON schema of an edit is generated from the edit language (`edits.edit_schema()`), and every edit still goes through the strict `parse_edit`. A candidate with an invalid edit is dropped and recorded.
- **No picture:** coordinates are what an edit needs.
- **MIRROR's description now says exactly what it does:** the right device is redrawn as the mirror of the left one, whose orientation is copied, not fixed. A first test showed the model misreading it; the gate would have rejected that candidate anyway.

### The loop with model agents (`scripts/check_model_loop.py`)

Settings: vision critic on our renderer's picture, model refiner, rubric gate; 3 rounds, patience 1, 3 candidates, at most 3 critiques per pass.

| Case | Break | Repaired | The fix | Accepted edits | Attempts | Model calls | Time |
|---|---|---|---|---|---|---|---|
| ag-84 | R2: M1 upside down | yes (0.89 → 1.00) | `FLIP M1 vertical` | 1 | 5 | 6 live, 4 cached | 79 s |
| ag-364 | SYM: M2 off its row | yes (SYM faults 1 → 0) | `MOVE M2 dy 3` (exact inverse), plus labels X, Y and filled bias ports | 5 | 18 | 15 live, 4 cached | 294 s |
| ag-383 | R11: M3 off the bias row | yes (0.50 → 1.00) | `ALIGN M4, M3 row`, plus `STACK Ra, Rb, M6` | 2 | 18 | 10 live, 4 cached | 116 s |

- In all three: connectivity held, Level 1 got no worse, the SYM/GRP fault counts never grew, and the model produced no invalid edits.
- **Replay** (`--offline`): the same three results in 2 s, with every answer from the cache and 0 calls.
- **The main limitation:** 32 of the 43 rejected attempts were critiques only a picture can see: crossings (R12), the overall textbook look (R10), labels (R7, R9). The gate measures improvement with the code rubric, which cannot see those, so it rejected their fixes as "no gain". The pairwise judge (next step) gives the gate a picture-based signal for them.

**Usage so far:** 42 live calls in total (both critic runs, the refiner test and the loop run), 12 minutes of model time. Claude Code's estimate is $2.68, which comes out of the subscription's usage, not billed.

**Tests:** `tests/test_llm.py` now has 8 tests, all offline:
- API keys stripped and profiles;
- a clear error when not signed in;
- the refiner parses valid edits and drops invalid ones;
- the earlier cache, prompt and critic tests.

All test files pass. Rule-based baseline after the R4 fix: 939/1006 repaired; the oracle repairs 1006/1006.

---

## S. Model layer, part 3: the pairwise judge, its known-answer check, and a gate option

### Why a pairwise judge, when the task has no target picture (Alessio, 2026-11-30)

The judge needs no reference picture. It gets two drawings of the same netlist and says which one follows the textbook conventions better, like a teacher comparing two students' drawings without an answer key. It has three uses:
1. **In the loop:** the current layout against a candidate edit. This is the picture signal the gate was missing (step R: 32 of 43 rejections were fixes only a picture can see).
2. **Evaluation (step 6):** our final drawing against a baseline's, for the same netlist; the win rate across circuits.
3. **Checking the judge itself:** a layout against a copy broken on purpose. The unbroken one should win; we know the answer because we made the break.

Both pictures of a pair must come from the same renderer, or the judge could pick by drawing style. So for check 3, our renderer draws the gallery layout and its broken copy. Alessio approved this as an exception to standing rule 2: they are test drawings in `runs/judge_pairs/`, and the datasets keep the site's pictures.

### The judge

[../agents/judge/pairwise.py](../agents/judge/pairwise.py), with its instructions in [../agents/judge/prompts/judge_system.md](../agents/judge/prompts/judge_system.md).
- **Input:** two pictures (`picture1.png`, `picture2.png`), the netlist and structure, and the same rule definitions as the critic. It never sees the critique, or which picture is the current layout and which the candidate.
- **Output:** up to 6 differences that matter, each with its rule and the better picture; then the winner (picture1, picture2 or no_difference), a confidence and a one-line reason. The differences come first in the schema, so the decision follows from them.
- **Both orders:** every comparison is asked twice, with the pictures swapped. A side wins with two votes, or with one vote and a tie. Votes for different sides make a tie. `strong` means both orders chose the same side.
- **Priorities in the prompt:** a drawing that misrepresents the circuit (SYM, GRP, R2, R1) loses whatever else is better. The order of the pictures means nothing. Don't invent differences.

### Known-answer check (`scripts/check_judge.py`)

**The pairs:** for each break in `perturb.py`, two dataset circuits (random order, fixed seed, each circuit used once: 28 circuits, 2 to 30 devices). R12 is left out because the stand-in router redraws every wire, so an added stub does not survive routing. In each pair, the original passes the rule's check and the broken copy fails it; both route with every connection made. Plus 4 controls: the same picture twice.

| Result | Count |
|---|---|
| Original wins | **28 / 28** (broken 0, tie 0) |
| Original wins in both orders | 27 / 28 |
| Both orders agree | 27 / 28 |
| The judge names the broken rule among the differences | 26 / 28 |
| Same picture twice: "no difference" in both orders | 4 / 4 |
| Answers choosing picture1 / picture2 / no difference | 28 / 27 / 1 (no position habit) |

**The two weaker cases:**
- **ag-1053 (R4, differential pair turned around):** the judge won in both orders, but called the problem SYM, not R4. Both rules say "the differential pair is drawn as mirror images", so it found the right problem under the other name.
- **ag-38 (R13, everything twice as far apart):** one order picked the original (low confidence), the other answered no difference. Our renderer draws every picture at the same size, so a spread-out drawing only shows as smaller symbols. That is a limit of the stand-in renderer, not of R13.

**What this does and does not show:**
- **It shows** the judge sees each kind of break, prefers the correct drawing, has no habit of picking a position, and does not invent differences between identical pictures.
- **It does not show** that it ranks two plausible drawings the way people do. Each pair differs by one deliberate break, which makes it the easy case. Agreement with people is plan step 7 (contribution C4).
- **Two per rule** is enough to see that every kind of break is visible. It is not enough for per-rule accuracy; the cache makes a larger run cheap to extend (`--per-rule`).

**Replay** (`--offline`): the same answers in 4 s, with every answer from the cache and 0 calls. **Usage:** 60 live calls, 10.5 minutes of model time; Claude Code's estimate is $2.40, which comes out of the subscription's usage. That makes 102 live calls so far ($5.08 estimated in total).

**Review page:** [judge_check.html](judge_check.html) shows every pair, original beside broken copy, with the judge's answer in both orders; the two weaker cases come first, with their answers open. It is one self-contained file (pictures embedded, 1.2 MB), rebuilt from the saved results with `python scripts/make_judge_page.py` (no model calls).

### The gate option (off by default)

`run(..., judge=PairwiseJudge(render=env.render))` adds a sixth step to the gate ([../agents/loop/gate.py](../agents/loop/gate.py)): a candidate with no rubric gain, but none lost, is accepted when the judge prefers it over the current layout in both orders.
- Every earlier constraint still binds: connectivity, SYM/GRP never worse, Level 1 not worse than the start.
- The judge is asked only after a candidate has passed all of them and the rubric did not rise, so its two calls are spent only where they decide something.
- A rubric drop is never paid for by the judge.
- Each attempt's log line records the judge's votes and reasons.

Without a judge, the loop behaves exactly as before.

**Tests:** `tests/test_judge.py`, 7 tests, all offline:
- votes and both orders, a stub that always picks picture1 gives a tie;
- the gate asks the judge last and only when needed;
- the loop accepts a change only the judge sees and logs it;
- the known-answer pairs are real breaks;
- the summary counts.

All test files pass.

---

## T. The critic on its own: what it can see in one picture (contribution C4)

Step S tested the judge, which compares two pictures. This step tests the critic, which has the harder job: one picture, no reference to compare with. Until now it always got the code checks' findings too, which already name most problems.

`python scripts/check_critic_alone.py` ([../agents/eval/critic_calibration.py](../agents/eval/critic_calibration.py)) uses the judge's 28 pairs. The critic sees one picture at a time, the broken copy or the original, with the netlist and structure but **no code findings**; the prompt says so (`VisionCritic(code_findings=False)`).

**Counted by rule number:**

| | Count |
|---|---|
| A critique with the broken rule, on the broken copy | 25 / 28 |
| The same rule also raised on the original | 8 / 28 |
| Raised on the broken copy only | 17 / 28 |
| Critiques per picture: broken / original | 7.2 / 5.7 |
| Names not in the netlist | 0 |

Rule numbers undercount it, so the critiques were also read by eye ([critic_check_review.json](critic_check_review.json)):
- **Described the actual break: 24 / 28**, under one rule name or another.
  - ag-1053: a turned-around differential-pair device reported under SYM, not R4.
  - ag-344: a bias transistor moved into the output stage reported under GRP, not R7.
  - ag-1008: a moved device reported under SYM and R6, not GRP.
- **Partly: 2.**
  - ag-1170: it saw that M10 is out of its row but called it "drawn sideways".
  - ag-381: it saw the drawn body line only as an unclear "stray wire".
- **Missed: 2, both R13** (spread out). It made the same complaint on both pictures. As with the judge, our renderer draws every picture at the same size, so spreading only shrinks the symbols.
- **The 8 "also on the original":**
  - 6 are a different problem under the same rule number, real flaws of the stand-in drawings:
    - R1: ground drawn as "0" text, with no ground symbol;
    - R7: bias nets without labels;
    - R9: a label far from its node, or a dangling labelled stub.
  - The other 2 are R13, the same complaint on both pictures.

**What this says:**
- **On its own, the critic sees** placement and orientation breaks well:
  - upside-down devices (R2);
  - flow direction (R3);
  - stage order (R5);
  - columns (R6);
  - port style (R14);
  - symmetry and grouping.
- **Its rule numbers are loose.** It often files a real problem under a neighbouring rule: SYM for R4, GRP for R7, R2 for R11. In the loop this matters little: the refiner gets the message and the targets, and the gate measures the result. For counting per rule (C4), match by what the critique says, not only by its rule number.
- **It also critiques the originals,** about 6 critiques per picture. Many are real flaws of the stand-in router and renderer: wires that touch, the "0" ground text, labels far from their nodes. So in the loop it has plenty to say even about a good layout, and the gate must filter it (step U).
- **As in step S, the test is easy.** Each broken copy has one deliberate break. And two pairs per rule are too few for accuracy per rule.

**Usage:** 56 live calls, 22.5 minutes of model time, estimated $3.52 of the subscription's usage. Replay with `--offline`.

---

## U. The loop with the judge in the gate

`python scripts/check_model_loop.py --judge`: the same three cases and settings as step R (3 rounds, patience 1, 3 candidates, at most 3 critiques per pass), with the judge as step 6 of the gate. Report: [model_loop_judge_check.json](model_loop_judge_check.json). Logs: `runs/model_loop_judge/`.

| Case | Break | Repaired | Rubric, start → end (step R) | Accepted attempts: structure / rubric / judge | Judge asked, said no | Attempts | Live calls |
|---|---|---|---|---|---|---|---|
| ag-84 | R2 | yes | 0.977 → 0.993 (0.993) | 0 / 1 / 0 | 0, 0 | 5 | 0 (all cached) |
| ag-364 | SYM | yes | 0.940 → 0.980 (0.961) | 1 / 7 / 1 | 7, 6 | 26 | 27 |
| ag-383 | R11 | yes | 0.884 → 0.996 (0.997) | 0 / 1 / 2 | 3, 1 | 5 | 12 |

- **In all three:** connectivity held, Level 1 got no worse than the start, the SYM/GRP faults never grew, and the rubric never went down.
- **Rejections:** in step R, 32 of 41 attempts were rejected as "no gain".
  - With the judge, 15 of 36 were.
  - For 7 of those 15, the judge was asked and said no.
  - For the other 8, the rubric went down, so the judge was not asked.
- **The judge accepted 3 of the 10 edits it was asked about.** Each was checked by eye, before and after ([model_loop_judge.html](model_loop_judge.html); verdicts in [model_loop_judge_review.json](model_loop_judge_review.json)):

| Case, attempt | Edit | By eye |
|---|---|---|
| ag-383 #5 | `MOVE label:X dx -1` | **Better.** The X junction now sits under Rb, so Ra, Rb, X and M6 form one straight column (R6). R6's code check looks only at device positions, so it could not see this. |
| ag-364 #14 | `ALIGN M10, M12 column`, `MOVE port:Vout2 dx -4` | **Better, small.** M10's output wire no longer detours to the sheet edge. |
| ag-383 #2 | `NAME N2`, `NAME N4`, `NAME N1` | **No better (a judgment call).** The right nodes, but generic netlist names, and N1 sits on M4's drain wire. |

- **It is not a rubber stamp.** It turned down 7 of 10, 4 of them with both votes against. Two refusals checked by eye were both right:
  - ag-364 #8: stacking the cascode columns piled the labels up and bent the input leads;
  - ag-383 #4: four floating "X" labels replaced a short wire.
  
  Both were exactly what the critic had asked for. So the worry that the model favours its own suggestions did not show here.
- **Different paths, different ends.**
  - ag-364 ended higher on the rubric than in step R (0.980 vs 0.961). After the judge's edit, the recomputed critiques led to more rubric fixes: three more bias ports drawn filled (R14).
  - ag-383 ended slightly lower (0.9955 vs 0.9974). Step R straightened the start-up branch with `STACK Ra, Rb, M6`, which the rubric counts. Here the label move straightened it first, and the loop then stopped.
- **A refiner weakness:** 5 attempts in ag-364 proposed `NAME X` although X already had a name. The edit language refused them, but each cost a refiner call.
- **This is a small sample:** 3 cases and 3 judge acceptances. It shows the mechanism works and its first decisions look sound. It does not measure how often the judge is right; that is the human study (plan step 7).

**Usage:** 39 live calls (20 of them the judge's), estimated $1.87. Replay with `--offline`. **In total so far:** 197 live calls, 53.5 minutes of model time, estimated $10.47 of the subscription's usage.

**Pages and tools added in T and U:**
- [model_loop_judge.html](model_loop_judge.html), rebuilt by `scripts/make_loop_judge_page.py`. The layouts are rebuilt by replaying the logged edits, checked against the logged final score.
- `agents/eval/pages.py`: the style shared by both review pages.
- `tests/test_judge.py`: 8 tests, now including the critic-alone mode and its scoring. All test files pass.

---

## V. Names placed by code, clear of the drawing

**Why (Alessio, 2026-12-01):** labels were often on or too near the wiring. The basic drawing rules belong to the deterministic part. The agents orchestrate: they decide what to improve and when to stop, and a further check is welcome as a safety net.

**What was wrong**
- **Fixed spots:** the stand-in renderer wrote every name at a fixed spot beside its point, without looking at what was drawn there.
  - net names: above-right;
  - port names: above;
  - device names: beside the symbol;
  - rail names: at the rail's right end.
- **Text size varied with the circuit.** The text was fixed in points while the picture was always 8 × 6 inches. So its size relative to the symbols ranged from 0.25 to 1.86 grid units (median 0.62; a MOS symbol is 4). Big circuits had the biggest text.
- **The gate could not see it.** The only check counted a name sitting exactly on another net's pin.
- **The agents worked around it.** In the model loop, the refiner spent calls nudging labels.

**Built**

| File | What it does |
|---|---|
| [../agents/loop/text_place.py](../agents/loop/text_place.py) | Where each name goes (details below the table) |
| [../agents/loop/mocks.py](../agents/loop/mocks.py) | `MockEnv()` draws the text in the planned boxes, adds the hard metric `text_clashes`, and keeps the old drawing as `text="fixed"` (details below) |
| [../scripts/check_text_clearance.py](../scripts/pipeline/check_text_clearance.py) | Before and after on all 189 layouts, both measured on the drawn text (matplotlib's own text boxes), with the same spacing → [text_clearance.json](text_clearance.json) |
| [../scripts/make_text_page.py](../scripts/make_text_page.py) | Review page [text_clearance.html](text_clearance.html): the 8 worst drawings before and after, and the 5 still touching something |

**How `text_place.py` places a name**
- **Candidate spots** around its point, most conventional first:
  - net names: above-right, as before;
  - port names: on the outer side;
  - device names: away from the gate, as before.
- **Choice:** the first spot that keeps 0.15 grid units from every wire, rail, symbol box and dot, and 0.5 from the names placed before it. Closer than 0.5, two names such as "M31 M32" read as one. If no spot is clear, the one touching the fewest things.
- **Size:** 0.7 grid units in every circuit.
- **What is left:** `text_clashes` lists the names still touching something.
- **What stays with the layout:** which nets get a name, and at which point. Only the side is chosen here.

**How `mocks.py` changed**
- **Picture size follows the drawing:** 0.16 inch per grid unit, long side 4 to 13 inches. That is at most 1,560 px, about the largest picture the model takes without shrinking it.
- **The gate counts what is left:** `text_clashes` is a new hard Level 1 metric. The gate refuses an edit that leaves more names touching something than at the start.
- **The old drawing stays available:** `MockEnv(text="fixed")` draws exactly as before, byte for byte, with no `text_clashes` count.

**Results** (189 layouts, each routed by the stand-in router; 17 s, no model calls)

| | Before | After |
|---|---|---|
| Names touching something (of 3,356) | 1,352 | **7** |
| ... on a wire, dot or another name (not just inside a symbol's box) | 856 | 3 |
| Drawings with any | 189 (152 with one on a wire, dot or name) | 5 |
| Text size in grid units | 0.25–1.86 | 0.7 |

- **The 7 left** are in ag-1077, ag-442, ag-482, ag-575 and ag-980. They have no clear spot beside their point:
  - in ag-442, a ground name "0" is squeezed between a BJT's base lead and its neighbour;
  - in ag-575, C2's name is half a unit from a "0".

  Moving the point is a layout decision, so the gate now just stops edits from adding more.
- **The drawing matches the plan:**
  - every drawn text lies inside its planned box, at most 0.04 grid units over;
  - the metric counts the same names as the measurement, in every drawing.
- **Old pictures are reproduced exactly:**
  - `MockEnv(text="fixed")` redrew all 56 known-answer pictures byte for byte.
  - All four earlier model runs replay with `--offline --text fixed`, with identical results and 0 model calls: the model loop with and without the judge, the judge's known-answer check, and the critic alone.
  - The two review pages (`judge_check.html`, `model_loop_judge.html`) use the old drawing, so they keep showing what the model saw.
- **New runs keep apart from old ones.** With the new default, the model scripts write to their own paths, so the earlier pictures and reports are never overwritten:
  - `runs/judge_pairs_placed/`;
  - `data/judge_check_placed.json`, `data/critic_check_placed.json`;
  - `runs/model_loop_placed/`, and so on.

  Each report records its `text` setting.

**Effect on the code-only repair** (rule-based critic and refiner, all 1,006 broken copies): **935 repaired**, against 939 without the text check.
- **The 4 lost:** ag-1071, ag-926 and ag-980 for R5 (stage order), and ag-1071 for GRP.
  - In each, the repairing edit would have left one more name touching something, and the gate refused it.
  - Example: in ag-1071 GRP, the gate refused `ALIGN M12, M10 column` (text clashes 0 → 1). Without the check, that edit fixed all three grouping faults.
- **This is the trade-off of a hard metric,** the same as with crossings or wires through symbols.
  - A real renderer has more freedom to place text, so it should lose fewer.
  - The alternative is to make `text_clashes` a soft metric, with a 10 % tolerance.
  - **Decision (Alessio, 2026-12-01): keep it hard (strict).**
- **Nothing else changed:** connectivity, Level 1 and symmetry/grouping still held in all 1,006.
- **Time:** 154 s, up from about 60 s, because the text placement runs on every attempt.

**Tests:** `tests/test_text.py` has 6 tests:
- a name moves off a wire to a clear side;
- two names at neighbouring points are kept apart;
- a name with no room is counted (and not counted with `text="fixed"`);
- the drawn text stays inside the planned boxes;
- the gate refuses an edit that adds a text clash;
- an unknown text setting is refused.

All test files pass.

**For Yaohui:** the plan's list of what we need from teammates now says two things:
- his renderer places every name clear of wires, symbols and other text;
- his metrics count the names it could not place.

---

## W. The L1 stage, and stand-ins for placement and recommendations

**Why (Alessio, 2026-12-01):** mapped against the proposal's eight stages, the L1 optimisation agent (stage 5) had not been built. Level 1 was only a constraint in the L2 gate, and every run started from a gallery drawing, so no deterministic initial placement (stage 3) existed either. Decision: build the L1 agent and the basic stand-ins it needs. Same day: `text_clashes` stays a hard metric (strict).

**Built**

| Proposal stage | File | What it does |
|---|---|---|
| 3 placement (stand-in for Qian's) | [../agents/place/initial.py](../agents/place/initial.py) | `place(netlist, structure) → layout` by fixed rules, no search (details below) |
| 4 recommendations (stand-in for Yaohui's) | [../agents/loop/recommend.py](../agents/loop/recommend.py) | Every Level 1 problem as one item, naming the devices and nets and where; items of one kind on the same names merged. Kinds: overlap, wire through a part, two nets touching, crossing, name tag on a pin, name in the way, long wire. The counts add up to the metrics |
| 4 router (stand-in, improved) | [../agents/loop/mocks.py](../agents/loop/mocks.py) | New default router "detour" (details below); the old router stays for the old pictures |
| 5 L1 stage | [../agents/l1/loop.py](../agents/l1/loop.py) | Loop and L1 gate (details below) |
| 5 L1 code-only agent | [../agents/l1/rule_agent.py](../agents/l1/rule_agent.py) | Baseline: small local edits around each problem (details below) |
| 5 L1 model agent | [../agents/l1/model_agent.py](../agents/l1/model_agent.py), [../agents/l1/prompts/l1_system.md](../agents/l1/prompts/l1_system.md) | Claude sees the picture, netlist and structure, placement with pin coordinates, metrics, the problems found and the candidates refused last time with the reason; returns up to 3 edit batches |
| 1–8 together | [../agents/pipeline.py](../agents/pipeline.py) | `run_pipeline(netlist, env, l1_agent, l2)`: parse → structure → placement → L1 → L2 → picture |
| checks | [../scripts/check_l1.py](../scripts/pipeline/check_l1.py), [../scripts/check_l1_model.py](../scripts/check_l1_model.py), [../scripts/make_l1_page.py](../scripts/reports/make_l1_page.py) | Code-only pipeline on all 189 → [l1_check.json](l1_check.json); model agent next to code-only on 3 circuits → [l1_model_check.json](l1_model_check.json); review page [l1_check.html](l1_check.html): 8 small circuits (up to 8 devices: the 5 most improved, 3 cleaned up completely) and the 8 most improved overall, each with the site's own gallery picture (from `png/`, never re-rendered) next to ours |

**The placement stand-in** (each rule is a textbook convention, so the baseline is a fair one):
- **Rows:** a device's row counts the devices between its upper terminal and the supply, along current paths. The upper terminal is the NMOS drain, PMOS source, NPN collector or PNP emitter; for a two-terminal part, the pin nearer the supply. Capacitors carry no current, so they don't count.
  - A device that ends on ground goes to the bottom row.
  - Parts with no path to the supply count up from ground.
  - So PMOS loads sit above the NMOS they feed, a tail source sits below its pair, and current sources on one bias line share the bottom row.
- **Columns:** left to right, the bias devices first, then stage 1, 2, ...
  - Each matched-pair group becomes mirror-image columns, with its tail on the axis.
  - Gates face outward for a differential pair, inward for mirrors and cross-coupled pairs.
  - Other devices hang under the device whose lower terminal feeds them.
- **Rails and ports:**
  - one rail per supply net above the top row, and one per ground net below the bottom row;
  - each port 3 units outward from its pin (inputs and bias at a gate, outputs at a drain);
  - single-ended inputs on the left and outputs on the right;
  - open circles for signals, filled dots for bias.
- **Nothing is labelled or routed here.**

**The detour router** (new default; `MockEnv(router="l")` is the old one, and `text="fixed"` always uses it):
- **Why:** with only the two L-shaped paths, two nets often ran on the same line. That reads as a short, and avoiding it is a routing rule, not an agent's decision.
- **When it detours:** only if both L paths hit something. It then also tries paths with a detour 1 to 3 units beside either end, or halfway.
- **Costs:**
  - a wire through a part: 3;
  - touching another net's wire, pin or name tag: 2;
  - a crossing: 1;
  - each extra bend or unit of length: a little.
- **Speed:** each connection only looks at the parts and wires near it, so the largest circuit routes in 26 ms.
- **Effect on the placed layouts (189):**
  - wires touching another net: 1,689 → 457;
  - wires through parts: 550 → 141;
  - crossings: 378 → 1,273 (a crossing is the cheaper problem).
- **Old pictures still reproduced:** all 56 known-answer pictures were redrawn with `text="fixed"`, byte for byte.

**The L1 gate** (all must hold):
1. connectivity;
2. symmetry and grouping faults not more than now (as in the L2 gate);
3. rubric (Level 2) at most 0.02 below the start;
4. wire length, bends and area at most 25 % above the start;
5. fewer problems, weighted:
   - an overlap counts 4;
   - a wire through a part, or two nets touching, 3;
   - a name tag on a pin 2;
   - a crossing or a name in the way 1;

   or as many problems and a shorter, simpler drawing.

Further rules:
- **Trades:** different problem kinds may trade.
- **Which edit wins:** of the accepted candidates, the one with the fewest problems.
- **Allowed edits:** only geometric ones (move, align, mirror, flip, rotate, swap, order stages, stack, bias side, space). Names, port styles and bodies are L2's.
- **Feedback:** refused candidates go back to the agent with the reason, as proposal stage 6 asks.
- **Afterwards:** the L2 stage takes the L1 output as its start, so from there no Level 1 metric may get worse.

**The code-only L1 agent:**
- **Passes:** it works in passes, one problem per iteration, most severe first, with at most 60 candidates.
- **Candidates:**
  - moving the ports of the nets involved;
  - moving the devices involved by 1 or 2 units;
  - a matched pair together (mirrored sideways, or both up or down);
  - a whole stage with its own ports;
  - turning a device left-right.
- **Stopping:** a new pass starts if the layout changed; otherwise it stops.

**Results, code only** (all 189 circuits from their SPICE netlists; 29 min, no model calls)

| | Gallery drawings (reference) | Placed | After L1 | After L2 |
|---|---|---|---|---|
| Wires of two nets touching | 7 | 457 | 66 | 64 |
| Wires through parts | 7 | 141 | 78 | 77 |
| Crossings | 317 | 1,273 | 1,068 | 1,056 |
| Parts overlapping | 4 | 0 | 0 | 0 |
| Names in the way | 22 | 35 | 4 | 4 |
| Problems, weighted | 397 | 3,102 | **1,504** | 1,483 |
| Drawings without a problem | 105 | 53 | 61 | 61 |
| Wire length | 25,042 | 45,929 | 43,685 | 43,688 |
| Rubric (Level 2), mean | 0.935 | 0.950 | 0.950 | **0.968** |
| Symmetry / grouping faults | 24 / 31 | 10 / 0 | 10 / 0 | 8 / 0 |
| Connectivity verified | 189 | 189 | 189 | 189 |

- **The gallery column** is the same circuits' gallery drawings (AI redraws), routed and measured by our router. They are only measured, never re-rendered.
- **The L1 stage halved the weighted problems.**
  - Wires touching another net: 457 → 66. Names in the way: 35 → 4.
  - It improved 104 circuits and made none worse.
  - The rubric held, and symmetry and grouping were never worse.
  - The L2 stage then raised the rubric to 0.968 with no Level 1 metric worse in any circuit.
- **Still far behind the gallery drawings on Level 1:** 1,504 against 397 weighted problems, and 1,068 crossings against 317.
  - The placement is rule-based, and the code-only agent only makes local moves.
  - The placement does score higher on the rubric than the gallery drawings (0.950 vs 0.935). Its rules are the rubric's conventions, while the redraws break some of them.
- **By eye, big circuits can look scattered** (review page, ag-1132):
  - the code-only agent removes problems by moving single parts up or down off their row;
  - the 0.02 rubric allowance is an average over the drawing, so it does not stop a few parts leaving their row.
- **Time:** median 0.4 s per circuit, the largest 335 s.
- **Stops:** 61 circuits with no problem left, 125 with nothing more to try, 3 at the 150-iteration limit.

**Results, model agent** (Claude Opus 5.5, medium effort; at most 6 calls per circuit; the same placement and gate as the code-only agent; 15 live calls, about $2.02 by Claude Code's estimate)

| Circuit | Devices | Problems placed | Code-only | Model agent | Rubric: placed → code / model |
|---|---|---|---|---|---|
| ag-142 | 10 | 9 | 3 (3 edits) | 3 (7 edits, 6 calls) | 0.895 → 0.896 / 0.878 |
| ag-364 | 13 | 4 | 4 (1 edit) | **2** (10 edits, 6 calls) | 0.905 → 0.907 / 0.909 |
| ag-1006 | 23 | 101 | **43** (21 edits) | 92 (1 edit, 3 calls) | 0.977 → 0.967 / 0.973 |

- **ag-364: the model found the move the code cannot make.** It swapped the two output branches so the stage-1 wires stop crossing each other. On ag-142 it explained that the 3 crossings left come from the cross-coupled wiring.
- **ag-1006 is too big for 6 calls.** The code-only agent needed 21 small edits; the model got 1 accepted and stopped after 2 calls with none.
- **Every model edit was valid** (no parse errors); connectivity, symmetry and grouping held.
- **Replays from the cache:** `--offline` gives the same results with 0 calls.
- **Calls cost more than earlier ones:** about $0.13 per call, because the prompt holds the whole placement and the list of problems.

**Effect of the detour router on the code-only repair of broken copies** (`scripts/run_loop.py`, all 1,006, gallery layouts; the old report is in the scratchpad only):
- **Repaired:** 935 → **961**, including symmetry SYM 34/40 → 39/40 and grouping GRP 16/23 → 20/23.
- **Why:** fewer wires run on each other, so the gate refuses fewer repairs for adding a Level 1 problem.
- **Unchanged:** connectivity, Level 1 and symmetry/grouping still held in all 1,006 (214 s).

**Rerun**
```
python scripts/check_l1.py --all              # code-only pipeline on all 189 (about 30 min, no model calls)
python scripts/check_l1_model.py --offline    # the model agent's 3 circuits, replayed from the cache (0 calls)
python scripts/check_l1.py --all --render-only  # only draw review cases not drawn yet (deterministic: same numbers)
python scripts/make_l1_page.py --all          # review page data/l1_check.html
python scripts/run_loop.py                    # code-only repair of the 1,006 broken copies
python tests/test_l1.py
```

**Tests:** `tests/test_l1.py` has 8 tests:
- every netlist placed, routed and verified, with no overlapping parts;
- the 5T OTA placed by the conventions (R1, R2, R6, R14, R15 perfect; loads, pair and tail in order; tail on the axis);
- the recommendations add up to the metrics;
- the old pictures keep the old router;
- the detour router avoids running on another net;
- the L1 loop improves and keeps correctness, and L2 afterwards keeps Level 1;
- the gate refuses non-L1 edits and edits that make it worse, and tells the agent why;
- the model agent's prompt and parsing, with a stand-in for Claude.

All test files pass.

---

## X. The placement as one plan (after AMSchem), switches lying flat, and a 20-circuit prototyping set

**Why (Alessio, 2026-12-01):**
- **ag-88:** "everything is symmetric in the original one but the generated one enforces local symmetry, which makes a messy schematic". The rules decided each pair, column and port on its own, and nothing looked at the drawing as a whole.
- **AMSchem:** worth mimicking a bit. AMSchem ([../AMScheme.pdf](../AMScheme.pdf), Sec. III-A) first writes a plan with no coordinates (DrawingIntent), then turns it into geometry.
- **Ownership:** Alessio writes proposal stage 3 on Qian's behalf, so `agents/place/initial.py` is no longer a stand-in.
- **Prototyping set:** "20 circuits, mostly easy, 60/20/20, a lot of textbook, to cut prototyping time".

**What changed in the placement** ([../agents/place/initial.py](../agents/place/initial.py))
- **Two steps, as in AMSchem:**
  - `plan(netlist, structure) → Plan` decides, with no coordinates: columns left to right, rows, which way each gate points, which switches lie flat, and which pins get a port.
  - `ground(netlist, plan) → Layout` puts the plan on the grid.
  - `place()` is the two in a row.
  - The plan is also what a model agent could later propose (open decision below).
- **A symmetric block is planned as one half and its mirror image** (Razavi, fig. ag-88):
  - each device hangs under a feeder whose gate is not driven from a port;
  - the column leading to the axis (the input pair's) goes next to it;
  - columns of devices biased from a port go outermost, so their gates reach their ports with nothing in between;
  - the two cross-coupled pairs of a latch share one block, with a tail above and a tail below on the axis (ag-1038);
  - two tails on one row are mirrored beside the axis (ag-573).
- **Gates:**
  - outward for a differential pair and for a pair biased from a port;
  - inward when the pair drives its own gates (a mirror, a cross-coupled pair) or shares an internal bias line.
  - Before, every pair sharing a gate faced inward, so M5/M6 of ag-88 pointed at each other with one long V_b1 wire across the middle.
- **Bias ports:** a bias or clock line feeding both halves of a mirrored block gets a port on each side and one at each axis device, as Razavi draws V_b1 three times. The router already treats ports of one net as joined by name, and 35 of the 189 gallery drawings repeat a port.
- **Clocked switches lie flat** (Razavi, figs. ag-386 to ag-394):
  - in the signal path, input side on the left, gate toward its clock port above (below);
  - a group of only switches and passives is one signal path: switch, the parts on its output node, the next switch;
  - switches sharing a net are stacked with gates alternately up and down (a transmission gate, a passive mixer's quad);
  - in a larger circuit, a switch takes the outermost column of its block, its channel at the height of the pins it feeds (ag-1038);
  - a signal on a switch's line gets its port on that line, beyond its last pin.
- **Capacitors:**
  - **Ground end down,** also in a circuit with no supply. This was the bug: ag-389's capacitors were upside down.
  - **Below the switches they hang from,** where the supply doesn't reach the node.
  - **After the transistors on their row,** so a capacitor never takes a transistor's place in its branch (ag-177, ag-707, ag-404). R6 already leaves capacitors out.
- **Rails:** a supply reached only by hidden bodies gets no rail (ag-386), and rails go beyond the clock ports above (below) a switch.

**What changed in the structure analysis and the rubric** ([../agents/rubric/structure_lite.py](../agents/rubric/structure_lite.py))
- **Clock names:** none of the dataset's clock nets were recognised: VCLK1–4, VLATCH1–2 and VLO1–2 in 27 circuits. So no switch was detected anywhere, which is why switches were drawn upright. Now they are clocks.
- **Which clocked MOS is a switch,** for both the placement and the rubric:
  - A switch is clocked, has neither end on a rail, is **not stacked on another transistor**, and is **on a signal path**.
  - Stacked means an end on an internal node that joins an unclocked transistor's channel, with no capacitor on it. So the clocked devices in a latch or TSPC stack (ag-740, ag-568) and a mixer's LO pairs (ag-500, ag-508) stay upright and keep their R2/R6 checks.
  - On a signal path means reached through switches from a free end, a port or input that only switches touch. So reset and feedback switches between internal nodes stay upright, bridging the lines they join, as the gallery draws ag-1039.
  - The lying switches are now ag-386, ag-388, ag-389, ag-394, ag-496 and ag-1038: the samplers, the passive mixer and the sampled comparator, all drawn that way in the gallery.
- **Side effect on the rubric:** the Gilbert cell's LO pairs are now differential pairs. The gallery's ag-500 gets one symmetry fault for them (rubric 0.918 → 0.887). On the 20 circuits the gallery drawings' symmetry faults go 6 → 7 and their rubric 0.943 → 0.940.

**The prototyping set** ([subsets/proto20.json](../datasets/subsets/proto20.json), built by [../scripts/make_subset.py](../scripts/datasets/make_subset.py))
- **Composition:** 20 circuits, all textbook figures. Tiers are the dataset's, AMSchem-Bench's by device count: 12 easy (≤ 9 devices), 4 medium (10–19), 4 hard (20–40).
- **Books:** 11 Razavi CMOS, 4 Allen–Holberg, 4 Carusone–Johns–Martin, 1 Razavi RF.
- **Picks:** by hand, with the reason in the file:
  - the cases the review pages discuss (ag-88, the switch circuits, ag-1038, the model-agent cases ag-142, ag-364, ag-1006);
  - one per remaining family;
  - a few that placed cleanly before, as regression guards.
- **Speed:** `python scripts/check_l1.py` now runs on these 20 by default and takes **about 2 minutes** instead of 29. `python scripts/make_l1_page.py` builds [l1_check_proto20.html](../results/l1_check_proto20.html), with every circuit shown. All 189 need `--all` (Alessio, 2026-12-01: "I wanted to run the code only on 20 samples to speed up things").
- **Subsets are id lists** in `data/subsets/` (loader [../agents/eval/subsets.py](../agents/eval/subsets.py)), not copies, so the scripts that read every `data/*/index.json` never see a circuit twice.

**Results, code-only pipeline on the 20** (parse → structure → placement → L1 → L2; 2 min, no model calls)

| proto20, code only | Old placement | New placement |
|---|---|---|
| Problems placed | 378 | 289 |
| After L1 | 165 | **143** |
| Without a problem after L1 | 4 | 7 |
| Rubric after L1 | 0.930 | 0.942 |
| After L2 rubric | 0.949 | 0.955 |

- **L1 has nothing left to do on ag-88, ag-389, ag-394 and ag-329** (0 after L1), so it no longer lifts parts off their rows there.
- **The four hard circuits are unchanged** (ag-983, ag-1041, ag-1006: same numbers; ag-734: 32 → 37 placed, 30 after L1 either way). None of the new rules fires there, so big circuits still need block templates or the model agent.

**Placed only, all 189** (placement and routing only, no L1 or L2: 3 s, so measured on all of them as a check for regressions)

| | Old placement | New placement |
|---|---|---|
| Problems, weighted | 3,102 | 2,766 |
| Wires of two nets touching | 457 | 420 |
| Crossings | 1,273 | 1,147 |
| Wires through parts | 141 | 109 |
| Names in the way | 35 | 32 |
| Drawings without a problem | 53 | 59 |
| Rubric (Level 2), mean | 0.950 | 0.956 |
| Symmetry / grouping faults | 10 / 0 | 10 / 0 |
| Connectivity verified | 189 | 189 |

- **Better:** 32 circuits, the same in 145. Examples:
  - ag-88: 13 → 0, the gallery's arrangement;
  - ag-394: 15 → 0, rubric 0.805 → 0.962;
  - ag-389: 24 → 1;
  - ag-1038: 29 → 3;
  - ag-329 (folded cascode): 13 → 0;
  - ag-386, ag-388: 9 → 0.
- **Worse in 16** (more problems, or a rubric lower by more than 0.01):
  - Most trade a few problems for a higher rubric, the branch columns now right (ag-707: 3 → 4 problems, rubric 0.87 → 0.99; ag-404, ag-413).
  - Two papers' circuits lost by column order alone: ag-1170 (74 → 124), with no symmetry and no switches to plan around, and ag-1093.
  - ag-389 lost compactness (R13 0.94 → 0.68): two independent switch paths are stacked two rows apart.

**Rerun**
```
python scripts/make_subset.py
python scripts/check_l1.py                         # the 20, ~2 min (default)
python scripts/make_l1_page.py                     # -> data/l1_check_proto20.html
python scripts/check_l1.py --all                   # all 189, ~30 min: only when asked
python scripts/make_l1_page.py --all               # -> data/l1_check.html
```

**Tests:** new [../tests/test_place.py](../tests/test_place.py), 7 tests:
- `place` is `ground(plan)`;
- ag-88 as one mirror image (M0 under M3, gates out, V_b1 three times, no crossing);
- ag-394 as a flat signal path (switches flat with gates up, the order switch, capacitor, switch, capacitor, ports on the line, no problem);
- capacitors ground end down with no supply;
- which clocked MOS lie flat in eight circuits;
- the clock names;
- the subset's quotas and books.

All test files pass.

**Not redone:**
- **The pipeline on all 189** (`--all`): [l1_check.json](l1_check.json) and [l1_check.html](l1_check.html) still show the old placement (step W).
- **Model agent:** the model-agent comparison ([l1_model_check.json](l1_model_check.json)) is from the old placement. A rerun sees new pictures, so its answers are not cached: about $2.
- **Broken-copy repair:** the experiment ([loop_recovery.json](loop_recovery.json)) runs on gallery drawings, whose rubric changed only where clocked devices are. It was not rerun.

---

## Y. Stage 2 as a graph method: typed graph, block library, signal-flow layering

**Why (Alessio, 2026-12-01):** the proposal's stage 2 reads the netlist, builds a connectivity graph and identifies differential pairs, current mirrors, cascodes, gain stages, source followers, active loads and bias networks, with signal flow, hierarchy, symmetry and strongly coupled groups, into `structure.json`. The old analysis was hand-written rules that found only pairs, tails, mirrors and stages. Decision: the graph method (proposed in reply to "what's the graph method you are using"), checked on the 20 circuits. Same day: "the L1 agents should use the deterministic [methods] to get it better by every iteration", which sets the next step.

**How it works** ([../agents/graph/](../agents/graph/))
- **Typed graph** ([typed_graph.py](../agents/graph/typed_graph.py)):
  - one node per device and one per net;
  - an edge where a device touches a net, labelled with the pins by role: D (drain or collector), G (gate or base), S (source or emitter), T (either end of a two-terminal part);
  - net nodes carry rail, port and name role. MOS bodies are left out.
- **Block library** ([blocks.py](../agents/graph/blocks.py)), after AMSchem's building-block matching. Each block is a small template graph, found by subgraph monomorphism (VF2 in networkx; AMSchem uses VF3):
  - **type system:** device types and pin roles must agree, so a diode-connected device never matches where a template wants a plain drain;
  - **symmetry reduction:** matches that only swap a template's two halves count once;
  - **net constraints:** an exact net carries nothing but the template's pins; an internal net is no rail and no port;
  - **templates:** differential pair on its tail; the same with one half in unity-gain feedback (ag-120); split pair, two devices per input on one tail (Allen's class-B op amp, ag-1006); cross-coupled pair on its tail; cross-coupled pair on a rail (latch loads, LC-oscillator cores); cascode link.
  - Each is written once and tried for NMOS, PMOS, NPN and PNP.
- **The analysis** ([analysis.py](../agents/graph/analysis.py)):
  - **coupled groups:** devices joined through drain/source nets, rails excluded (channel-connected components);
  - **signal flow:** a directed graph between transistor groups, where A drives B when a net of A is a gate in B. Stages are its layers from the inputs (breadth first); each stage lists the nets that drive it, the nets it drives or outputs, and its blocks (the hierarchy: blocks, stages, circuit);
  - **blocks beyond the templates:** current mirrors (shared gate and source, one diode-connected); then single devices by their place in the signal flow: common source, source follower, common gate, active loads (diode, mirror, current-source), passive loads, compensation capacitors between stages, the bias network;
  - **cascode chains,** top to bottom, from cascode links whose upper gate carries no signal;
  - **symmetry:** grown from each pair along the same-type pairs hanging off its drains, as before, plus three additions:
    - two transistors also pair up when their gates sit on two nets already known to be mirror images (the latch stack of ag-740 under its cross-coupled outputs);
    - differential ports count as mirror images;
    - the growth repeats until nothing more joins.
- **Output:** `structure_lite.analyze()` now runs this, so the placement, the rubric and the gallery measurement all use the same structure. The rules stay as `analyze_rules()`. Each subset run writes every circuit's `structure.json` next to its pictures (`runs/l1_check_proto20/<id>_structure.json`). On the 20 it takes 0.2 s.

**Same as the rules where they were right** (on the 20):
- stages, bias network and net roles identical in all 20;
- pairs and symmetry identical in 17.
- The 3 differences are the new pairs:
  - **ag-413:** the oscillator's cross-coupled core with its resistors, capacitors and inductors;
  - **ag-740:** the latch, 6 pairs where there were none;
  - **ag-1006:** the split input pair, 11 pairs with the tail on the axis where there were none.

**What it finds on the 20:** 16 common-source devices, 13 differential pairs, 14 tails, 18 active loads, 12 current mirrors, 12 cascode chains, 8 common-gate devices, 6 passive loads, 4 cross-coupled pairs, 1 source follower, 1 compensation capacitor, 9 bias networks.

**Results, code-only pipeline on the 20** (parse → graph analysis → placement → L1 → L2; 102 s, no model calls)

| | Before (rules, step X) | Graph analysis |
|---|---|---|
| Problems placed | 289 | 213 |
| After L1 | 143 | **130** |
| After L2 | 143 | 130 |
| Rubric after L1 / L2 | 0.942 / 0.955 | 0.942 / 0.954 |
| Symmetry / grouping faults (ours) | 0 / 0 | 0 / 0 |
| Gallery drawings: symmetry faults, rubric | 7, 0.940 | 10, 0.936 |

- **ag-1006 (hard):** placed 101 → 47, after L1 43 → 33, rubric 0.967 → 0.969, one mirror image with the tail on the axis.
- **ag-413:** 9 → 1 placed, 5 → 1 after L1.
- **ag-740:** 25 → 11 placed, 9 → 10 after L1. The L1 stage gets a little less out of the mirrored latch.
- **The gallery side:** the gallery drawing of ag-1006 draws the input stage and the output mirrors as two blocks with two axes (Allen's figure). So the new single-axis structure gives it 3 symmetry faults (rubric 0.814 → 0.771). ag-413's gallery drops 0.981 → 0.942.

**Not done yet:**
- CMFB networks;
- a cascode mirror as one block (now a mirror plus cascode chains);
- pseudo-differential pairs whose sources are on a rail (ag-573);
- a buffer role for a follower-only stage.

**Rerun**
```
python scripts/check_l1.py            # the 20, ~2 min; writes runs/l1_check_proto20/<id>_structure.json
python scripts/make_l1_page.py
python tests/test_graph.py
```

**Tests:** new [../tests/test_graph.py](../tests/test_graph.py), 6 tests:
- same stages, pairs and symmetry as the rules on the 20, only adding where expected;
- pin labels of the typed graph;
- the 5T OTA's blocks, stage nets and coupled group;
- ag-1006's split pair, its 11-pair symmetry and 4 cascode chains;
- the cross-coupled pairs on a rail (ag-740, ag-413);
- `structure.json` round trip.

All 13 test files pass.

---

## Z. A Manhattan maze router, and stage 3's column ordering as a tool for the L1 agents

**Why (Alessio, 2026-12-02):**
- "Remember that the L1 agents should use the deterministic [methods] to get it better by every iteration. Go ahead": stage 3's crossing-minimising order, applied by the L1 agents.
- "Also need manhattan routing". The wires were Manhattan already: horizontal and vertical only, which `check_layout` checks. But the stand-in router only tried two L shapes and a few fixed detours, and dropped to the rails without looking.

**The maze router** ([../agents/loop/maze.py](../agents/loop/maze.py), proposal stage 4, stand-in for Yaohui's router)
- **Method:** Lee's maze routing on the integer grid, searched with A* (heuristic: the distance to the goal, plus one bend when the goal is on neither line).
- **A path never:**
  - passes through a symbol or along its outline, so wires leave their pins outward;
  - runs along another net's wire;
  - passes over another net's pin, port, name tag, wire end or bend.
- **Costs:** a crossing 1, a bend 0.4, a unit of length 0.1. Making crossings dearer (2 or 3) barely changed anything (180 against 181 problems on the 20).
- **Where it is used** (`MockEnv(router="maze")`, now the default):
  - a connection keeps its L shape when that hits nothing but crossings (the one with fewer);
  - otherwise it is searched;
  - a drop to a rail that would hit something is searched the same way;
  - only where no path exists does the old detour router take over.
- **Speed:**
  - the search runs first in a window 8 units around the two ends, then on the whole grid;
  - a pin with no free neighbour is not searched;
  - a search gives up after 3,000 (window) and 1,500 (whole grid) steps.
  - So the largest circuit routes in about 50 ms, against 26 ms before.
- **Placed layouts of the 20** (no L1), weighted problems 213 → 172:
  - wires touching another net: 25 → 6;
  - wires through parts: 4 → 2;
  - crossings: 121 → 141;
  - wire length: +5 %.
  - Worse only on ag-983 (53 → 62, more crossings).

**Column ordering as an edit** ([../agents/place/order.py](../agents/place/order.py), proposal stage 3)
- **Method:** the crossing-reduction step of layered graph drawing (Sugiyama): barycentric sweeps. Each column moves to the mean x of the pins it connects to outside itself, and the sweeps repeat until the order settles (at most 4).
- **Scopes:**
  - a symmetry group (its left half, the right half following as its mirror image, so the group stays symmetric);
  - a stage (each symmetry group in it moving as one block).
- **The other mode:** `swap=k` exchanges columns k and k+1.
- **What stays the same:** columns keep their arrangement and the ports at their pins, and the scope keeps its width.
- **The edit:** `REORDER(scope, swap=-1)` in the edit language ([../agents/dsl/edits.py](../agents/dsl/edits.py)), a geometric operator, so both L1 agents can call it and the L1 gate judges the result like any other edit.
  - **The code-only agent:** starts every pass with this tool on every scope (sweeps, and each neighbouring exchange), before its small moves.
  - **The model agent:** gets the scopes of the drawing in its prompt, and its instructions describe the new router and call REORDER the strongest tool.
- **Examples on placed layouts:**
  - ag-983, stage S1 sweeps: 64 → 46;
  - ag-1006, its symmetry group's first two columns exchanged: 28 → 20, still mirrored.

**Results, code-only pipeline on the 20** (graph analysis, placement, L1 with REORDER, L2; 3 min 53 s, no model calls)

| | Detour router (step Y) | Maze router, no REORDER | Maze router + REORDER |
|---|---|---|---|
| Problems placed | 213 | 172 | 172 |
| After L1 | 130 | 101 | **81** |
| After L2 | 130 | 100 | 80 |
| Rubric after L1 / L2 | 0.942 / 0.954 | 0.942 / 0.959 | 0.941 / 0.960 |
| Symmetry / grouping faults | 0 / 0 | 0 / 0 | 0 / 0 |
| Time | 102 s | 291 s | 233 s |

- **After L1 only crossings are left:** 77 of them, 1 wire through a part, 1 name in the way, and no wires of two nets touching (9 before).
- **REORDER's share:** 101 → 81 after L1, and faster, because the big gains come early:
  - ag-983: 29 → 19;
  - ag-740: 10 → 5;
  - ag-364: 3 → 1;
  - ag-1041: 12 → 10.
  - One problem more on ag-148 and ag-749: the gate takes the best candidate each iteration, and a different path ends in a different local optimum.
- **Per circuit against step Y, after L1:**
  - ag-1006: 33 → 16;
  - ag-734: 30 → 17;
  - ag-983: 28 → 19;
  - ag-740: 10 → 5;
  - ag-364: 4 → 1. This is better than the model agent's 2 with the old placement.
  - Worse: ag-749 (1 → 3) and ag-148 (0 → 1).
- **The gallery drawings,** routed by the same router for reference: 53 → 56 problems (3 names in the way more), rubric 0.936 → 0.934.
- **An earlier version** that searched every connection with a crossing reached 74 after L1 but took 10 minutes.

**Tests:** new [../tests/test_route_order.py](../tests/test_route_order.py), 4 tests:
- the maze goes around a symbol, crosses another net instead of running along it, and gives up on an end it cannot reach;
- the maze router is the default and cleaner than the detours on three circuits (Manhattan, verified);
- REORDER cuts ag-983's problems by more than 10, keeps ag-1006 symmetric and its width, and refuses an unknown scope;
- both L1 agents get the tool.

All 14 test files pass. Updated: `test_dsl.py` (15 operators), `test_l1.py` (the default router is now "maze").

---

## Z2. A fully differential circuit as one mirror image (ag-364)

**Why (Alessio, 2026-12-02):** "in samples like ag-364 everything is moved on one side wrt the original image".
- **The original:** Razavi draws the telescopic first stage in the middle and the output stage split into two halves at the outer edges (M9/M11 left, M10/M12 right).
- **Ours:** the first stage as a mirrored block on the left and the output stage as a group to its right.
- **The cause** was upstream of L1, in the structure (stage 2) and the placement (stage 3).

**What changed**
- **Structure** ([../agents/graph/analysis.py](../agents/graph/analysis.py)): in a fully differential circuit, two same-type transistors join the symmetry group when their gates are the two mirrored nodes and nothing ties them back to those nodes by a channel. This is the output pair M5/M7, then M1/M6 under it.
  - Only for a pair in a later stage with no tail of its own. A second stage with its own tail stays its own group (ag-142, as Razavi draws it), and latches, whose transistors are tied back to their nodes, are left alone (ag-740, ag-1038).
- **Placement** ([../agents/place/initial.py](../agents/place/initial.py)):
  - a symmetry group spanning several stages of a fully differential circuit is planned as one block, later stages outward from the axis (R5 and GRP already allow that);
  - a pair whose gates are driven from nodes of the block faces inward, as M9/M10 do;
  - a gap gets 2 units more where a port sits at a gate facing a neighbouring column, mirrored, never next to the axis alone.
- **A bug fixed in the symmetry growth** (also in the old rules): one transistor could end up in two pairs within one scan (ag-1006: M20 with M16 and with M14).

**Results on the 20** (code only, 4 min 12 s)

| | Before | Now |
|---|---|---|
| Problems placed | 172 | **157** |
| After L1 / after L2 | 81 / 80 | 81 / 80 |
| No problem left after L1 | 6 | 7 |
| Rubric after L1 / L2 | 0.941 / 0.960 | 0.940 / 0.956 |
| Symmetry / grouping faults | 0 / 0 | 0 / 0 |

- **ag-364:** placed with 0 problems (4 before), laid out as Razavi's figure, 0 after L1.
- **ag-500:** after L1 2 → 1.
- **Worse:** ag-749 (3 → 4) and ag-983 (19 → 20) after L1.

**Tests:** all 14 test files pass (`test_graph.py` lists ag-364 among the circuits with new pairs; `test_route_order.py` checks the router's total over its three circuits).

**Pages (Alessio, 2026-12-02: "a summary of the L1", and "structure the 20 subset like you did for the other group"):**
- **[l1_summary.html](../results/l1_summary.html)** ([../scripts/make_l1_summary.py](../scripts/reports/make_l1_summary.py)), the L1 stage on one page:
  - what it does, one iteration step by step, the gate's rules, the two agents and the deterministic tools they call;
  - how the results on the 20 moved over the last steps (from [l1_history_proto20.json](../results/l1_history_proto20.json), the totals of those runs);
  - every circuit grouped by difficulty with each group's totals;
  - four examples with pictures;
  - what is still open.
- **[l1_check_proto20.html](../results/l1_check_proto20.html)** now has a table by difficulty under the main one, then "All 20 at a glance" (every circuit as a thumbnail, by difficulty, switchable between the gallery drawing, ours placed and ours after L1, each linking to its card; "i want to see all the 20 images"), then the circuits in full in three sections, Easy, Medium and Hard, each with its totals:

| On the 20, by difficulty | Circuits | Gallery (re-wired) | Placed | After L1 | No problem left |
|---|---|---|---|---|---|
| Easy (up to 9 devices) | 12 | 20 | 27 | 11 | 5 |
| Medium (10 to 19) | 4 | 9 | 19 | 8 | 1 |
| Hard (20 or more) | 4 | 27 | 126 | 62 | 0 |

- **Reading:** on easy and medium circuits L1 leaves fewer problems than the gallery drawings have when re-wired by our router; on hard ones more than twice as many, which is where the next tools should go.

---

## Z3. The minimum for L1: the gate keeps the grid, wires stay inside the rails, the proposal's score as an option

**Why (Alessio, 2026-12-02):** "the pictures seem not improved ... with respect to the original", then "go with the minimum for l1".
- L1 lowered its count by lifting single parts off their rows and by routing wires around the outside of the drawing, so the numbers went down while the pictures got messier.

**What changed**
- **The L1 gate** ([../agents/l1/loop.py](../agents/l1/loop.py)) refuses a candidate that breaks the grid (`grid_of`, `grid_kept`):
  - parts that shared a row or a column at the start must still share it, so whole columns may move (REORDER, a stage moved as a block) but no single part leaves its row;
  - a port at the drawing's edge stays outside the parts.
- **The maze router** ([../agents/loop/mocks.py](../agents/loop/mocks.py)) keeps every wire between the supply and ground rails, at most 2 units beyond the outermost part or port; no more loops around the outside.
- **REORDER** ([../agents/place/order.py](../agents/place/order.py)): a port at the drawing's edge stays at the edge when its column moves (before, it followed its pin inside, and the new gate refused the whole reorder).
- **The proposal's score as L1's objective** (`L1Config(objective="score")`, `check_l1.py --objective score`): score = 5·crossings/(start+1) + 1·length/start + 4·bends/start − 3·R4 − 2·mean(R5, R7). Overlaps, wires through parts, touching nets and name clashes are never allowed to rise. The weights follow the proposal's priority order and are not calibrated; the default stays the weighted problem count.

**Results on the 20** (code only, 4 min 38 s)

| | Before (Z2) | Now |
|---|---|---|
| Problems placed | 157 | 169 |
| After L1 / after L2 | 81 / 80 | **96 / 94** |
| No problem left after L1 | 7 | 7 |
| Rubric after L1 / L2 | 0.940 / 0.956 | 0.943 / 0.955 |
| Symmetry / grouping faults | 0 / 0 | 0 / 0 |

- **The count went up and the pictures got better:** the wires that used to go around the outside now cross inside (placed 157 → 169), and L1 can no longer scatter parts to remove crossings (hard circuits after L1: ag-983 20 → 27, ag-734 17 → 22, ag-1006 16 → 20). Rows stay as the placement drew them and ports stay at the edges.
- **Better:** ag-749 after L1 4 → 1, ag-376 1 → 0.

**The two objectives compared** (the same code, both runs on the 20; `runs/ab_objective/`)

| After L1 | Weighted problems (default) | Proposal's score |
|---|---|---|
| Weighted problems | **96** | 109 |
| Crossings | 93 | 94 |
| Touching nets / names in the way | 1 / 0 | 4 / 3 |
| Bends | 265 | 258 |
| Wire length | 5,515 | 5,456 |
| Rubric after L1 / L2 | 0.943 / 0.955 | 0.943 / **0.962** |
| Circuits better than the other | 5 | 1 (14 the same) |

- The score has no term for touching nets or names in the way, so it never removes them; it gives slightly shorter, simpler wiring.
- **[l1_objective_ab.html](l1_objective_ab.html)** ([../scripts/make_ab_page.py](../scripts/make_ab_page.py)): the 11 circuits whose drawings differ (9 are identical), the original as reference and the two after-L1 drawings unlabelled in a fixed random order; your picks stay in the browser and "Show the result" counts them. **Your picks decide which objective stays.**

**The report:** [agents_report.docx](agents_report.docx) ([../scripts/make_report.py](../scripts/make_report.py), 7 pages, python-docx): the pipeline by proposal stage, the data, methods with tables (structure rules, placement rules, router costs and metric weights, the L1 iteration, gate, agents and edits, verification, the L2 rubric, the two loops side by side), the code by package with line counts, the results above, status per proposal step and next steps. Rebuild with `python scripts/make_report.py`; the numbers come from the run files.

**Tests:** `tests/test_l1_gate.py` (new: the grid and edge rules, wires between the rails, the score objective keeps the hard metrics).

---

## Z4. Claude as the L1 agent, with the code's methods as its tools

**Why (Alessio, 2026-12-02):** "for the l1 claude should do everything and use actively the tools and make decision". Decided with him: the code vetoes correctness only (connectivity, symmetry/grouping faults never more than at the start, geometric edits only); first run on all 20.

**What it is**
- **[../agents/l1/workbench.py](../agents/l1/workbench.py):** one circuit's state and six tools:
  - `look`: circuit, structure, drawing with pin positions, numbers, problems, REORDER scopes, tries left;
  - `picture`: the current drawing or a candidate;
  - `try_edits`: a batch on a copy (of the current drawing or of a candidate), re-routed, verified and measured, with the change against the current drawing, the rubric rules that moved, whether the placement's grid is kept and whether it can be kept;
  - `keep`, `revert`, `finish`.

  Every kept drawing is a chain of edit batches from the placement, so `replay()` rebuilds it exactly.
- **[../agents/l1/mcp_server.py](../agents/l1/mcp_server.py):** a minimal MCP server (JSON-RPC over stdin/stdout, no extra package) that serves these tools to Claude Code.
- **[../agents/l1/claude_agent.py](../agents/l1/claude_agent.py):** one `claude -p` session per circuit on the user's own account, in an empty folder.
  - Isolation: restricted mode (no user, project or local settings, so no hooks or plugins), auto-memory off, our system prompt ([../agents/l1/prompts/l1_agent_system.md](../agents/l1/prompts/l1_agent_system.md)), no built-in tools, only our server.
  - Safe mode cannot be used: it switches off every MCP server, even one given with `--mcp-config` (the first try ran with no tools at all).
  - Finished sessions are cached in `runs/llm_cache/l1agent_<key>.json` and replayed for free; usage goes to `runs/llm_usage.jsonl`.
- **Run:** `python scripts/check_l1_claude.py` (4 sessions at a time; `--ids`, `--offline`) writes `l1_claude_proto20.json` and `runs/l1_claude_proto20/` (each session's tool calls and the pictures Claude asked for). Page: `python scripts/make_l1_claude_page.py` writes [l1_claude_proto20.html](../results/l1_claude_proto20.html).

**Results on the 20** (Opus 5.5, effort medium, up to 60 tries; 4 min 19 s; Claude Code's cost estimate $3.64, on the subscription)

| | Placed | Code-only L1 | Claude L1 |
|---|---|---|---|
| Weighted problems | 169 | 96 | **70** |
| Easy / medium / hard | 16 / 15 / 138 | 9 / 8 / 79 | 6 / 13 / 50 |
| No problem left | 6 | 7 | **9** |
| Rubric after L1 | 0.941 | 0.943 | **0.953** |
| Placement grid kept | 20 | 20 (the gate) | 17 (its choice) |
| Connectivity, SYM/GRP faults | 20, 0/0 | 20, 0/0 | 20, 0/0 |

- **Much better on two hard circuits:** ag-734 22 → 5 (it regrouped the diodes, resistors and capacitors under the transistors they serve, put VREF1 on the right edge; rubric 0.874 → 0.987) and ag-983 27 → 12.
- **Better:** ag-148 1 → 0, ag-707 1 → 0.
- **Worse:** ag-740 5 → 9, ag-142 3 → 4, ag-1041 10 → 11, ag-1006 20 → 22.
  - On these Claude stopped after few tries (4 to 22 of 60), judging the crossings left unavoidable, where the code-only agent's long search still found single crossings.
- **It broke the grid on 3 circuits** (ag-749, ag-707, ag-983) and said why (for example M3 turned on its side on ag-749 so the signal reads left to right).
- **Every replay matches** the session's own numbers.

**Tests:** `tests/test_l1_workbench.py` (the veto, keep/revert/replay, the server's tool list).

**Next:** give Claude the code-only agent's search as one more tool (an `auto_improve` that runs the small moves and returns the best candidate), so it can hand the clean-up to code where it gives up; then the model L2 on top.

---

## Z5. Straight lines in the placement, and the netlist read back from the drawing

**Why (Alessio, 2026-12-02):** "ag-394 lines should be straight so it reduces corner", "ag-707 and ag-413 have similar issues", and "the production of the netlist from the schematic to see if matches the original. it should give hints on where to make structural changes".

**Placement** ([../agents/place/initial.py](../agents/place/initial.py)), three rules from the originals:
- **shunt parts on their line** (`_shunts_on_line`): a capacitor hanging off a lying switch's line has its pin on that line (Razavi's samplers, ag-394);
- **parallel parts aligned** (`_parallel_ends`): parts on the same two nets line up their ends (the LC tanks of ag-413);
- **coupling parts between what they join** (`_bridge_columns`, `_bridges`): a two-terminal part between two signal nets takes a column between the parts it joins (Cc in ag-707).
- On the 20, placed problems 169 → 161, bends 316 → 303; ag-394 and ag-389 now 0 bends, ag-707 0 problems.

**Recommendations** ([../agents/loop/recommend.py](../agents/loop/recommend.py)): a new kind, `jog`. It flags a wire between two pins that bends only because the pins are slightly offset, when one part can move by the offset without touching another. The code-only agent answers by moving the part (alone, with its row or column, and with its rail).

**Strict verification** ([../agents/verify/extract.py](../agents/verify/extract.py), proposal stage 6):
- **Read back:** the netlist is rebuilt from the drawing by geometry alone (union-find: a wire joins everything on it, a crossing joins nothing, one written name is one net, a tag on a pin touches it).
- **Match:** pin by pin against the original. It reports shorts, opens and missing devices, each with its place, the stage to change (placement, routing or names) and how.
- **Used by:** `MockEnv.verify`. Opens are never allowed; the L1 gate, the L2 gate and Claude's veto allow no more shorts than the drawing they improve. Claude gets `netlist` as a seventh tool.
- **What it caught:** shorts in 3 of the 20 placements (a wire over another net's pin) that the old per-net check passed.

**Results on the 20** (all rerun; Claude sessions rerun live because the tools changed, $3.23)

| | Placed | Code-only L1 | Claude L1 |
|---|---|---|---|
| Weighted problems | 161 | 94 | **80** |
| No problem left | 7 | 9 | **11** |
| Rubric after L1 | 0.943 | 0.945 | **0.950** |
| Netlist read back matches | 17 | 19 | **20** |

- Claude is better on ag-734 (22 → 9), ag-983 (27 → 18), ag-148 and ag-389, and worse on ag-740, ag-1041 and ag-142. Its total moved from 70 to 80 against the previous run, partly from run-to-run variation on the hard circuits (ag-983 12 → 18, ag-1041 11 → 15).

**Methods report:** [methods_report.docx](methods_report.docx) ([../scripts/make_methods_report.py](../scripts/reports/make_methods_report.py)), two pages: each stage in plain words, the agent loop, the classical algorithms with where they are used, and the rules (placement, gates, rubric). The placement table now names the rubric rule that checks each placement rule, instead of a separate rubric table repeating them.

**Status report for the team:** [status_report.docx](../results/status_report.docx) ([../scripts/make_status_report.py](../scripts/reports/make_status_report.py), diagrams by [../scripts/report_figs.py](../scripts/reports/report_figs.py) in `data/report_figs/`), 8 pages. A short section after Figure 1 says what came from AMSchem: block matching (stage 2), the plan with no coordinates kept apart from its geometry (stage 3, written by code where AMSchem has a model write it), and AMSchem-Bench's tiers. Stages 2 and 3 say what is AMSchem's and what is ours. It follows the proposal's 8 stages: the proposal's text for each, then short bullets on components, algorithms, rules and what is still to do. It has two diagrams: the stages in data-flow order with their deterministic algorithms, and how the agents share the deterministic tools and gates. The L1 rules (problem weights, gate) are only in stage 5 and the rubric and L2 gate only in stage 7. Agent counts: L1 3 (one per run), L2 5 (2 critics, 2 refiners, judge). It ends with the evaluation plan item by item. The numbers are read from the proto20 run files.

**Tests:** `tests/test_verify.py` (new), `tests/test_place.py` (the straight-line rules and the jog check); all 17 test files pass.

---

## Next step

**Decisions for Alessio:**
1. **More deterministic tools for the L1 agents,** the way REORDER works: block templates (a block redrawn by its textbook arrangement), a stage packed tighter, a net re-routed with a port moved. Each is checked by the L1 gate. After L1 only crossings are left on the 20 (77).
2. **Big circuits:** the code-only L1 agent can still scatter the hard circuits by moving single parts off their rows (ag-1006 after L1: 43 → 33 in step Y, 16 in step Z). Options, one at a time on the 20:
   - **block templates:** more of AMSchem's building blocks as drawing rules in the placement (folded-cascode branches, a two-stage op amp's output stage, a bandgap core);
   - **the model agent proposes plans:** for one block at a time it returns a `Plan` (columns, rows, gate sides, port sides), which the code grounds and the gate checks; this is the big move the code-only agent cannot make;
   - **a stricter L1 gate:** rows and columns (R6, R11) never worse, so the agent cannot lift parts off their rows.
3. **The model agent:**
   - better than code-only on ag-364, equal on ag-142, worse on the 23-device ag-1006;
   - a hybrid would use each for what it is good at: the model for one or two big moves (swapping branches, turning pairs), then the code-only agent for the small clean-up;
   - running it on more circuits costs about $0.13 per call, up to 6 calls per circuit.
4. **Plan step 6** (still open): the full system on one code-only miss per rule, or the judge on the final pictures, or call it done and go on to step 7.
- **Either way:** new model runs see the new pictures (new placement, code-placed names, detour router), so their answers are not in the cache yet.

## Z6. Stage 6 as the proposal describes it (stand-in, Zhaoting's module pending)

**Why (Alessio, 2026-12-02):** "implement all the modules that need to be implemented", as stand-ins only: Zhaoting and Yaohui keep ownership of stages 1, 4, 6 and 8. Order: 6, then 1, then 4.

**What the proposal asks of stage 6, and where it is now**
- **Rebuild the netlist from the drawing:** done before (Z5), [extract.py](../agents/verify/extract.py), union-find over the geometry.
- **Typed, pin-aware graph matching** against the original: new, [match.py](../agents/verify/match.py). A device node per device (coloured by type), a net node per net (supply, ground or other), edges labelled with the pin roles. Terminal identities kept: drain is not source, collector is not emitter, + is not -; only R, C, L ends are interchangeable. A hidden MOS body is left out. VF2 (networkx); the namesake map is tried first, and when it keeps every type and role it is the proof on its own, so the gates stay fast. Unlike [netlist_match.py](../agents/eval/netlist_match.py) (our netlist vs the gallery's, drain and source swapped freely), nothing may be swapped here.
- **Metrics against the baseline and the previous iteration:** `compare()` in [verifier.py](../agents/verify/verifier.py), the same comparison the gates make (any hard metric up, a soft one more than 10 % up).
- **Issues returned to the active stage:** `Verification.feedback` groups each mismatch by the stage to change (placement, routing, names); inside the loops `MockEnv.verify` already hands the hints to the agents.
- **Fallback after repeated failures:** `Fallback` in the pipeline ([pipeline.py](../agents/pipeline.py)). An agent stage's output that breaks connectivity or shorts more nets than its input is replaced by the stage's input; after 3 failures in a row, by the baseline. `fallbacks` is the proposal's fallback rate. The gates refuse such candidates already, so it stays 0 unless a stage bypasses its gate.
- `VerifyResult.exact` (new): the read-back is the original circuit by the graph match.

**Check on the 20** ([../scripts/check_verify.py](../scripts/pipeline/check_verify.py), [verify_check_proto20.json](../results/verify_check_proto20.json))
- Placed drawings: 17 exact, connectivity ok on all 20; ag-734 (1 short), ag-1006 and ag-983 (2 each) are the known placement shorts.
- Read-back and graph match agree on all 20.
- Every circuit with all its devices and nets renamed is still matched (only the graph search can do that), and every copy with one MOS's drain and source swapped is refused. At most 2 ms per circuit.
- Pipeline on ag-142 and ag-734: verified at every stage, no fallback.

**Tests:** `tests/test_verify.py` gains the typed match (renamed, swapped, shorted) and verify/compare/fallback; all 17 test files pass.

**Still Zhaoting's:** Zhaoting's verifier replaces this one; the interface stays: a netlist and a routed layout in, `Verification` (or `VerifyResult` in the loops) out.

## Z7. Stage 1 as the proposal describes it (stand-in, Zhaoting's module pending)

**What the proposal asks:** read the SPICE netlist and extract device names, types, terminals (MOS D/G/S/B, passives, sources), nets and the .subckt hierarchy into netlist.json, the ground truth for verification.

**What was missing:** the hierarchy. An `X` instance was one SUBCKT device with pins p0, p1, ..., even when its .subckt was in the file, and only one level was read. There was also no command that writes netlist.json.

**What changed** ([../agents/spice.py](../agents/spice.py), [../agents/ir.py](../agents/ir.py))
- **Flattening, recursive:** an instance of a .subckt the file defines becomes that subckt's devices, in SPICE's naming:
  - instance X1's device M1 is `X1.M1`, its inner net n1 is `X1.n1`, an instance inside it `X1.X3`;
  - its ports become the nets the instance ties them to;
  - supply, ground and `.global` nets keep their names.
- **The hierarchy kept:** `Netlist.hierarchy` lists each instance (path, subckt, port map, the devices directly in it), outer first, so netlist.json still says which devices came from which cell. `check_netlist` checks those device ids.
- **The root found on its own:** with no top-level devices, the .subckt no other one instantiates (or the one named).
- **Black boxes:** an instance of a subckt the file does not define stays one SUBCKT device, as before; `flatten=False` keeps every instance that way.
- **Errors name the line:** an unsupported element, a wrong port count for a subckt, a subckt that contains itself, a nested .subckt definition.
- **Command:** `python -m agents.spice IN.sp -o netlist.json [--subckt NAME] [--no-flatten]` writes netlist.json and prints the consistency checks.

**Check:** the 189 dataset circuits have no instances, so they read exactly as before (`tests/test_spice.py` reads all 189 back equal to the originals). New `tests/test_parser.py`: a buffer of two inverters inside a cell (nested, a .global net, ground kept), the root subckt and a black box, the three errors with their line, netlist.json written by the command and read back equal. All 18 test files pass.

**Not handled yet:** a black-box SUBCKT device has no symbol, so placement and rendering cannot draw it (none of the datasets has one); .param values are not substituted (only kept as written).

**Still Zhaoting's:** Zhaoting's parser replaces this one; the interface stays netlist.json (`agents.ir.Netlist`).

## Z8. New requirement: learning rules from the originals (not started)

**From the professor (via Alessio, 2026-12-02):** "the model should be able to learn new rules by itself by looking at final schematics and comparing to the original one. To do so it is important to retain a training set dedicated to the extraction of these rules and a test set that the model will not see to test the new rules. Training and test set should have similar characteristics yet with different kind of schematics."

**Written into:** [status_report.docx](../results/status_report.docx) (section "New requirement: learning rules from the originals", and Next) and [../DEVELOPMENT_PLAN.md](DEVELOPMENT_PLAN.md) (a requirement section after the stage table).

**What the requirement means here**
- **Training set:** what the model may look at: our final drawing, the original figure, the differences.
- **Test set:** held out; nothing of it reaches a prompt; it only checks learned rules.
- **Similar characteristics:** the same mix of tiers, families (the index's `family`), books and device counts.
- **Different schematics:** no circuit in both, including the same circuit from another book (netlist graph matching).
- **Already-seen circuits count as training:** proto20 and the circuits the placement was tuned on.
- **A learned rule:** a written convention plus a code check or placement rule; kept only if it helps on the test set without breaking correctness.
- **Enforced by code:** the split is a file; the prompt-building code refuses test ids.

**Open question:** "different kind of schematics" is read as different circuits with the same distribution; holding out whole families would be a stricter second test.

## Z9. Stage 4's evaluation as the proposal describes it (stand-in, Yaohui's module pending)

**What the proposal asks of stage 4:** Manhattan routing, rail symbols and net labels, SVG rendering, readability metrics (crossings, overlaps, length, bends, area, symmetry, grouping quality), and recommendations from IC/PCB placement and routing heuristics: congestion, symmetry violations, inefficient grouping, excessive routing complexity.

**Already there:** the maze router (Lee with A*), rails, Level 1 metrics, SYM/GRP faults, the per-problem recommendations with long wires and jogs.

**New** ([../agents/loop/evaluate.py](../agents/loop/evaluate.py)): `evaluate(n, layout, s)` returns the Level 1 metrics plus the measures below, and the recommendations plus the heuristics' findings (rules `L1.congestion`, `L1.detour`, `L1.symmetry`, `L1.grouping`; hints, not counted problems, so the L1 gate is unchanged).
- **Congestion,** RUDY-style: 4 × 4 tiles, nets whose wires pass through each (rails left out); 4 nets or more is a hot spot. Metrics `congestion_max`, `congested_tiles`.
- **Routing complexity:** each wire the router drew against the Manhattan distance of its ends (the half-perimeter bound of a two-point connection), summed per signal net. A net 1.6 times its bound and 6 units longer, or with 3 or more bends beyond what L shapes need (and more than its wires + 1), takes a long way round. Metrics `hpwl`, `detour_ratio` (at least 1 by construction). A first version measured against the box of all of a net's pins and gave ratios below 1, since nets joined by name need no wire across that box.
- **Symmetry quality:** the SYM violations, plus pairs whose midpoint is off their group's axis (the first pair's midpoint). Metrics `symmetry_score`, `axis_offsets`.
- **Grouping quality:** the GRP violations, plus stages whose regions overlap. Metrics `grouping_score`, `stage_overlaps`.
- **SVG:** `MockEnv.render(n, layout, "x.svg")` writes SVG (matplotlib picks the format from the name); tested.
- **The code-only L1 agent** ([../agents/l1/rule_agent.py](../agents/l1/rule_agent.py)) gets one handler per new kind: around a congested tile, a detour as a long wire, a pair moved onto its axis or mirrored, a device or its stage moved out of another stage.

**On the 20 placed drawings:** 1 congested tile (ag-983), 26 detours (mostly the hard circuits), 1 pair off its axis (ag-500), no grouping finding; under 1 s for all 20.

**A/B** ([../scripts/ab_l1_heuristics.py](../scripts/ab_l1_heuristics.py), [l1_heuristics_ab_proto20.json](../results/l1_heuristics_ab_proto20.json)): the code-only L1 with and without the hints, same placement, gate and config.

| On the 20 | Without hints | With hints |
|---|---|---|
| Weighted problems | 94 | 92 |
| Bends | 249 | 245 |
| Rubric | 0.945 | 0.945 |
| Time | 268 s | 340 s |

The gain is all on ag-983 (27 → 25); no circuit is worse. The hints are an option, not the default, so the published numbers stay: `python scripts/check_l1.py --heuristics` (writes `l1_check_proto20_heur.json`); `run_pipeline(..., l1_recommend=recommend_with_heuristics)`.

**Tests:** new `tests/test_evaluate.py` (metrics extend Level 1, each finding on a constructed case, the agent answers every hint kind, SVG); all 19 test files pass.

**Not done:** net labels applied by the router (only L2's LABELIZE adds them); Schemdraw (stage 8). **Still Yaohui's:** Yaohui's router and evaluation replace these; the interface stays `Env.route/metrics/render` and `evaluate()`.

## Z10. proto20 as a dataset folder

**Why (Alessio, 2026-12-02):** "structure the 20 subset dataset like the razavi and the verified".

**What:** [../scripts/make_subset_folder.py](../scripts/datasets/make_subset_folder.py) `NAME` builds `data/subsets/NAME/` from `data/subsets/NAME.json`, laid out like `data/verified93` and `data/razavi_cmos96`:
- `index.json` and `index.csv`: the sets' records in the subset's order, plus `set` (where each circuit comes from) and `why` (the reason it is in the subset); header fields `mode: subset`, purpose, rules, quota, `from_sets`;
- `browse.html`: source figure next to the gallery redraw (the sets' own page writer);
- `gallery_check.csv`, `rubric_scores.csv`: the sets' rows for these circuits, same columns;
- `original/<id>/`, `png/`, `svg/`, `spice/`: copied, byte-identical (never re-rendered).

**Where:** `data/subsets/proto20/`, not `data/proto20/`. About 20 scripts and tests glob `data/*/index.json` for the whole dataset, so a folder at `data/` would count the 20 circuits twice; one level down it is never seen. `data/subsets/proto20.json` stays the source of truth for `agents/eval/subsets.py`; the folder is a copy, rebuilt by the script.

**Check:** 20 circuits (12 easy, 4 medium, 4 hard; 11 from razavi_cmos96, 9 from verified93; 8 families), every path in the index resolves inside the folder, copies identical, the whole dataset still 189 circuits.

**Next use:** the same script builds the training and test folders of the rule-learning requirement (Z8) once their id lists exist.

## Z11. The L1 comparison re-evaluated with the stand-ins for stages 1, 4 and 6

**Why (Alessio, 2026-12-02):** "test the reimplemented system to revaluate the process we already did on l1_claude_proto20.html".

**What was run** (same placement, router and gates; no new Claude calls)
- `scripts/check_l1.py`: the code-only run again (placed, L1, L2, gallery), now also measuring stage 6's graph match (`exact`) and stage 4's evaluation (congestion, detours, symmetry and grouping quality, hints left) for every drawing.
- `scripts/check_l1.py --heuristics`: the same agent given stage 4's hints (`l1_check_proto20_heur.json`, `runs/l1_check_proto20_heur/`).
- `scripts/check_l1_claude.py --offline`: the 20 Claude sessions, all replayed from the cache (the placements are unchanged, so every cached session's start still matches). Every replay rebuilds Claude's drawing exactly.
- `scripts/make_l1_claude_page.py`: [l1_claude_proto20.html](../results/l1_claude_proto20.html) gains a "code-only + hints" column, the graph match, the stage 4 measures per circuit and in the totals, and whether each session came from the cache. The intro now says seven tools and mentions the shorts rule.

**Results**
- **Reproduced exactly:** every circuit and stage has the same metrics as before, for the code-only run (placed 161, L1 94, L2 94, rubric after L2 0.955) and for Claude (80, 11 clean, rubric 0.950, grid kept on 18).
- **Stage 6:** the graph match agrees with the read-back everywhere: same circuit on placed 17, code-only 19, Claude 20, gallery 20 of 20.
- **Stage 4,** over the 20 (placed / code-only / Claude):
  - congested tiles 1 / 3 / 0;
  - pairs off their axis 1 / 1 / 1;
  - overlapping stage regions 0 / 0 / 0;
  - nets taking a long way round 26 / 17 / 20.
  So the code-only agent packs wires more tightly than the placement (its search counts crossings, not crowding); Claude does not.
- **Code-only with the hints:** 92 (ag-983 27 → 25, the rest equal), rubric after L2 0.956, 19 graph matches, 438 s against 310 s.

## Z12. Stages 4 and 6 now drive the L1 search (code-only agent)

**Why (Alessio, 2026-12-02):** "the new implementations are supposed to be more accurate, not replicate the same drawings". Z11 reproduced every drawing because nothing new reached a decision: the parser change (subcircuits) does not touch the 20, the verifier only judges, and stage 4's hints were off by default. Asked to "go ahead with 1-3":
1. **Hints on by default** (`L1Config.hints`): stage 4's heuristic hints join the recommendations.
2. **Crowding in the tie-break** (`L1Config.crowding`): when two candidates have as many weighted problems, congested tiles and the detour ratio count with wire length, bends and area (`soft_cost`). An option `crowding_limit` (congested tiles never above the start's) also exists, off.
3. **The verifier's shorts first** (`L1Config.shorts_first`): every short stage 6 finds becomes the first recommendation (`L1.short`, with its place and the verifier's hint), and in the gate a candidate with fewer shorts is a gain by itself, before the problem count; the best candidate is chosen by (shorts, problems, tie-break). The code-only agent answers it by moving the part the verifier names alone, with its whole row (with the rails it sits on) or its whole column, which keeps the grid, then the usual moves.

**A/B on the 20** ([../scripts/ab_l1_variants.py](../scripts/pipeline/ab_l1_variants.py), [l1_variants_proto20.json](../results/l1_variants_proto20.json)):

| Setting | Weighted problems | Shorts | Graph match | Congested tiles | Time |
|---|---|---|---|---|---|
| old (none of the three) | 94 | 1 | 19 | 3 | 245 s |
| hints + shorts first | 90 | 0 | 20 | 4 | 344 s |
| **+ crowding (now the default)** | **90** | **0** | **20** | **2** | 288 s |
| + crowding limit | 97 | 0 | 20 | 1 | 356 s |

Only ag-734 (22 → 20, its short gone) and ag-983 (27 → 25) change; every other circuit is equal. The crowding limit blocks too many crossing fixes.

**The check with the new defaults** (`python scripts/check_l1.py`; `--old-settings` reproduces the earlier run as `..._old.json`): placed 161, after L1 **90** (was 94), after L2 90, 9 circuits clean, rubric after L2 0.956; every drawing's netlist matches the original (20 of 20, was 19); congested tiles 2 (was 3). The previous settings are rerun by `--old-settings` into [l1_check_proto20_old.json](../results/l1_check_proto20_old.json) (the same numbers as the earlier run, now with the stage 4 and 6 measures too): 94, 1 short, 19 matches, 3 congested tiles.

**The page** [l1_claude_proto20.html](../results/l1_claude_proto20.html): columns placed / code-only before / code-only now / Claude: 161 / 94 / 90 / 80. Claude's sessions are the earlier ones, replayed (Claude does not see the new hints yet; giving them to it needs new sessions).

**Status report:** stage 5's gate rules now say shorts first, then problems, then the tie-break with crowding; stage 4 no longer calls the hints an option.

**Tests:** all 19 files pass with the new defaults.

## Z13. Claude L1 with the new hints (in progress, stopped for the day)

**Asked (Alessio, 2026-12-02):** "run claude l1 again with the new hints"; then "stop it, it will be a tomorrow problem".

**Done**
- **What Claude's `look` now shows** ([../agents/l1/workbench.py](../agents/l1/workbench.py)):
  - the verifier's shorts first, with its hint;
  - the problems;
  - stage 4's hints in their own section, marked as not counted;
  - congested tiles and the detour ratio in the numbers, with their change on every candidate.
- **Claude's instructions** ([../agents/l1/prompts/l1_agent_system.md](../agents/l1/prompts/l1_agent_system.md)) explain the crowding measures and each hint kind.
- **Cache:** `VERSION = 3` in [../agents/l1/claude_agent.py](../agents/l1/claude_agent.py), so the earlier sessions are not replayed.
- **The earlier results** are kept as [l1_claude_proto20_v2.json](l1_claude_proto20_v2.json) (80 weighted problems).

**Stopped** after 17 of the 20 sessions. `data/l1_claude_proto20.json` is still the earlier run (the script writes it only at the end).

**Tomorrow**
1. Run all 20 **from scratch** (Alessio: "just do it from scratch tomorrow"), not replaying the 17 sessions cached today: bump `VERSION` to 4 in `agents/l1/claude_agent.py` (the cache stays on disk, unused), then `python scripts/check_l1_claude.py`.
2. Run `python scripts/make_l1_claude_page.py` and `python scripts/make_status_report.py`.
3. Compare with `l1_claude_proto20_v2.json`.

**Do not rebuild the page or the report before step 1:** their text already says Claude gets the hints.
