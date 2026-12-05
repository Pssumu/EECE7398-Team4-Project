"""
Status report for the team: what is built, stage by stage along the proposal, with the components,
algorithms, rules and methods, two diagrams and the latest numbers: results/status_report.docx.

    python scripts/reports/report_figs.py          (the diagrams: results/report_figs/)
    python scripts/reports/make_status_report.py [OUT.docx]   (if the file is open in Word: OUT_new.docx)

No model calls; python-docx only. The numbers come from results/l1_check_proto20.json and
results/l1_claude_proto20.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_methods_report import bullets, heading, para, runs, table  # noqa: E402
import report_figs  # noqa: E402

OUT = ROOT / "results" / "status_report.docx"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)


def proposal(doc, text: str) -> None:
    p = doc.add_paragraph()
    r = p.add_run("Proposal: ")
    r.bold, r.italic = True, True
    r2 = p.add_run(text)
    r2.italic = True
    p.paragraph_format.space_after = Pt(2)


def label(doc, text: str, space_after: int = 1) -> None:
    """A bold title that stays on the page of the table or list after it."""
    para(doc, text, space_after).paragraph_format.keep_with_next = True


def figure(doc, path: Path, width: float, caption: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(width))
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(0)
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(caption)
    r.italic, r.font.size = True, Pt(9)
    c.paragraph_format.space_after = Pt(6)


def numbers() -> dict:
    co = json.loads((ROOT / "results" / "l1_check_proto20.json").read_text(encoding="utf-8"))
    cl = json.loads((ROOT / "results" / "l1_claude_proto20.json").read_text(encoding="utf-8"))
    rows, byc = co["per_circuit"], {r["circuit"]: r for r in cl["per_circuit"]}
    t = co["totals"]
    return {
        "placed": t["placed"]["problems"], "l1": t["l1"]["problems"], "l2": t["l2"]["problems"],
        "claude": cl["totals"]["claude"], "gallery": t["gallery"]["problems"],
        "clean": (t["placed"]["circuits_without_problems"], t["l1"]["circuits_without_problems"],
                  cl["totals"]["claude_clean"]),
        "rub": (t["placed"]["rubric_mean"], t["l1"]["rubric_mean"], t["l2"]["rubric_mean"],
                cl["totals"]["rubric_claude"], t["gallery"]["rubric_mean"]),
        "match": (sum(bool(r["placed"].get("netlist_matches")) for r in rows),
                  sum(bool(r["l1"].get("netlist_matches")) for r in rows),
                  sum(bool(byc[r["circuit"]]["claude"].get("netlist_matches")) for r in rows)),
        "had": sum(r["placed"]["problems"] > 0 for r in rows),
        "imp": (sum(r["l1"]["problems"] < r["placed"]["problems"] for r in rows),
                sum(byc[r["circuit"]]["claude"]["problems"] < r["placed"]["problems"] for r in rows)),
        "cross": (t["placed"]["metrics"]["crossings"], t["l1"]["metrics"]["crossings"],
                  sum(byc[r["circuit"]]["claude"]["metrics"]["crossings"] for r in rows)),
        "gsym": (t["gallery"]["metrics"]["SYM"], t["gallery"]["metrics"]["GRP"]),
        "grid": cl["totals"]["grid_kept"], "cost": cl["totals"]["cost_estimate_usd"], "n": len(rows),
        # the same per-drawing measures for placed / code-only now / Claude
        "shorts": (sum(r["placed"]["shorts"] for r in rows), sum(r["l1"]["shorts"] for r in rows),
                   sum(byc[r["circuit"]]["claude"]["shorts"] for r in rows)),
        "crowd": (sum(_ev(r["placed"], "congested_tiles") for r in rows), sum(_ev(r["l1"], "congested_tiles") for r in rows),
                  sum(_ev(byc[r["circuit"]]["claude"], "congested_tiles") for r in rows)),
    }


def _ev(st: dict, key: str) -> float:
    return (st.get("evaluation") or {}).get(key, 0)


def main() -> None:
    figs = report_figs.pipeline(), report_figs.agents()
    N = numbers()
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(0.9)
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    for name, size in (("Title", 18), ("Heading 1", 13), ("Heading 2", 11.5)):
        s = doc.styles[name]
        s.font.name, s.font.size, s.font.color.rgb = "Calibri", Pt(size), ACCENT
        s.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    t = doc.add_paragraph(style="Title")
    t.add_run("Netlist to Schematic: Status Report")
    t.paragraph_format.space_after = Pt(2)
    sub = doc.add_paragraph()
    r = sub.add_run("Team 4, EECE 7398 · what is built so far, along the proposal's 8 stages · 2 December 2026")
    r.italic = True

    heading(doc, "Overview", 1)
    bullets(doc, [
        "**Principle (from the proposal), kept:** connectivity belongs to deterministic code; agents only decide "
        "placement and presentation. Agents change a drawing only through an edit language that cannot change a "
        "pin's net, and code gates decide what is kept.",
        "**The whole pipeline runs end to end** on any SPICE netlist (agents/pipeline.py).",
        "**Data passed between stages** (agents/ir.py): Netlist, Structure and Layout, written as netlist.json, "
        "structure.json and layout.json.",
        f"**Data:** 189 human-made circuits, each with its SPICE netlist and textbook figure. Everyday checks run "
        f"on a {N['n']}-circuit subset (proto20: 12 easy, 4 medium, 4 hard), also kept as a folder laid out "
        "like the sets (datasets/subsets/proto20/).",
    ])
    figure(doc, figs[0], 5.2, "Figure 1. The stages in the order the data flows, and the deterministic "
           "algorithms each one runs. Every candidate edit from an agent is re-routed (4) and verified (6) "
           "before its gate decides.")

    heading(doc, "Ideas taken from AMSchem", 1)
    bullets(doc, [
        "**AMSchem** is a training-free agent system for netlist to schematic (the paper is "
        "AMScheme.pdf in the project folder). We took three ideas from it, each written as our own code:",
        ["**Building-block matching** (its Sec. III-A, Algorithm 1), used in stage 2: blocks are small template "
         "graphs found in the circuit's graph by subgraph matching, with a type system for pin roles and "
         "symmetry reduction;",
         "**the plan kept apart from its geometry**, used in stage 3: first a drawing plan with no coordinates "
         "(AMSchem's DrawingIntent), then that plan put on the grid (its SchematicIR). In AMSchem a language "
         "model writes the plan; here code writes it from the structure;",
         "**AMSchem-Bench's difficulty tiers** by device count (easy up to 9, medium 10 to 19, hard 20 to 40), "
         "used for our data."],
        "AMSchem's own refinement levels L1 to L3 are not our L1 and L2.",
     ])

    # ---------------------------------------------------------------- stages 1-4
    heading(doc, "1. Netlist parsing (Zhaoting) · done", 1)
    proposal(doc, "read the SPICE netlist (devices, types, terminals, nets, .subckt) into netlist.json, the "
                  "ground truth for verification.")
    bullets(doc, [
        "**Component:** agents/spice.py: read_spice() returns a Netlist; `python -m agents.spice IN.sp -o "
        "netlist.json` writes netlist.json after the format's consistency checks.",
        "**Method:** line parser: comments, \"+\" continuations, .subckt/.ends, .global; M, Q, D, R, C, L, V, I, X.",
        "**Hierarchy:** a recursive flattening of every instance of a .subckt the file defines, in SPICE's naming "
        "(X1.M1, inner net X1.n1); each instance is kept in netlist.json with its subckt, port map and devices. "
        "An undefined subckt stays one black-box device.",
        "**Rules:** an unknown element (E, F, G, H, ...) stops with an error naming the line rather than being "
        "dropped, as do a wrong port count and a subckt that contains itself; supply and ground are recognised "
        "by name (VDD, VCC, ...; 0, GND, VSS, ...).",
        "**Not handled yet:** .param values are kept as written, not substituted.",
    ])

    heading(doc, "2. Graph-based structure analysis (Qian) · done", 1)
    proposal(doc, "build a connectivity graph; find differential pairs, mirrors, cascodes, gain stages, "
                  "followers, active loads, bias networks; signal flow, hierarchy, symmetry, coupled groups; "
                  "into structure.json.")
    bullets(doc, [
        "**Components:** agents/graph/typed_graph.py (device-net graph whose links are labelled with the pin's "
        "role), blocks.py (block library), analysis.py (writes structure.json).",
        "**Algorithms:**",
        ["**VF2 subgraph matching** (networkx): AMSchem's building-block matching. Each block is a small "
         "template graph. Taken from AMSchem: device types and pin roles must agree (a diode-connected device "
         "never matches a plain drain), and matches that only swap a template's two halves count once. Ours: "
         "VF2 instead of AMSchem's VF3, net constraints (a tail node carries only the template's pins), and our "
         "own templates, each tried for NMOS, PMOS, NPN and PNP;",
         "**connected components** over drain/source nets give the coupled groups;",
         "**breadth-first layering** from the inputs gives the stages (stage k+1 is what stage k drives);",
         "**fixed-point growth** of symmetry from each pair, upward through loads and cascodes, with the tail "
         "on the axis."],
        "**What it finds:** differential, cross-coupled and split pairs with their tails; cascode chains; "
        "mirrors; common source, follower, common gate; active and passive loads; compensation capacitors; "
        "the bias network; switches; net roles (input, output, bias, clock, supply, ground).",
        "**Check:** where the old rule-based recogniser was right, it gives the same stages and pairs "
        "(tests/test_graph.py).",
        "**Still to do:** CMFB, cascode mirrors as one block, pseudo-differential pairs.",
    ])

    heading(doc, "3. Initial placement (Qian) · done", 1)
    proposal(doc, "deterministic placement heuristics: blocks grouped, matched devices symmetric, signal "
                  "left to right; into layout.json, the baseline and the starting point.")
    bullets(doc, [
        "**Components:** agents/place/initial.py and agents/place/order.py (column ordering).",
        "**Two steps, from AMSchem:**",
        ["plan() writes a drawing plan with no coordinates (AMSchem's DrawingIntent): each part's column and "
         "row, which way each gate faces, which switches lie flat, which pins get a port;",
         "ground() puts the plan on the grid.",
         "In AMSchem a language model writes the plan; here code does, by the rules below. An agent could "
         "propose plans later."],
        "**Algorithms:**",
        ["**breadth-first layering** for rows: distance from the supply along current paths;",
         "**greedy chain building** for columns: each part hangs under the part that feeds it;",
         "**barycentric sweeps** (Sugiyama's crossing reduction) for the column order: a column moves to the "
         "mean position of what it connects to. The agents also get it as the edit REORDER;",
         "**slot search** for parts that couple two nodes."],
    ])
    label(doc, "**Placement rules**", 1)
    table(doc, ["Rule", "What it does"], [
        ["Rows", "PMOS above NMOS; parts ending on ground at the bottom; current sources on one bias line in one row"],
        ["Columns", "Bias devices, then stage 1, 2, ...; devices in series stacked in one column"],
        ["Symmetric blocks", "One half and its mirror image, tails on the axis; a fully differential circuit as one block"],
        ["Gates", "Outward for a differential pair; inward for mirrors and cross-coupled pairs"],
        ["Switches", "Clocked switches lie flat in the signal line, gate toward the clock"],
        ["Symbols", "Transistors upright; body only when not on its rail; two-terminal parts vertical, supply end up"],
        ["Straight lines", "Shunt parts on the line they hang from; parallel parts aligned; coupling parts between what they join"],
        ["Ports, rails", "Ports 3 units out from their pin, inputs and bias left, outputs right; rails beyond the outer rows"],
    ], [1.35, 5.35])
    bullets(doc, [
        f"**Result:** all 189 circuits placed with no overlapping parts. On proto20, {N['placed']:g} weighted "
        f"problems; {N['clean'][0]} circuits already have none.",
        "**Still to do:** block templates, or plans proposed by a model, for big circuits.",
    ])

    heading(doc, "4. Routing and layout evaluation (Yaohui) · done", 1)
    proposal(doc, "Manhattan routing, rails and labels, rendering; readability metrics (crossings, overlaps, "
                  "length, bends, area, symmetry, grouping); improvement recommendations.")
    bullets(doc, [
        "**Components:** agents/loop/mocks.py (MockEnv: route, metrics, picture as PNG or SVG), maze.py, "
        "text_place.py, recommend.py, evaluate.py (the heuristics below).",
        "**Algorithms:**",
        ["**Kruskal** (shortest links first) picks which points of a net to join;",
         "an **L shape** when one is clean, otherwise a **Lee maze search**, guided by A*. Costs: a crossing 1, a "
         "bend 0.4, a unit of length 0.1. It never runs through a part, along another net or over another "
         "net's pin;",
         "**greedy name placement:** each name takes its first spot that keeps clear of the drawing."],
        "**Rules:** wires stay between the rails, at most 2 units beyond the outermost part or port; supply and "
        "ground pins drop to their rail; a name keeps 0.15 units from wires, symbols and dots, and 0.5 from "
        "other names.",
        "**Measured:**",
        ["the six Level 1 problems (defined in stage 5);",
         "wire length, bends and area;",
         "**SYM** and **GRP** faults: matched pairs not on one row or half circuits crossed; a device inside "
         "another stage's region. They are correctness: **no gate ever lets them grow**;",
         "symmetry and grouping quality: the share of SYM and GRP items met, pairs off their group's axis, "
         "stages whose regions overlap;",
         "congestion (RUDY-style: nets through each 4 x 4 tile) and routing complexity (wire length over the "
         "Manhattan distance of each wire's ends, the half-perimeter bound)."],
        "**Recommendations:** each problem as an item with its names and place, plus hints that are not counted:",
        ["long wires and jogs (a bend caused only by a small pin offset);",
         "the IC/PCB heuristics: congested tiles, nets that take a long way round, symmetry violations, "
         "inefficient grouping. Both L1 agents get them with the other recommendations (stage 5)."],
        "**Still to do:** net labels applied by the router (today only L2's LABELIZE edit adds them).",
    ])

    # ---------------------------------------------------------------- stage 5: L1
    heading(doc, "5. L1 layout optimization agent (Alessio) · done", 1)
    proposal(doc, "the agent gets the layout, picture, metrics, structure and recommendations; it proposes "
                  "position and orientation changes; each update is re-routed and re-evaluated until the targets "
                  "are met or the iteration limit is reached.")
    bullets(doc, [
        "**Edit language** (agents/dsl): 15 typed operators, strictly parsed. L1 uses the 11 geometric ones: "
        "MOVE, ALIGN, MIRROR, FLIP, ROTATE, SWAP, REORDER, ORDER_STAGES, STACK, PLACE_BIAS, SPACE. None of "
        "them can change a pin's net.",
        "**Loop** (agents/l1/loop.py): propose, apply, route (4), verify (6), gate. The code-only loop is a "
        "best-improvement local search: in each iteration it keeps the accepted candidate with the fewest "
        "problems.",
    ])
    label(doc, "**Agents: 3, interchangeable (one runs per circuit)**", 1)
    table(doc, ["Agent", "Who decides", "Run on"], [
        ["**Code-only** (l1/rule_agent.py)",
         "Code. Each pass: REORDER on every symmetry group and stage, then fixed local edits for the verifier's "
         "shorts first, then each problem and stage 4 hint (move a port, part, pair, row or stage; flip a part; "
         "straighten a jog)", "All 189, proto20"],
        ["**Claude proposer** (l1/model_agent.py)",
         "Claude proposes up to 3 edit batches per iteration from the picture, the numbers and the reasons "
         "earlier candidates were refused; the code loop applies, gates and keeps", "3 circuits"],
        ["**Claude with tools** (l1/claude_agent.py, workbench.py, mcp_server.py)",
         "Claude decides what to try, keep or undo, and when to stop, through 7 tools: look, picture, "
         "try_edits, keep, revert, netlist, finish; one isolated session per circuit, replayable", "proto20"],
    ], [1.85, 3.95, 0.9])
    label(doc, "**L1 rules: the problems and their weights**", 1)
    table(doc, ["Problem", "Weight", "Counted when"], [
        ["Overlap", "4", "Two parts' boxes overlap"],
        ["Wire through a part", "3", "A wire passes through the inside of a part's box"],
        ["Nets touching", "3", "Wires of two nets touch or share a stretch (it reads as one connection)"],
        ["Name tag on a pin", "2", "A port or label sits on another net's pin or tag"],
        ["Crossing", "1", "Wires of two nets cross, not at an end of either"],
        ["Name in the way", "1", "A name closer than 0.15 to the drawing, or 0.5 to another name"],
    ], [1.6, 0.6, 4.5])
    label(doc, "**L1 rules: the gate (what an edit must meet to be kept)**", 1)
    bullets(doc, [
        "**Code-only:** all of these must hold:",
        ["correct: no net drawn in pieces, no more shorts, SYM and GRP not more;",
         "the placement's rows, columns and edge ports are kept;",
         "fewer shorts (stage 6), or else fewer weighted problems, or else as many problems with length, "
         "bends, area, congested tiles and the detour ratio lower on average (stage 4);",
         "length, bends and area each within 25% of the start;",
         "the Level 2 score at most 0.02 below the start."],
        "**What it works on first (code-only):** the verifier's shorts with its hint (which part to move, "
        "moved alone or with its whole row or column), then the problems, then stage 4's hints.",
        "**Claude with tools:** correct and geometric only; everything else is Claude's decision.",
        "**Stops:** no problem left, nothing new to try, or the limit (code: 150 iterations; Claude: 60 tries).",
    ])
    label(doc, f"**Results on proto20**", 1)
    table(doc, ["", "Placed", "Code-only", "Claude L1"], [
        ["Weighted problems", f"{N['placed']:g}", f"{N['l1']:g}", f"{N['claude']:g}"],
        ["Of which crossings", f"{N['cross'][0]:g}", f"{N['cross'][1]:g}", f"{N['cross'][2]:g}"],
        ["Circuits with no problem", str(N["clean"][0]), str(N["clean"][1]), str(N["clean"][2])],
        ["Shorts left (stage 6)", f"{N['shorts'][0]:g}", f"{N['shorts'][1]:g}", f"{N['shorts'][2]:g}"],
        ["Netlist read back matches", f"{N['match'][0]} / {N['n']}", f"{N['match'][1]} / {N['n']}",
         f"{N['match'][2]} / {N['n']}"],
        ["Congested tiles (stage 4)", f"{N['crowd'][0]:g}", f"{N['crowd'][1]:g}", f"{N['crowd'][2]:g}"],
    ], [2.3, 1.4, 1.5, 1.5])
    bullets(doc, [
        "**Claude's** look tool gives it the same as the code-only agent: the verifier's shorts first, the "
        "problems, stage 4's hints, and congested tiles and the detour ratio in its numbers.",
        f"Claude kept the placement's grid on {N['grid']} of {N['n']}; its sessions cost about ${N['cost']:.2f} "
        "(Claude Code's estimate, on the subscription).",
        "**Still to do:** wiring edits (net labels, wire shape); calibrating the score's weights against the judge.",
    ])

    # ---------------------------------------------------------------- stage 6
    heading(doc, "6. Verification (Zhaoting) · done", 1)
    proposal(doc, "rebuild a netlist from the routed schematic and match it with the original (typed, "
                  "pin-aware); compare metrics with the baseline to accept or refuse; return failures to the "
                  "active stage; fall back to the baseline after repeated failures.")
    bullets(doc, [
        "**Components:** agents/verify/: extract.py (the read-back), match.py (the typed match), verifier.py "
        "(both together, the metric comparison, the fallback). MockEnv.verify calls them, and every gate and "
        "Claude's netlist tool use that.",
        "**Algorithms:**",
        ["**union-find** over the drawing's geometry: a wire joins every point on it; points that coincide "
         "join; one written name is one net; a crossing without a dot joins nothing. The result is then "
         "compared with the original pin by pin;",
         "**VF2 graph matching**, typed and pin-aware: device types and terminal roles are kept (drain is not "
         "source, + is not -; only R, C and L ends swap), and no name is trusted. The two checks must agree."],
        "**Output:** each short, open or missing device, with its place, the stage to blame (placement, routing "
        "or names) and a hint, grouped by stage as feedback for the active agent stage; which Level 1 metrics "
        "are worse than the baseline or the previous iteration.",
        "**Fallback** (agents/pipeline.py): an agent stage's output that breaks connectivity or adds shorts is "
        "replaced by the stage's input, and by the baseline after 3 failures in a row. The gates refuse such "
        "candidates already, so no fallback has happened.",
        f"**Result:** read-back matches on {N['match'][0]} / {N['match'][1]} / {N['match'][2]} of {N['n']} "
        "(placed, code-only, Claude); it found shorts in 3 placements that the old per-net check passed. The "
        "graph match agrees on all 20, recognises every circuit with all its names changed, and refuses every "
        "copy with a drain and source swapped.",
    ])

    # ---------------------------------------------------------------- stage 7: L2
    heading(doc, "7. L2 critic + refiner (Alessio) · done; model versions tried on 3 circuits", 1)
    proposal(doc, "a multimodal critic scores the verified schematic against a rubric from textbook "
                  "conventions; the refiner updates layout.json; each refinement is re-routed, re-verified and "
                  "re-scored.")
    bullets(doc, [
        "**Loop** (agents/loop/loop.py): critic, grounding filter, refiner, apply, route (4), verify (6), gate. "
        "The grounding filter drops critiques that name devices or nets the netlist does not have.",
        "It keeps the first accepted candidate, recomputes the critiques, and stops when none are left or "
        "progress stalls.",
        "**Edits:** all 15 operators: the geometric ones plus LABELIZE, NAME, SET_PORT_STYLE and SHOW_BODY.",
    ])
    label(doc, "**Agents: 3 roles, 5 agents (each role has a code version and a Claude version; the judge is "
              "Claude only)**", 1)
    table(doc, ["Role", "Code version", "Claude version"], [
        ["**Critic**", "RuleCritic: every SYM/GRP fault and rubric failure, ranked by weight times distance "
                       "from a perfect score",
         "VisionCritic: confirms or rejects each code finding on the picture; adds problems only a picture "
         "shows (R8, R10, the labelling parts of R7 and R9)"],
        ["**Refiner**", "RuleRefiner: candidate edits for one critique, from the current layout",
         "LLMRefiner: up to 3 edit batches for one critique, from exact pin positions (no picture)"],
        ["**Judge** (optional)", "None",
         "PairwiseJudge: which of two pictures reads more like a textbook figure, asked in both orders"],
    ], [1.2, 2.55, 2.95])
    label(doc, "**L2 rules: the rubric (Level 2; each rule scored 0 to 1, the score is their weighted mean)**", 1)
    table(doc, ["Rule", "Convention", "Checked by"], [
        ["R1", "Supply on top, ground at the bottom", "Code"],
        ["R2", "MOS upright: PMOS source up, NMOS source down", "Code"],
        ["R3", "Signal left to right; inputs left, outputs right; differential ports mirrored", "Code"],
        ["R4", "Matched structures symmetric about one axis (gates outward, tail centred)", "Code"],
        ["R5", "Stages ordered left to right, side by side", "Code"],
        ["R6", "Each branch stacked as one column", "Code"],
        ["R7", "Bias and other auxiliary circuits grouped on one side", "Code + vision"],
        ["R8", "Feedback drawn as a visible return path", "Vision"],
        ["R9", "Distant nets as labels; key internal nodes named", "Code + vision"],
        ["R10", "Looks like a textbook figure", "Vision (pairwise)"],
        ["R11", "Devices on one bias line share a row", "Code"],
        ["R12", "Junction dots at T joins, no four-way joins, crossings without dots", "Code"],
        ["R13", "Compact: area, spacing, no wire across empty sheet", "Code"],
        ["R14", "Port styles: open circle for signals, filled dot for bias", "Code"],
        ["R15", "Body drawn only when it is not on its rail", "Code"],
    ], [0.55, 4.85, 1.3])
    label(doc, "**L2 rules: the gate**", 1)
    bullets(doc, [
        "**Must hold:**",
        ["correct;",
         "SYM and GRP not more;",
         "no Level 1 problem count above the L1 drawing's;",
         "length, bends and area within 10% of the L1 drawing's."],
        "**And it improves:**",
        ["fewer SYM or GRP faults, otherwise",
         "a higher rubric score, otherwise",
         "(with the judge on) the rubric is not lower and the judge prefers the candidate in both orders."],
        f"**Results:**",
        [f"on proto20 (code versions), the rubric goes {N['rub'][1]:.3f} to {N['rub'][2]:.3f} after L2, with "
         f"Level 1 unchanged ({N['l1']:g} to {N['l2']:g});",
         "on copies broken on purpose, 961 of 1,006 are repaired;",
         "the judge picks the unbroken drawing in 28 of 28 known-answer pairs."],
        "**Still to do:** the rubric weights; the Claude versions on more circuits.",
    ])

    # ---------------------------------------------------------------- stage 8
    heading(doc, "8. Final rendering (Yaohui) · done", 1)
    proposal(doc, "after L2 converges and verification passes, Schemdraw draws the publication-style SVG.")
    bullets(doc, [
        "**Component:** MockEnv.render: matplotlib with textbook symbols (agents/loop/symbols.py); a junction "
        "dot at every join and none at crossings; names where text_place puts them.",
        "**Still to do:** the Schemdraw SVG renderer.",
    ])

    # ---------------------------------------------------------------- agents together
    heading(doc, "How the agents are tied together", 1)
    figure(doc, figs[1], 6.3, "Figure 2. L1 and L2 agents, the shared deterministic tools they all go "
           "through, and the gates.")
    bullets(doc, [
        "**Count:** L1 has 3 agents and one runs per circuit. L2 has 5: 2 critics, 2 refiners and a judge. The "
        "default run is code only: the code-only L1, then RuleCritic and RuleRefiner, with no judge.",
        "**In sequence:** the best L1 drawing is L2's starting point, and the L2 gate never lets a Level 1 "
        "problem count rise above it. L2 therefore cannot undo L1's work, and L1 never sees the rubric's "
        "conventions except through its 0.02 limit.",
        "**Agents only propose:** every candidate goes through the same deterministic tools: the edit "
        "language's strict parse and apply, REORDER (barycentric sweeps), the router (Kruskal, then an L shape "
        "or the Lee maze with A*), name placement, the metrics and recommendations, the read-back "
        "(union-find) and, in L2, the rubric checks.",
        "**Gates are code:** an agent never keeps its own edit. A refused candidate goes back with the reason "
        "(L1), or the next candidate is tried (L2). Claude with tools is the only agent the gate leaves free, "
        "and only on everything except correctness.",
    ])

    # ---------------------------------------------------------------- new requirement
    heading(doc, "New requirement: learning rules from the originals · not started", 1)
    para(doc, "From the professor (2 December 2026): the model should learn new drawing rules by itself, by "
              "comparing our final schematics with the original figures. This needs a training set for "
              "extracting the rules and a test set the model never sees, for testing them.", 2)
    bullets(doc, [
        "**Training set (rule extraction):** the circuits the model may look at: our final drawing, the "
        "original figure, and the differences between them.",
        "**Test set (held out):** never shown to the model: no picture, netlist or result of a test circuit in "
        "any prompt. It is used only to check the learned rules.",
        "**Similar characteristics:** both sets have the same mix of difficulty tiers, circuit families (op "
        "amps and OTAs, comparators, basic amplifiers, bandgaps, oscillators, RF, mirrors and bias), books "
        "and device counts.",
        "**Different schematics:** no circuit is in both sets, not even the same circuit drawn in another "
        "book. This is checked by graph matching of the netlists (agents/eval/netlist_match.py).",
        "**Circuits already used count as training:** the 20 prototyping circuits, and every circuit the "
        "placement rules were tuned on by hand, go on the training side, because the code has already been "
        "adapted to them.",
        "**A learned rule** is a written convention plus a code check or placement rule, with the training "
        "circuits it came from. It is kept only if, on the test set, it brings our drawings closer to the "
        "originals without breaking correctness (connectivity, SYM, GRP).",
        "**Enforced by code:** the split is a file, and the code that builds prompts refuses any test-set "
        "circuit.",
    ])

    # ---------------------------------------------------------------- evaluation
    heading(doc, "Evaluation plan: where each item stands", 1)
    bullets(doc, [
        f"**Correctness:**",
        [f"generation succeeds on {N['n']} of {N['n']} (and on all 189 placed);",
         f"connectivity holds at every stage; the exact read-back matches on {N['match'][0]} / {N['match'][1]} / "
         f"{N['match'][2]} (placed, code-only, Claude);",
         "fallback rate 0;",
         f"agent improvement rate: {N['imp'][0]} (code-only) and {N['imp'][1]} (Claude) of the {N['had']} "
         "circuits that had problems;",
         f"average improvement: weighted problems {N['placed']:g} to {N['l1']:g} "
         f"({(N['l1'] / N['placed'] - 1) * 100:.0f}%) and to {N['claude']:g} "
         f"({(N['claude'] / N['placed'] - 1) * 100:.0f}%)."],
        "**Level 1 readability:** every listed metric is measured (crossings, overlaps, wires through symbols, "
        "label overlaps, length, bends, area), plus nets touching and names in the way. Symmetry preservation: "
        "0 SYM faults at every stage.",
        f"**Level 2 quality:**",
        [f"rubric {N['rub'][0]:.3f} placed, {N['rub'][1]:.3f} after L1 and {N['rub'][2]:.3f} after L2 "
         f"(Claude L1: {N['rub'][3]:.3f});",
         f"the textbook figures, measured the same way, score {N['rub'][4]:.3f}, with {N['gallery']:g} weighted "
         f"problems and {N['gsym'][0]} SYM / {N['gsym'][1]} GRP faults (the textbooks break these too);",
         "the judge's reliability check passes 28 / 28;",
         "**the human A/B rating study has not started.**"],
        "**Benchmark dataset:** 189 circuits, all human-made netlists with their figures, each SPICE file "
        "checked with ngspice:",
        ["verified93: 41 easy, 40 medium, 12 hard; site-checked;",
         "razavi_cmos96: Razavi's CMOS textbook figures, with page numbers."],
    ])

    heading(doc, "Next", 1)
    bullets(doc, [
        "Stage 8: the publication-style Schemdraw SVG renderer.",
        "L1: wiring edits; the code-only search offered to Claude as one more tool.",
        "L2: rubric weights; the Claude critic, refiner and judge on the 20; the human A/B study.",
        "Rule learning: build the training/test split first, then the agent that proposes rules from the "
        "training differences, then the test that keeps or drops each rule.",
    ])

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    try:
        doc.save(out)
    except PermissionError:
        out = out.with_name(out.stem + "_new" + out.suffix)
        doc.save(out)
    print(out)


if __name__ == "__main__":
    main()
