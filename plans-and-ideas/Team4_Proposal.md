<!-- Converted from Team4_Proposal.docx; the .docx is the original. -->

# Project Proposal — Netlist-Driven Circuit Schematic Visualization

**EECE 7398 · Final Project Topic 2 · Team:** Zhaoting Zhou, Qian Zhou, Yaohui Ye, Alessio Marella

## 1. Objective

Given a SPICE netlist, we aim to automatically generate a schematic that is **electrically faithful** (every device, terminal, and net preserved) and **easy to read**, without any manually specified placement. **Level 1** requires sensible placement, clear signal paths, legible labels, and few wire crossings or overlaps, with connectivity matching the netlist exactly. **Level 2** moves toward the conventions of ISSCC/JSSC papers and Razavi's textbooks: stage-level grouping, symmetric matched devices, consistent orientation, supply rails at the top and bottom, and clear bias and I/O labels.

Analog Canvas imports connectivity but leaves placement to the user; cdl_gen requires a hand-written layout specification; EEschematic (ISCAS 2026) relies on a multimodal LLM agent for the whole task. **Our key principle is to separate what connects from where it goes:** connectivity is determined by the netlist and handled by deterministic code while LLM agents only decide placement and presentation.

## 2. Proposed Approach

All stages exchange data through a common **JSON intermediate representation (IR)** that records each device's type, position, orientation, group, and pin-to-net mapping, so every stage can be inspected, verified, and ablated.

1.  **Netlist parsing (Python):** read the SPICE netlist line by line and extract device names, types, terminals (MOS D/G/S/B, passives, sources), nets, and .subckt hierarchy, producing netlist.json. This file records connectivity only, with no position information, and serves as the ground truth for the verifier.

2.  **Graph-based structure analysis:** read netlist.json, build a graph from the devices and their connections, and analyze the main building blocks of the circuit and how they connect, as a reference for later grouping and placement. An LLM assists when needed. The result is saved as structure.json.

3.  **Rule-based initial placement (baseline, Python):** read structure.json, compute each device's coordinates with fixed rules, and output layout.json. This step uses no LLM. It serves only as the starting layout for the L1 Placer agent, which improves on it, and as the fallback when the agent fails, ensuring a successful generation.

4.  **L1 Placer agent (layout optimization loop):** the program reads layout.json, performs orthogonal (Manhattan) routing from the netlist, uses rail symbols and net labels for supply and bias nets, and renders the result to SVG with schemdraw. layout.json, the SVG image, and metrics such as crossings and overlaps are then given to the agent as reference. Constrained by prompts, the agent only adjusts device positions and orientations; it never edits wires directly or changes connectivity. After each revision, the program re-routes and re-renders for the next round, until the targets are met or the iteration limit is reached.

5.  **Verification and comparison:** an SVG is generated from the layout.json produced in step 4, and two checks are performed: (1) the netlist is reconstructed from the wire segments and compared with the original netlist by graph isomorphism, and the result serves as the connectivity preservation metric; (2) the readability metrics are compared with the previous version (initially the baseline) to determine whether the layout has actually improved. If connectivity verification fails or quality does not improve, the specific problems are fed back to step 4 for further optimization; after repeated failures, the pipeline falls back to the baseline.

6.  **L2 Critic + Refiner:** a multimodal Critic reviews the rendered image and metrics against a rubric derived from textbook conventions; the Refiner edits the IR accordingly. Every round is re-routed and re-verified.

7.  **Level 2 final rendering:** after the Refiner finishes and verification passes, schemdraw outputs the final SVG schematic with a publication-style look, unifying symbol style, line width, fonts, and label placement to match paper and textbook conventions.

## 3. Evaluation Plan

- **Correctness:** successful-generation rate; connectivity preservation rate (exact whole-circuit match and per-net match).

- **Level 1 readability:** wire crossings, device overlaps, wires passing through symbols, label overlaps, wire length, number of bends, and drawing area.

- **Level 2 quality:** share of signal flow running left to right, supply orientation, symmetry and alignment of matched devices, and grouping compactness; comparison with Razavi reference figures, plus a small A/B human rating study, which is also used to check whether the VLM judge is reliable.

## 4. Tasks and Division of Work

| **Member** | **Responsibilities** |
|----|----|
| **Zhaoting Zhou — Parsing & Verification** | Write the SPICE netlist parser that outputs netlist.json; write the connectivity verifier that reconstructs the netlist from routing results and compares it with the original; build the evaluation framework that reports generation success rate and connectivity preservation rate; maintain the GitHub repository and README. |
| **Qian Zhou — Structure Analysis & Initial Placement** | Build the circuit graph from the netlist, recognize main building blocks such as differential pairs and current mirrors, and determine the signal-flow direction, producing structure.json; write the rule-based placement program that generates the baseline layout layout.json. |
| **Yaohui Ye — Routing & Rendering** | Write the orthogonal router, including rail symbols and net labels for supply and bias nets; implement L1 rendering and Level 2 final publication-style rendering with schemdraw; compute readability metrics such as crossings and overlaps. |
| **Alessio Marella — Agents** | Design and implement the prompts and iterative feedback loop of the L1 Placer agent; design and implement the L2 Critic + Refiner, including the scoring rubric based on textbook conventions. |

All members define the IR format together in the first week, and share the human rating study, test-set analysis, report, and presentation; each member writes the report section for their own module. Because grades are adjusted by individual contribution, each module has a single owner, progress is tracked through each member's GitHub branches and pull requests, and the report includes a contribution statement for every member.

## References

\[1\] EEschematic, ISCAS 2026. \[2\] Automatic Analog Schematic Diagram Generation based on Building Block Classification and Reinforcement Learning, MLCAD 2022. \[3\] SPAR, IEEE TCAD, 1993. \[4\] Analog Canvas, cdl_gen, netlistsvg (GitHub). \[5\] B. Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., 2017.
