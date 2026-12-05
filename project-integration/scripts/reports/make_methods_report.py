"""
A two-page overview of the methods, stage by stage, in plain words: results/methods_report.docx.

    python scripts/reports/make_methods_report.py [OUT.docx]   (if the file is open in Word: OUT_new.docx)
No model calls; python-docx only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results" / "methods_report.docx"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)


def runs(par, text: str) -> None:
    """**bold** spans inside text."""
    for k, part in enumerate(re.split(r"\*\*", text)):
        if part:
            par.add_run(part).bold = k % 2 == 1


def para(doc, text: str, space_after: int = 3):
    p = doc.add_paragraph()
    runs(p, text)
    p.paragraph_format.space_after = Pt(space_after)
    return p


def bullets(doc, items, level: int = 0) -> None:
    for it in items:
        if isinstance(it, list):
            bullets(doc, it, level + 1)
            continue
        p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
        runs(p, it)
        p.paragraph_format.space_after = Pt(1)


def heading(doc, text: str, level: int) -> None:
    h = doc.add_heading(text, level=level)
    h.paragraph_format.space_before = Pt(7 if level == 1 else 4)
    h.paragraph_format.space_after = Pt(2)
    h.paragraph_format.keep_with_next = True


def shade(cell, hex_fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hex_fill)
    tcPr.append(sh)


def table(doc, head, rows, widths) -> None:
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for k, h in enumerate(head):
        c = t.rows[0].cells[k]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        shade(c, "DCE6F0")
    for row in rows:
        cells = t.add_row().cells
        for k, v in enumerate(row):
            cells[k].text = ""
            runs(cells[k].paragraphs[0], v)
    for j, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
        for k, w in enumerate(widths):
            row.cells[k].width = Inches(w)
            for p in row.cells[k].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.keep_with_next = j < len(t.rows) - 1      # the table stays on one page
                for r in p.runs:
                    r.font.size = Pt(9)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def main() -> None:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Inches(0.85))
    sec.top_margin = sec.bottom_margin = Inches(0.7)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    for name, size in (("Title", 17), ("Heading 1", 12.5), ("Heading 2", 11)):
        s = doc.styles[name]
        s.font.name, s.font.size, s.font.color.rgb = "Calibri", Pt(size), ACCENT
        s.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")

    t = doc.add_paragraph(style="Title")
    t.add_run("Netlist to Schematic: the Methods in Brief")
    t.paragraph_format.space_after = Pt(2)
    sub = doc.add_paragraph()
    r = sub.add_run("Team 4, EECE 7398 · how each stage works, in plain words · 2 December 2026")
    r.italic = True
    sub.paragraph_format.space_after = Pt(4)

    para(doc, "The pipeline turns a SPICE netlist into a schematic drawing. Fixed code does everything that "
              "follows a rule: reading the circuit, placing it, wiring it, measuring it and checking it. Agents "
              "improve the drawing in two stages (L1: a clean drawing; L2: textbook conventions). An agent only "
              "proposes edits; the code applies them, redraws the wires, and a gate decides whether to keep them.")

    heading(doc, "1. Reading the circuit (stages 1 and 2)", 1)
    para(doc, "The SPICE netlist becomes devices with each pin on a named net, then a graph of devices and nets with "
              "each link labelled by the pin's role (drain, gate, source). Matching small template graphs finds the "
              "building blocks (differential, cross-coupled and split pairs, cascodes, mirrors); following the "
              "signal from the inputs gives the stages; symmetry grows out from each pair; clocked transistors that "
              "carry the signal are switches. Every later stage reads this structure.")

    heading(doc, "2. Placing the parts (stage 3)", 1)
    para(doc, "A plan with no coordinates (each part's column and row, which way each gate faces, where each port "
              "goes), then the plan on the grid, after AMSchem. It is layered graph drawing in Sugiyama's sense: "
              "rows are layers, columns are ordered within them, with the textbook conventions as rules (section 7).")

    heading(doc, "3. Wiring and measuring (stage 4)", 1)
    para(doc, "The router joins each net's pins by straight L shapes where nothing is in the way, otherwise by a maze "
              "search that never goes through a part or along another net's wire (a crossing costs 1, a bend 0.4, a "
              "unit of length 0.1); wires stay between the rails. **Level 1** counts readability problems, each with "
              "its place: parts overlapping, wires through parts, nets touching, tags on another net's pin, "
              "crossings, names in the way, then length, bends and area. **Level 2** is the rubric (section 7).")

    heading(doc, "4. The agent loop (stages 5 and 7)", 1)
    para(doc, "An agent only proposes; code applies, measures and decides.", 2)
    table(doc, ["Part", "What it is"], [
        ["**Observation**", "The drawing, its metrics and problem list, the structure, the rubric scores"],
        ["**Proposer (the agent)**", "Batches of edits in a small edit language: MOVE, ALIGN, MIRROR, FLIP, ROTATE, "
         "SWAP, REORDER, STACK, ..."],
        ["**Tools**", "Code that turns an edit into a new drawing: the edit with its checks, the column ordering "
         "(REORDER), the router, the metrics, the rubric, the netlist read-back"],
        ["**Gate**", "Code that decides whether a candidate is kept (section 7); a refused one goes back with the reason"],
        ["**Memory**", "The best drawing so far, and what was refused and why"],
    ], [1.6, 5.1])
    bullets(doc, [
        "**L1, code-only agent:** each pass tries REORDER on every symmetry group and stage, then works through the "
        "problems one at a time (move a port, a part, a pair or a stage, flip a part, line up two parts).",
        "**L1, Claude as the agent:** Claude runs the stage with seven tools (look, picture, try edits on a copy, "
        "keep, go back, read the netlist back, finish) and decides what to try, keep and when to stop. Each session "
        "is isolated and saved, so it replays exactly.",
        "**L2 (all edits, including names and port styles):** a critic lists the broken rules (the rubric checks, or "
        "Claude reading the picture), a refiner turns each into edits (code rules or Claude), and an optional judge "
        "(Claude) compares the old and new pictures in both orders.",
    ])

    heading(doc, "5. Checking the drawing against the netlist (stage 6)", 1)
    para(doc, "The netlist is read back from the drawing by geometry alone, as a person reads it (a wire joins "
              "everything on it, a crossing without a junction joins nothing, one written name is one net), and "
              "matched pin by pin. A **short** (two nets drawn as one), an **open** (a net in pieces) or a "
              "**missing** device is reported with its place and the stage to change: placement, routing or names. "
              "Every gate uses it, and so does Claude's netlist tool; it found shorts in 3 of the 20 placements "
              "that the old per-net check passed.")

    heading(doc, "6. Deterministic algorithms", 1)
    para(doc, "The classical algorithms the code uses; the agents call them as tools and never replace them.")
    table(doc, ["Algorithm", "Where", "What it does here"], [
        ["Subgraph matching (VF2)", "Stage 2", "Finds each block template (pair, mirror, cascode) in the device-net graph"],
        ["Connected components", "Stage 2", "Coupled groups: devices joined through drain/source nets"],
        ["Breadth-first layering", "Stages 2, 3", "Stages from the inputs; rows from the supply along current paths"],
        ["Fixed-point iteration", "Stage 2", "Symmetry growth: repeat the joining rules until no pair joins"],
        ["Greedy chain building", "Stage 3", "Columns: each part hangs under the part that feeds it"],
        ["Barycentric sweeps (Sugiyama)", "Stage 3, L1", "Crossing reduction: a column moves to the mean of what it connects to"],
        ["Minimum spanning tree (Kruskal)", "Stage 4", "Which pins of a net are joined to which, shortest links first"],
        ["L shapes, then Lee maze + A*", "Stage 4", "Cheapest horizontal-and-vertical path around parts"],
        ["Greedy label placement", "Stages 4, 8", "Each name takes its first spot clear of wires, symbols and names"],
        ["Union-find", "Stage 6", "Netlist read-back: everything touching is merged into one net"],
        ["Best-improvement local search", "Stages 5, 7", "Code-only agents: keep the best candidate the gate accepts, repeat"],
    ], [2.0, 0.85, 3.85])

    heading(doc, "7. The rules", 1)
    para(doc, "**Placement (stage 3) and the rubric rule (Level 2, scored 0 to 1) that checks the result**", 1)
    table(doc, ["Rule", "What it does", "Rubric"], [
        ["Rows", "By distance from the supply along current paths: PMOS above NMOS, ground parts at the bottom, "
                 "current sources on one bias line in one row; rails beyond the top and bottom rows", "R1, R11"],
        ["Columns", "Bias devices, then stage 1, 2, ...; series devices stacked in one column", "R5, R6, R7, GRP"],
        ["Symmetric blocks", "One half and its mirror image, tails on the axis; a fully differential circuit as one block", "R4, SYM"],
        ["Symbols", "Transistors upright, PMOS source up; body drawn only when not on its rail; two-terminal "
                    "parts vertical, supply end up, never in a transistor's place in a branch", "R2, R15"],
        ["Ports", "3 units out from their pin; inputs and bias left, outputs right, a differential pair's ports "
                  "on their own sides; open circles for signals, filled dots for bias", "R3, R14"],
        ["Gates", "Outward for a differential pair; inward for mirrors and cross-coupled pairs", "–"],
        ["Switches", "Clocked switches lie flat in the signal line, gate toward the clock", "–"],
        ["Straight lines", "Shunt parts on the line they hang from; parallel parts aligned; coupling parts between "
                           "what they join", "– (bends)"],
    ], [1.3, 4.45, 0.95])
    para(doc, "**Rubric rules no placement rule makes** (they depend on the wiring, the names or the look): "
              "R8 feedback as a visible return path (vision), R9 distant nets as labels and key nodes named, "
              "R10 looks like a textbook figure (vision), R12 no four-way joins or ambiguous touches, "
              "R13 compact (area, spacing, no long wires).", 0)
    para(doc, "**Gates (what must hold for an edit to be kept)**", 1)
    table(doc, ["Gate", "Rules"], [
        ["L1, code-only agent", "No net in pieces, no more shorts, no new symmetry or grouping fault; the placement's rows, columns and edge ports kept; rubric at most 0.02 lower; fewer weighted problems (overlap 4, wire through a part or nets touching 3, tag on a pin 2, crossing or name in the way 1)"],
        ["L1, Claude", "Correctness only (as above) and geometric edits; everything else is Claude's decision"],
        ["L2", "As above for correctness; no Level 1 metric worse than after L1; the rubric rises (optionally, the judge agrees)"],
    ], [1.3, 5.4])

    para(doc, "**Rendering (stage 8)** is a stand-in picture with textbook symbols; the Schemdraw renderer is still "
              "to do.", 0)

    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    try:
        doc.save(out)
    except PermissionError:                     # open in Word: save beside it
        out = out.with_name(out.stem + "_new" + out.suffix)
        doc.save(out)
    print(out)


if __name__ == "__main__":
    main()
