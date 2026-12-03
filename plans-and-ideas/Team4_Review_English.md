<!-- Converted from Team4_Review_English.docx; the .docx is the original. Revised version of Team4_Proposal.md (8-step pipeline with flowchart). -->

# Project Proposal — Netlist-Driven Circuit Schematic Visualization

**EECE 7398 · Final Project Topic 2 · Team:** Zhaoting Zhou, Qian Zhou, Yaohui Ye, Alessio Marella

## Objective

Given a SPICE netlist, we aim to automatically generate a schematic that is **electrically faithful** (every device, terminal, and net preserved) and **easy to read**, without any manually specified placement. **Level 1** requires sensible placement, clear signal paths, legible labels, and few wire crossings or overlaps, with connectivity matching the netlist exactly. **Level 2** moves toward the conventions of ISSCC/JSSC papers and Razavi's textbooks: stage-level grouping, symmetric matched devices, consistent orientation, supply rails at the top and bottom, and clear bias and I/O labels.

Analog Canvas imports connectivity but leaves placement to the user; cdl_gen requires a hand-written layout specification; EEschematic (ISCAS 2026) relies on a multimodal LLM agent for the whole task. **Our key principle is to separate what connects from where it goes:** connectivity is determined by the netlist and handled by deterministic code while LLM agents only decide placement and presentation.

## Proposed Approach

All stages exchange data through a common **JSON intermediate representation (IR)** that records each device's type, position, orientation, group, and pin-to-net mapping, so every stage can be inspected, verified, and ablated.

![Pipeline diagram](media/Team4_Review_pipeline.png)

*Text version of the diagram above:*

```mermaid
flowchart TD
  S1[1. Netlist Parsing] --> S2[2. Structure Analysis] --> S3[3. Initial Placement] --> S4[4. Routing & Evaluation]
  S4 --> S5[5. L1 Optimization Agent]
  S5 --> S4
  S4 --> S6[6. Verification]
  S6 --> LI([Layout Issue]) --> S5
  S6 --> SI([Structure Issue])
  S6 --> V([Verified]) --> S7[7. L2 Critic + Refiner]
  S7 --> SI
  SI --> S2
  S7 --> RN([Refinement Needed]) --> S4
  S7 --> C([Converged]) --> S8[8. Final Rendering]
```

### 1. Netlist parsing (Deterministic)

Read the SPICE netlist and extract device names, types, terminals (MOS D/G/S/B, passives, sources), nets, and .subckt hierarchy into netlist.json. This file contains connectivity only and serves as the ground truth for verification.

### 2. Graph-based structure analysis

Read netlist.json, build a connectivity graph, and identify analog structures such as differential pairs, current mirrors, cascodes, gain stages, source followers, active loads, and bias networks. The analysis also extracts signal-flow direction, hierarchy, symmetry relationships, and strongly coupled device groups. The results, including structural groups and symmetry constraints, are stored in structure.json.

### 3. Initial placement (Deterministic)

Read structure.json and generate an initial layout using graph-based placement heuristics inspired by IC and PCB placement methods. Functional blocks are grouped, matched devices are arranged symmetrically, and signal flow is preferentially organized from left to right. The resulting coordinates are stored in layout.json. This layout serves both as the baseline and as the starting point for optimization.

### 4. Routing and layout evaluation (Deterministic)

Read layout.json, perform orthogonal (Manhattan) routing, apply rail symbols and net labels, render the schematic to SVG using Schemdraw, and compute readability metrics including wire crossings, overlaps, wire length, bend count, drawing area, symmetry, and grouping quality. Placement and routing heuristics inspired by IC and PCB design are also applied to identify congestion, symmetry violations, inefficient grouping, and excessive routing complexity, generating improvement recommendations.

### 5. L1 layout optimization agent

The agent receives the layout, rendered schematic, readability metrics, structural information from structure.json, and the recommendations generated in Step 4. Using this information, it proposes modifications to device positions and orientations to improve readability while preserving connectivity and circuit organization. After each update, the design is returned to Step 4 for re-routing and re-evaluation. The loop continues until the targets are met or the iteration limit is reached.

### 6. Verification

After each optimization or refinement cycle, the routed schematic is reconstructed into a netlist and compared with the original using a typed, pin-aware graph-matching procedure that preserves device types and terminal identities. Readability metrics computed in Step 4 are compared against the baseline and previous iteration to determine whether a proposed modification should be accepted. If verification fails, the detected issues are returned to the active optimization stage (Step 5 or Step 7); after repeated failures, the pipeline falls back to the baseline.

### 7. L2 Critic + Refiner

A multimodal Critic evaluates the verified schematic against a rubric derived from textbook conventions, including signal-flow organization, symmetry, alignment, functional grouping, and overall readability. The Refiner updates layout.json accordingly. Each refinement is then re-routed (Step 4), re-verified (Step 6), and re-evaluated by the Critic.

### 8. Final rendering

After the L2 refinement loop converges and verification passes, Schemdraw generates the final publication-style SVG schematic with consistent symbols, line widths, fonts, and label placement.

## Evaluation Plan

- **Correctness:** successful-generation rate; connectivity preservation rate (exact whole-circuit match and per-net match), fallback rate (fraction of circuits reverting to the rule-based baseline), agent improvement rate (fraction of circuits for which the agent produces measurable improvement over the baseline), average improvement over baseline in readability metrics

- **Level 1 readability:** wire crossings, device overlaps, wires passing through symbols, label overlaps, wire length, number of bends, and drawing area, and symmetry-preservation score for matched structures

- **Level 2 quality:** share of signal flow running left to right, supply orientation, symmetry and alignment of matched devices, and grouping compactness; comparison with Razavi reference figures, plus a small A/B human rating study, which is also used to check whether the VLM judge is reliable.

- **Benchmark dataset**: we will construct a custom evaluation dataset consisting of textbook and open-source analog circuits, including differential amplifiers, current mirrors, cascodes, operational amplifiers, bias networks, and other common analog building blocks. For each circuit, the dataset will include the SPICE netlist and a corresponding human-designed reference schematic. The dataset will be used for both **Level 1** and **Level 2** evaluation.

## Tasks and Division of Work

| Member | Responsibilities |
|----|----|
| Zhaoting Zhou — Parsing & Verification | Netlist parsing (netlist.json), Pin-aware connectivity verification, Evaluation framework and benchmark reporting , GitHub repository and documentation |
| Qian Zhou — Structure Analysis & Initial Placement | Circuit graph construction, Subcircuit recognition and symmetry extraction (structure.json), Deterministic baseline placement (layout.json), Custom benchmark dataset collection and annotation |
| Yaohui Ye — Routing & Rendering | Orthogonal routing, Rail symbols and net labels, SVG rendering with Schemdraw, Readability metrics, Placement/routing heuristic recommendation generation, Final publication-style rendering |
| Alessio Marella — Agents | L1 Layout Optimization Agent, L2 Critic + Refiner, Prompt design and feedback loops; Textbook-based evaluation rubric, Human/VLM evaluation design |

All members define the IR format together in the first week, and share the human rating study, test-set analysis, report, and presentation; each member writes the report section for their own module. Because grades are adjusted by individual contribution, each module has a single owner, progress is tracked through each member's GitHub branches and pull requests, and the report includes a contribution statement for every member.

## References

\[1\] EEschematic, ISCAS 2026. \[2\] Automatic Analog Schematic Diagram Generation based on Building Block Classification and Reinforcement Learning, MLCAD 2022. \[3\] SPAR, IEEE TCAD, 1993. \[4\] Analog Canvas, cdl_gen, netlistsvg (GitHub). \[5\] B. Razavi, *Design of Analog CMOS Integrated Circuits*, 2nd ed., 2017.
