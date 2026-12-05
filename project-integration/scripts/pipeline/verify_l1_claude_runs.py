"""
Independent check of Claude's L1 drawings: every final layout of one or more check_l1_claude runs is rebuilt
from its session (the kept edit chain, replayed on the same placement), exported, drawn as SVG, and run
through the formal final acceptance against the 0.2 truth of Zhaoting's parser (both layers: the layout's
connectivity and the SVG read back). This is not the stand-in verify of check_l1_claude.py (agents/verify),
which reads the layout with the agents' own reader.

    python scripts/pipeline/verify_l1_claude_runs.py NAME=SESSIONS_DIR [NAME=SESSIONS_DIR ...] [--out DIR]
        [--renderer formal|mock]

--renderer formal (default) draws the SVG with Yaohui's formal Schemdraw renderer
(members/Yeyaohui11/routing-schemdraw, SchemdrawEnv(formal_svg=True)) from the same exported layout, so the
SVG layer can be judged; mock draws it with the stand-in matplotlib renderer (the pictures of the review
pages), whose SVG is outside the subset the SVG layer reads (-> unverifiable).

SESSIONS_DIR holds <id>_session.json (runs/l1_claude_proto20/ or a repro folder's sessions/). Writes
<out>/verify_l1_claude_runs.json and, per run and circuit, the exported layout and the SVG that was checked.
No model calls.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

from acceptance.convert import verify_layout  # noqa: E402
from agents.eval import subsets  # noqa: E402
from agents.export import merge_overlaps  # noqa: E402
from agents.ir import save_json, to_dict  # noqa: E402
from agents.l1.workbench import replay  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402
from netlist_ir import parse_file  # noqa: E402
from netlist_ir.adapter import to_netlist  # noqa: E402


def check(spice: Path, session: Path, out: Path, drawer=None) -> dict:
    env = MockEnv()
    n = read_spice(spice)                                   # the netlist check_l1_claude.py works on
    truth = parse_file(spice)                               # the formal 0.2 truth
    a, b = to_dict(to_netlist(truth)), to_dict(n)
    same_netlist = {k: v for k, v in a.items() if k != "source_file"} == {k: v for k, v in b.items() if k != "source_file"}
    s = analyze(n)
    placed = place(n, s)
    sess = json.loads(session.read_text(encoding="utf-8"))
    final = replay(n, placed, s, env, sess["current"]["chain"])
    exported, merged = merge_overlaps(final)
    out.mkdir(parents=True, exist_ok=True)
    save_json(exported, out / "layout.json")
    svg_path = out / "drawing.svg"
    (drawer or env).render(n, exported, str(svg_path))
    rep = verify_layout(truth, exported, svg=svg_path.read_text(encoding="utf-8"), n=n)
    (out / "acceptance.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    stand_in = env.verify(n, final)
    return {"same_netlist_as_formal_parser": same_netlist,
            "ir_status": rep["ir_status"], "svg_status": rep["svg_status"],
            "errors": sorted({d["kind"] for d in rep["diffs"] if d["severity"] == "error"}),
            "warnings": sorted({d["kind"] for d in rep["diffs"] if d["severity"] == "warning"}),
            "stand_in_verify": {"ok": stand_in.ok, "exact": stand_in.exact, "shorts": stand_in.shorts},
            "overlaps_merged": merged, "summary": rep["summary"].splitlines()[0]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", help="NAME=SESSIONS_DIR")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "runs" / "verify_l1_claude_runs")
    ap.add_argument("--renderer", choices=["formal", "mock"], default="formal")
    a = ap.parse_args()
    drawer = None
    if a.renderer == "formal":
        sys.path.insert(1, str(ROOT.parent / "members" / "Yeyaohui11" / "routing-schemdraw"))
        from agents.ye_render import SchemdrawEnv  # Yaohui's SchemdrawEnv + the I-01 fix
        drawer = SchemdrawEnv(formal_svg=True)
    runs = dict(r.split("=", 1) for r in a.runs)
    rows = []
    for index, rec in subsets.circuits("proto20"):
        spice = index.parent / rec["spice"]
        row = {"circuit": rec["id"]}
        for name, d in runs.items():
            row[name] = check(spice, Path(d) / f"{rec['id']}_session.json", a.out / name / rec["id"], drawer)
        rows.append(row)
        print(rec["id"].ljust(8), "  ".join(f"{k}: IR {row[k]['ir_status']} / SVG {row[k]['svg_status']}"
                                            for k in runs), flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "verify_l1_claude_runs.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n",
                                                      encoding="utf-8")


if __name__ == "__main__":
    main()
