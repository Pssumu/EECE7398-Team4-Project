# Data provenance audit

Who made each part of our data, how we know, and which sources are allowed into the datasets.
The rule (2026-11-28): **only human-made data, with the original netlist and a genuine original figure.**

Last checked: 2026-11-28. All sources pinned (see the end).

---

## 1. What the gallery pictures really are

The Analog Canvas site's code and docs are public: `cascode-ai/analog-canvas` on GitHub, AGPL-3.0, read at commit `5ac8f457`.

**The "(redrawn)" dataset circuits were drawn by an AI agent, not by people.**
- `docs/agent/batch-drawing.md` describes `pnpm draw:batch`. An agent command (`claude -p ...`) draws each source figure in a local workspace.
- The drawing's netlist is graded against the dataset's netlist by graph isomorphism.
- Accepted drawings are imported into the dataset's store with `pnpm gallery:import-batches`, "never the community wall".
- The descriptions confirm the method, e.g. ag-190: "Redrawn ... from AnalogGenie figure 190 ... Drawn from the figure, not from the dataset's netlist."

**Fixes:** a person may later fix a redraw. It then lists that person under `fixedBy`.

**Community uploads:**
- The "AI generated" mark is "publisher's word" (`docs/specs/community-gallery.md`), so "not marked as AI" does not prove human-made.
- Outside the gallery they have no original netlist or figure. The exception is 359 with an optional author reference image, but those have no original netlist.

**What this means for us:**
- The human-made items are the source dataset's figure and, where documented, its netlist.
- The gallery SVG/PNG is still downloaded (standing picture rule) but is labelled "AI redraw".
- The redraw keeps the netlist, not the human layout. For example, ag-986 is regrouped into two rows, unlike the Allen & Holberg figure.

## 2. The site's own check (used as an independent verification)

For every dataset circuit, the gallery compares the redraw's netlist (drawn from the figure) with the dataset's netlist. `GET /api/gallery/sources/<key>/comparisons` returns the verdicts; they are cached in `datasets/sources/comparisons/`.

| Verdict | Meaning |
|---|---|
| `match` | same graph (names ignored) |
| `notation` | same circuit, written differently (e.g. an ideal source written as a port or a resistor) |
| `error` | the dataset's netlist is wrong |
| `unclear` | the figure is ambiguous |
| `figure-only` | the dataset has no netlist |

| Dataset | Compared | match | notation | error | unclear | figure-only |
|---|---|---|---|---|---|---|
| AnalogGenie | 1,029 | 299 | 517 | 206 | 7 | 0 |
| CircuitThink | 100 | 77 | 0 | 23 | 0 | 0 |
| AnalogRetriever | 2,238 | 149 | 614 | 1,475 | 0 | 0 |
| Image2Net | 1,182 | 11 | 14 | 48 | 0 | 1,109 |
| AMS-Net | 734 | 555 | 16 | 159 | 4 | 0 |

A `match` means two independent routes agree: the human-made netlist and an agent's reading of the figure.

## 3. Source datasets

| Dataset | Figures | Netlists | Decision |
|---|---|---|---|
| **AnalogGenie** (ICLR 2025) | Textbook / paper screenshots. IDs 1–1044 are six textbooks, by range (`Dataset/data_categorization.md`); each has `PagenumberN.txt` | Hand-drawn in Cadence by the authors: "each schematic is manually drawn in an industry-standard circuit design tool" (paper Sec. 2.3). Each circuit has `CadenceN.png`. The netlist is in Spectre syntax (Virtuoso export) | **Use** (`match` only) |
| **Image2Net** (arXiv 2508.13157) | "derived from papers, textbooks, the Internet" (Sec. II-A1) | Only the validation set: "104 manually verified pairs" (Contributions), "a benchmark with manually annotated netlists" (Sec. I). The repo's `validation/golden/` holds 122 | **Use** the validation subset only (`match` only) |
| CircuitThink (AAAI 2026) | Look like textbook figures (not documented) | Not documented: the paper was not accessible (bot wall) and the README is 3 lines. Only 100 of 3,100 samples are public | **Out** until the paper confirms human annotation |
| AnalogRetriever (ICCAD 2026) | Textbook crops from Masala-CHAI | GPT-generated or repaired: "each raw netlist is fed to GPT-5.4 ... with its Ngspice errors"; 302 netlists fully synthesised by the LLM (Sec. 4.1). Dataset card: "LLM-generated/repaired netlists" | **Out** |
| AMS-Net (arXiv 2405.09045) | Textbooks and handbooks | Detection plus a net-tracing algorithm, "erroneous results are manually corrected" (Sec. II-C); disputed by Image2Net (Sec. II-C) | **Out**, held out for the AMSchem-Bench comparison |
| Community uploads | Gallery only | None outside the gallery | **Out** |

**AnalogGenie textbook ranges** (from `data_categorization.md`):

| IDs | Book |
|---|---|
| 1–444 | Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed. |
| 445–603 | Razavi, *RF Microelectronics*, 2nd ed. |
| 604–665 | Camenzind, *Designing Analog Chips* |
| 666–821 | Chan Carusone, Johns, Martin, *Analog Integrated Circuit Design*, 2nd ed. |
| 822–932 | Gray, Hurst, Lewis, Meyer, *Analysis and Design of Analog Integrated Circuits*, 5th ed. |
| 933–1044 | Allen, Holberg, *CMOS Analog Circuit Design*, 3rd ed. |
| 1045+ | papers |

**Caveats:**
- **AnalogGenie** describes no separate quality check of its netlists. The site check fills that gap, and 206 of its 1,029 compared netlists are wrong. The paper says 3,350 topologies, but the repo's folder IDs run to 3,502.
- **Image2Net:**
  - The paper does not say whether the golden netlists were written from scratch or corrected from machine output.
  - Gallery circuits are linked to golden files by comparing the figures (`datasets/sources/image2net_golden_map.json`, thumbnail distance < 5/255, same aspect ratio).
  - Most golden netlists give MOS transistors with 3 pins (no body). SPICE needs 4, so these circuits are not fully SPICE-compatible and are left out (PROGRESS step H). Of the 8 qualifying Image2Net circuits, only i2n-1889 gives every body pin.
- **AnalogGenie repo oddities** (found 2026-11-29):
  - `1046` names its page file `Pagenumber.txt`, without the number. It holds the paper citation (Babayan-Mashhadi & Lotfi, TVLSI 2014).
  - `734` also has `Book_simplified_734.png`, a block-diagram version of the figure. We use `Book734.png`, the transistor-level figure that matches the netlist.
- **Netlist syntax and pin order.** Neither source publishes SPICE. The SPICE files in `spice/` are converted by `scripts/datasets/to_spice.py` (see PROGRESS step G). The pin orders come from the authors' own code, not from guesses:
  - AnalogGenie `SPICE2GRAPH_full.py`: MOS D G S B; BJT C B E, with the 4th node (always `0`) unused; two-terminal parts P N.
  - Image2Net `validation/utils_ged.py`: `generate_spectre_netlist_from_json` writes MOS Drain Gate Source [Body]; BJT Collector Base Emitter; R/C/L Pos Neg; diode and current source In Out. Type `pmos` = no body pin, `pmos4` = with body.
- **Earlier findings that this audit corrects:**
  - "Image2Net publishes no netlists" was wrong: it publishes the validation set.
  - The `validation100` / `razavi27` claim "human-drawn" was wrong for every redrawn circuit.

## 4. Pinned revisions

| Source | Revision |
|---|---|
| AnalogGenie | GitHub `xz-group/AnalogGenie` @ `efc25358939c6bedd247f28d3df61066964f3a90` |
| Image2Net | GitHub `LAD021/ci2n_datasets` @ `2ffd41b2255726eb1be215fa7ba1d9808c80c808` |
| CircuitThink | GitHub `7jiangyq/CircuitThink` @ `f6cdfd69668266eb5d4c979a75964b35c05ec7b5` |
| AnalogRetriever | HuggingFace `eulermaxwell/AnalogRetriever-data` @ `0c053b6580315d8a89c629d67994a6da4575a17f` |
| Analog Canvas docs | GitHub `cascode-ai/analog-canvas` @ `5ac8f457248a9d946890d2981709ad52d96df454` |
| Site verdicts | fetched 2026-11-28, cached in `datasets/sources/comparisons/` (the API is not versioned; delete the cache to refresh) |

**Papers read:**
- AnalogGenie arXiv 2503.00205 v1
- Image2Net 2508.13157 v2
- AnalogRetriever 2604.23195 v2
- Masala-CHAI 2411.14299 v5
- AMSNet 2405.09045 v2
- AMSnet 2.0 2505.09155 v1
