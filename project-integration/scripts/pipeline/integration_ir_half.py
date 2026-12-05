"""Item 4 (real end-to-end run), first half: up to the IR-layer acceptance check.

members/Zhaoting-Zhou/notes/SHARED_WORK_CN.md item 4 is run in two halves. This is the first:

  SPICE -> netlist_ir parser (0.2 truth) -> adapter (agents/ir.py Netlist)
        -> Alessio's structure analysis (agents/rubric/structure_lite) and placement (agents/place)
        -> routing: MockEnv.route (Alessio's stand-in; Yaohui's router + SchemdrawEnv come in the
           second half, after his Y3 passes the shared fixtures)
        -> export step: a net's overlapping collinear pieces merged (agents/export.py)
        -> acceptance IR layer against the ORIGINAL 0.2 document (no SVG yet)

    python scripts/pipeline/integration_ir_half.py                       # ag-1605 + every v1-drawable sample
    python scripts/pipeline/integration_ir_half.py PATH.spi [--top NAME]

Writes results/runs/integration_ir/<name>/{netlist.json, netlist.ir.json, structure.json, layout.routed.json,
layout.json (exported), acceptance.routed.json, acceptance.json} and results/runs/integration_ir/summary.json.
--out DIR writes there instead; results/runs/integration_ir/ is committed, so trial runs should use a
git-ignored folder such as results/runs/test_integration_ir (ISSUES_CN I-08).
No model calls.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents.ir import save_json  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.pipeline import run_from_spice  # noqa: E402
from netlist_ir import ParseError  # noqa: E402
from netlist_ir.adapter import AdapterError  # noqa: E402

SAMPLES = ROOT / "tests" / "data" / "netlist_ir" / "samples"
MAIN = SAMPLES / "ag-1605.spi"     # .subckt + a user subckt instance (X1 opamp) + .global + 4-pin XM + XQ
OUT = ROOT / "results" / "runs" / "integration_ir"


def run_one(path: Path, top: str | None = None, root: Path = OUT) -> dict:
    out = root / path.stem
    try:
        r = run_from_spice(path, MockEnv(), top=top)
    except (ParseError, AdapterError) as e:
        return {"circuit": path.stem, "result": "refused", "reason": str(e)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "netlist.json").write_text(json.dumps(r.truth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    save_json(r.netlist, out / "netlist.ir.json")
    save_json(r.pipeline.structure, out / "structure.json")
    save_json(r.pipeline.layout, out / "layout.routed.json")      # the router's output
    save_json(r.exported, out / "layout.json")                     # after the export step
    from acceptance.convert import verify_layout
    raw = verify_layout(r.truth, r.pipeline.layout, n=r.netlist)   # for comparison: before export
    (out / "acceptance.routed.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n",
                                                encoding="utf-8")
    (out / "acceptance.json").write_text(json.dumps(r.acceptance, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    rep = r.acceptance
    stage6 = r.pipeline.verification["placed"]
    return {
        "circuit": path.stem, "result": rep["ir_status"],
        "devices": len(r.truth["devices"]), "nets": len(r.truth["nets"]),
        "hierarchy": [i.path for i in r.netlist.hierarchy],
        "bodies_drawn": sum(1 for p in r.pipeline.layout.placements if p.show_body),
        "ir_metrics": rep["metrics"]["ir"],
        "errors": sorted({d["kind"] for d in rep["diffs"] if d["severity"] == "error"}),
        "error_count": sum(d["severity"] == "error" for d in rep["diffs"]),
        "warnings": sorted({d["kind"] for d in rep["diffs"] if d["severity"] == "warning"}),
        "agents_verify": {"ok": stage6.ok, "exact": stage6.exact, "shorts": stage6.shorts},
        "overlaps_merged": r.overlaps_merged,
        "before_export": {"ir_status": raw["ir_status"],
                          "errors": sorted({d["kind"] for d in raw["diffs"] if d["severity"] == "error"})},
        "summary": rep["summary"].splitlines()[0],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("netlist", nargs="?")
    ap.add_argument("--top")
    ap.add_argument("--out", type=Path, default=OUT,
                    help="output folder (default: the committed results/runs/integration_ir; for a trial run use a git-ignored one, e.g. results/runs/test_integration_ir)")
    a = ap.parse_args(argv)
    paths = [Path(a.netlist)] if a.netlist else [MAIN] + [p for p in sorted(SAMPLES.glob("*.spi")) if p != MAIN]
    rows = [run_one(p, a.top, a.out) for p in paths]
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "summary.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in rows:
        print(f"{r['circuit']:12s} {r['result']:8s} {r.get('summary') or r.get('reason')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
