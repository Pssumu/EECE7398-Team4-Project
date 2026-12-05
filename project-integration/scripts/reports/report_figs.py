"""
The two diagrams of the status report (scripts/reports/make_status_report.py):

    python scripts/reports/report_figs.py     -> results/report_figs/pipeline.png, results/report_figs/agents.png

1. pipeline.png: the proposal's 8 stages, the data passed between them, and the deterministic
   algorithms each stage runs; the L1 and L2 loops go back through stages 4 and 6.
2. agents.png: the L1 agents and the L2 critic, refiner and judge, the shared deterministic tool
   chain they all go through, and the gates.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "report_figs"

DET, DET_EDGE = "#E3EBF5", "#4A6A90"        # deterministic code
AGT, AGT_EDGE = "#FCE9D4", "#C0782A"        # agents
STUB = "#F2F2F2"                            # stand-in for a teammate's module
TXT = "#1F2A36"
MUTED = "#5B6670"


def box(ax, x, y, w, h, text, fill=DET, edge=DET_EDGE, size=8.5, bold=False, ls="-", ha="center", color=TXT):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06", fc=fill, ec=edge,
                                lw=1.1, ls=ls))
    tx = x + w / 2 if ha == "center" else x + 0.08
    ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=size, color=color,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, a, b, text=None, rad=0.0, color=MUTED, size=7.5, toff=(0.06, 0), lw=1.1, style="-|>"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=9, color=color, lw=lw,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1))
    if text:
        ax.text((a[0] + b[0]) / 2 + toff[0], (a[1] + b[1]) / 2 + toff[1], text, fontsize=size, color=color,
                ha="left", va="center", style="italic")


def pipeline() -> Path:
    W, H = 7.85, 7.7
    fig, ax = plt.subplots(figsize=(W, H))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    # drawn in the order the data flows: every drawing is routed (4) and verified (6) before a gate sees it
    stages = [
        ("1  Netlist parsing", "", "Line parser for SPICE (M, Q, D, R, C, L, V, I, X, .subckt);\n"
         "an unknown element stops with an error, never dropped"),
        ("2  Structure analysis", "", "Typed device-net graph  ·  VF2 subgraph matching (block library)\n"
         "Connected components (coupled groups)  ·  BFS layering (stages)\n"
         "Fixed-point symmetry growth from each pair"),
        ("3  Initial placement", "", "Plan, then grid  ·  BFS rows from the supply along current paths\n"
         "Greedy chain building (columns)  ·  barycentric sweeps (order)\n"
         "Placement rules: rows, columns, symmetric blocks, ports, ..."),
        ("4  Routing + evaluation", "", "Kruskal (which points to join)  ·  L shape, else Lee maze + A*\n"
         "Greedy name placement  ·  Level 1 metrics  ·  SYM / GRP faults\n"
         "Recommendations: each problem with its names and place"),
        ("6  Verification", "", "Union-find over the drawing's geometry: netlist read back,\n"
         "matched pin by pin: short / open / missing, with a hint"),
        ("5  L1 agent", "agent", "3 interchangeable agents, edits in the edit language;\n"
         "best-improvement local search under the L1 gate"),
        ("7  L2 critic + refiner", "agent", "Rubric R1-R15 (code checks + vision): critic -> refiner\n"
         "-> optional pairwise judge, under the L2 gate"),
        ("8  Final rendering", "", "Textbook symbols, junction dots, names placed by code;\n"
         "PNG or SVG (Schemdraw still to do)"),
    ]
    data = ["netlist.json", "structure.json", "layout.json", "routed layout, metrics, recommendations",
            "verified drawing", "L1 drawing", "L2 drawing"]
    x0, sw = 1.25, 2.05
    ax_, aw = x0 + sw + 0.15, 4.35
    top, rh, gap = H - 0.1, 0.62, 0.28
    ys = []
    for k, (name, kind, algos) in enumerate(stages):
        y = top - (k + 1) * rh - k * gap
        ys.append(y)
        agent = kind == "agent"
        fill = AGT if agent else (STUB if kind == "stand-in" else DET)
        edge = AGT_EDGE if agent else DET_EDGE
        box(ax, x0, y, sw, rh, name + ("\n(stand-in)" if kind == "stand-in" else ""), fill, edge, 8.2, True,
            ls="--" if kind == "stand-in" else "-")
        box(ax, ax_, y, aw, rh, algos, "white", edge, 7.0, ha="left")
        ax.plot([x0 + sw, ax_], [y + rh / 2] * 2, color="#9AA5B1", lw=0.8)
        if k < len(stages) - 1:
            arrow(ax, (x0 + sw / 2, y), (x0 + sw / 2, y - gap), data[k], toff=(0.06, 0), size=7.2)
    # the two loops: each candidate goes back to 4 (re-route, measure), then 6 (verify), then the gate
    y4 = ys[3]
    for yy, xl, dy in ((ys[5], x0 - 0.15, 0.2), (ys[6], x0 - 0.32, 0.42)):
        a, b = yy + rh / 2, y4 + dy
        ax.plot([x0, xl, xl], [a, a, b], color=AGT_EDGE, lw=1.2)
        arrow(ax, (xl, b), (x0, b), color=AGT_EDGE, lw=1.2)
    ax.text(0.0, (ys[4] + ys[5]) / 2 + 0.3, "each candidate\nedit goes back:\nre-routed (4),\nverified (6),\n"
            "then gated", fontsize=6.4, color=AGT_EDGE, va="center")
    # legend
    ly = 0.0
    for k, (lab, f, e, ls) in enumerate((("deterministic code", DET, DET_EDGE, "-"),
                                         ("agent (code or Claude)", AGT, AGT_EDGE, "-"))):
        lx = (1.25, 3.6)[k]
        ax.add_patch(FancyBboxPatch((lx, ly), 0.26, 0.15, boxstyle="round,pad=0,rounding_size=0.03",
                                    fc=f, ec=e, lw=1, ls=ls))
        ax.text(lx + 0.33, ly + 0.075, lab, fontsize=7.2, va="center", color=TXT)
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "pipeline.png"
    fig.savefig(p, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p

def agents() -> Path:
    W, H = 7.9, 5.1
    fig, ax = plt.subplots(figsize=(W, H))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    # one box of shared deterministic tools in the middle
    tx, tw, ty0, ty1 = 2.75, 2.35, 0.6, 4.3
    ax.add_patch(FancyBboxPatch((tx, ty0), tw, ty1 - ty0, boxstyle="round,pad=0,rounding_size=0.06", fc=DET,
                                ec=DET_EDGE, lw=1.1))
    ax.text(tx + tw / 2, ty1 - 0.22, "Shared deterministic tools", ha="center", fontsize=8.4, fontweight="bold",
            color=DET_EDGE)
    tools = ["Edit language: strict parse, apply", "REORDER: barycentric sweeps",
             "Router: Kruskal, then L shape", "   or Lee maze with A*", "Names: greedy placement",
             "Level 1 metrics, SYM/GRP faults", "Recommendations", "Netlist read-back: union-find",
             "Rubric R1-R15 code checks", "Picture (renderer)"]
    for k, t in enumerate(tools):
        ax.text(tx + 0.12, ty1 - 0.55 - k * 0.315, t, fontsize=7.1, color=TXT, va="center")
    # L1 lane
    ax.text(0.1, 4.82, "L1 (stage 5): 3 agents, one runs per circuit", fontsize=8.6, fontweight="bold",
            color=AGT_EDGE)
    l1 = [("Code-only agent\n(fixed candidate lists)", 3.85, 0.5), ("Claude proposer\n(up to 3 batches a turn)", 3.2, 0.5),
          ("Claude with 7 tools\n(decides what to try,\nkeep, and when to stop)", 2.35, 0.7)]
    for t, y, h in l1:
        box(ax, 0.1, y, 2.0, h, t, AGT, AGT_EDGE, 7.3)
    gx, gw = 5.75, 2.1
    box(ax, gx, 2.95, gw, 1.15, "L1 gate (code)\ncorrect; fewer shorts, else\nfewer problems; grid kept\n"
        "(for Claude: correct only)", "white", DET_EDGE, 7.2)
    arrow(ax, (2.1, 3.45), (tx, 3.45))
    ax.text(2.14, 3.52, "candidate\nedits", fontsize=6.9, color=MUTED, style="italic", va="bottom")
    arrow(ax, (tx + tw, 3.5), (gx, 3.5))
    ax.text(tx + tw + 0.04, 3.57, "numbers,\npicture", fontsize=6.9, color=MUTED, style="italic", va="bottom")
    ax.plot([gx + gw / 2, gx + gw / 2, 1.25], [4.1, 4.55, 4.55], color=MUTED, lw=1.1)
    arrow(ax, (1.25, 4.55), (1.25, 4.35))
    ax.text(3.0, 4.6, "kept, or refused with the reason", fontsize=6.9, color=MUTED, style="italic")
    # L1 -> L2
    arrow(ax, (gx + gw / 2, 2.95), (gx + gw / 2, 1.95), color=AGT_EDGE, lw=1.5)
    ax.text(gx + gw / 2 + 0.07, 2.45, "best L1 drawing\nstarts L2", fontsize=7, color=AGT_EDGE, style="italic",
            va="center")
    # L2 lane
    ax.text(0.1, 1.98, "L2 (stage 7): 3 roles, 5 agents", fontsize=8.6, fontweight="bold", color=AGT_EDGE)
    box(ax, 0.1, 1.0, 0.92, 0.8, "Critic\ncode rubric,\nor Claude\non the picture", AGT, AGT_EDGE, 6.9)
    box(ax, 1.16, 1.0, 0.94, 0.8, "Refiner\ncode rules,\nor Claude", AGT, AGT_EDGE, 6.9)
    arrow(ax, (1.02, 1.4), (1.16, 1.4))
    box(ax, gx, 0.85, gw, 1.1, "L2 gate (code)\ncorrect, Level 1 not worse\nthan after L1, and the\nrubric up "
        "(or the judge)", "white", DET_EDGE, 7.2)
    arrow(ax, (2.1, 1.4), (tx, 1.4))
    ax.text(2.14, 1.47, "candidate\nedits", fontsize=6.9, color=MUTED, style="italic", va="bottom")
    arrow(ax, (tx + tw, 1.4), (gx, 1.4))
    ax.text(tx + tw + 0.04, 1.47, "numbers,\nscores", fontsize=6.9, color=MUTED, style="italic", va="bottom")
    box(ax, gx, 0.0, gw, 0.6, "Judge (optional, Claude)\ntwo pictures, both orders", AGT, AGT_EDGE, 7.0)
    arrow(ax, (gx + gw / 2, 0.85), (gx + gw / 2, 0.6), style="<|-|>")
    ax.plot([gx, 5.42, 5.42, 0.56], [1.0, 1.0, 0.3, 0.3], color=MUTED, lw=1.1)
    arrow(ax, (0.56, 0.3), (0.56, 1.0))
    ax.text(0.75, 0.38, "kept: critiques recomputed; refused: next candidate", fontsize=6.9, color=MUTED,
            style="italic")
    p = OUT / "agents.png"
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p

if __name__ == "__main__":
    print(pipeline())
    print(agents())
