# Reading notes: how Schemato and EEschematic evaluate (M0)

Status: **draft, 2026-12-02**, awaiting Zhaoting's review. The proposals in §4 are
not decisions; metric definitions are approved by Zhaoting (work plan §6).

Sources (both in [`references/`](../../../../references/)):

- **Schemato** — R. Matsuo et al., "Schemato – An LLM for Netlist-to-Schematic
  Conversion", arXiv:2411.13899v2, 2025. Evaluation: §IV-D (p. 4–5), results §V,
  Tables I–II, Figs. 4–7.
- **EEschematic** — C. Liu, D. Chitnis, "EEschematic: Multimodal-LLM Based AI Agent
  for Schematic Generation of Analog Circuit", ISCAS 2026, pp. 822–826. Wiring /
  connectivity: §II-C (p. 823–824); evaluation: §III, Table II (p. 824).

"Not stated" below means I looked for it in the paper and it is not there. Page numbers
are the PDF page numbers.

## 1. Schemato

### 1.1 Setup that matters for the numbers

- Task: SPICE netlist (`.net`) → LTSpice `.asc` text schematic. The ground truth is the
  human-drawn `.asc`; netlists are produced from it by LTSpice (p. 3).
- Test set: 117 of the 122 circuits in the GitHub repo `mick001/Circuits-LTSpice`
  (mostly R, C, L, BJT, MOS, V, I). 5 dropped because LTSpice could not compile them
  (missing symbols). Training samples overlapping the test set were removed (p. 3–4).
- Preprocessing removes `.lib`, `.model`, `.backanno` from netlists and comments /
  `TEXT` / `WINDOW` / drawing primitives from `.asc` (p. 3).
- Decoding: greedy, max 8192 tokens, one sample per circuit (p. 4). No repeated
  trials, no confidence intervals.

### 1.2 Metric definitions

| Metric | Definition (as written) | Denominator | How a failure counts |
|---|---|---|---|
| **CSR** (compilation success rate) | `N_compilable / N_ref`. "Compilable" = LTSpice turns the generated `.asc` back into a netlist | all test circuits (117) | counts as not compilable |
| **GED score** | `1 − GED / (max(N_nodes,gen, N_nodes,ref) + max(N_edges,gen, N_edges,ref))`. GED from NetworkX `graph_edit_distance` (depth-first), 60 s timeout per pair, best value found so far is used on timeout. Generated `.asc` → LTSpice netlist → NetworkX graph; compared to the reference netlist graph | compilable samples only | excluded from the average |
| **MSSIM** | Mean SSIM over sliding windows between a screenshot of the generated `.asc` and of the reference `.asc` in LTSpice, cropped to remove GUI | compilable samples only | excluded |
| **"scaled by CSR"** | raw average × CSR. Checked against Table I: Schemato GED 0.35 × 0.7607 = 0.27, MSSIM 0.22 × 0.7607 = 0.17; GPT-4o prompt 5 GED 0.23 × 0.6325 = 0.15 — all match | — | equivalent to scoring failures as 0 and averaging over all 117 |
| **BLEU** | standard N-gram BLEU between generated and reference `.asc` text | "all test samples" | included (score as computed) |

Headline result: Schemato CSR 76.07 %, GED 0.35 raw / 0.27 scaled, MSSIM 0.22 / 0.17
(Table I). Results are also broken down by number of components `Nc` (Figs. 4–5); the
paper says accuracy drops for circuits with more than 5 components (p. 6).

### 1.3 What the paper does not pin down

1. **Graph construction is not stated.** What a node is (component, net, or both),
   what an edge is, and whether node/edge labels (device type, pin name, value) are
   used is never said. NetworkX `graph_edit_distance` ignores labels unless
   `node_match` / `edge_match` are passed, and none are mentioned. If labels were
   ignored, swapping an R for a C, or a MOS drain for its source, costs nothing, so
   **GED score = 1 does not prove correct connectivity** in our sense.
2. **The GED value is an upper bound when the 60 s timeout hits**, so the GED score is
   a lower bound on that pair; how many pairs timed out is not reported.
3. **Instance identity.** Generated component names can be arbitrary (`SYMATTR
   InstName` is reassigned, p. 3), so the comparison must be up to isomorphism. That is
   why they use GED and not exact matching.
4. **"Compilable" is only syntax.** A schematic that LTSpice compiles can still be
   wired wrongly; CSR says nothing about connectivity.
5. **MSSIM rewards looking like the reference drawing**, not readability. Fig. 6–7:
   Schemato's outputs have GED score = 1 but MSSIM ≠ 1 because the layout differs. SSIM
   window size, colour handling and image resolution are not stated.
6. **Conditional averages hide failures.** Raw GED/MSSIM average only over compilable
   samples, and the set of compilable samples changes between models and epochs. The
   authors themselves switch to "scaled by CSR" for fairness (p. 5).

## 2. EEschematic

### 2.1 How connectivity is produced (this is generation, not verification)

§II-C (p. 823–824): the LLM only chooses placement (device positions, rotation, flip).
A **custom wiring algorithm** then builds the wires from the SPICE netlist and the
device terminal locations:

- terminals with the same net name are grouped as connected;
- nets are wired in priority order: VDD, GND, Gate, Drain, Source, Bulk, then I/O,
  resistor, capacitor and other pins;
- a post-processing step "removes conflicting connections", giving start–end
  coordinate pairs for the renderer.

So the drawn connectivity comes from the netlist by construction. The paper does not
describe an independent check that re-derives connectivity from the drawn geometry.
Note that "removes conflicting connections" can drop a needed connection, and later
LLM wiring-optimisation iterations (§II-D) edit wires, so connectivity can break after
the first pass — the paper itself reports remaining connectivity errors (p. 825).

### 2.2 Metric definitions

| Metric | Definition (as written) | Unit / count |
|---|---|---|
| **Correctness** | "structural validity of the schematic by verifying device connectivity and ensuring no overlaps occur in components and wiring" (p. 824) | pass/fail per trial; reported as k / 10 trials per circuit |
| **Aesthetics** | "evaluated subjectively by manually assessing visual quality for symmetry, alignment, wire compactness, and overall clarity" | pass/fail per trial; k / 10 |
| Avg. iterations | mean placement and wiring iterations used (caps: 10 placement, 20 wiring) | per circuit |

Setup: 3 circuits (inverter, 5T-OTA, telescopic cascode), Gemini 2.0 Flash, 10 trials
each. Table II: correctness 9/10 for all three; aesthetics 9/10, 8/10, 5/10.

### 2.3 What the paper does not pin down

1. **How correctness is checked is not stated** — manual inspection or an automatic
   tool; at which level (JSON wires or the rendered image); whether it is per net or
   whole-circuit. It is a single binary per trial.
2. Correctness mixes two things: connectivity and "no overlaps". They are not reported
   separately.
3. Aesthetics: no rubric, no number of raters, no agreement measure. The authors list
   this as a limitation (p. 825).
4. The conclusion says "90 % correctness within an average of 10 iterations"; Table II
   gives 3–4 placement + 3–6 wiring iterations, i.e. 6–10 in total. Small, but quote
   Table II, not the conclusion.
5. 3 circuits × 10 trials is too small to compare with any dataset-level number.

## 3. Side-by-side

| Question | Schemato | EEschematic | Our plan (WORK_PLAN §3 M3–M5) |
|---|---|---|---|
| What is "correct connectivity"? | GED-based similarity of netlist graphs, labels unclear | binary "verified connectivity + no overlap", method unclear | exact partition of `(instance, pin)` per net, from geometry only |
| Independent of the generator? | yes (LTSpice re-netlists the output) | not described | yes (rule 3: never reads `net` from `layout.json`; checks final SVG) |
| Failure handling | excluded from raw averages; CSR separate; "scaled by CSR" = fails as 0 | out of 10 trials | every rate over all circuits, denominator written |
| Visual quality | MSSIM vs. human reference | manual, subjective | crossings / overlaps etc. (objective) + A/B ratings (Alessio) |
| Size breakdown | by number of components | 3 named circuits | stratify by complexity (M5) |
| Repeated trials | no (greedy, 1 run) | 10 per circuit | not decided |

## 4. What this means for us (proposals, need Zhaoting's OK)

1. **Keep our exact comparison as the primary connectivity metric.** It is stricter
   than both papers: Schemato's GED score can be 1 with wrong pin roles, EEschematic's
   method is not stated. In the report, say this explicitly so our numbers are not read
   as directly comparable.
2. **Always report over all circuits with the denominator.** Our planned rates
   (generation, IR pass, dual pass) already do this. Where we report a conditional
   average (e.g. per-net match rate over comparable circuits), also report coverage —
   this is the same correction Schemato makes with "scaled by CSR".
3. **"Generation rate" is our CSR analogue**, but report next to it that compilable ≠
   correct (§1.3 item 4) — that is exactly the gap our IR/SVG pass rates measure.
4. **Report overlaps separately from connectivity**, unlike EEschematic, which merges
   them. Our verifier already keeps them as separate error types (`overlap_wire`,
   device overlap).
5. **If we add the numeric comparison with Schemato (work plan §7, enhancement only):**
   compute GED on a typed bipartite graph (device nodes labelled by type, net nodes,
   edges labelled by pin role), pass `node_match` / `edge_match`, use the same
   normalisation and 60 s timeout, and record per pair whether the GED was exact or hit
   the timeout. Also compute the unlabelled variant so we can show the difference.
6. **Do not use MSSIM** unless the dataset has reference schematics for a circuit
   (dataset manifest field "has reference schematic", work plan §4). Even then report
   it as "similarity to the reference drawing", not readability.
7. **Aesthetic ratings need a rubric and ≥ 2 raters** (A/B design is Alessio's). The
   four criteria EEschematic names — symmetry, alignment, wire compactness, clarity —
   are a reasonable starting list.
8. **Stratify results by size** (component count), as both papers show quality drops
   with size; Schemato's breakdown is by `Nc`, and > 5 components is where it fails.
9. **Decide whether to run repeated trials** for the LLM stages (EEschematic uses 10;
   Schemato uses 1 greedy run). Affects cost; to discuss with Alessio.
