"""
Step 6.3 of learning L2 rules from the originals (docs/L2_RULES_DISCUSSION_CN.md section 10.6): our
drawing next to the original textbook figure, for the pilot circuits whose netlist draws the same
circuit as the figure.

    python scripts/datasets/rule_pair_compare.py [--ids ag-569 ...]
        -> datasets/rule_pool/pairs/ag-N/          formal delivery (deliver_schematic.py --optimize)
           datasets/rule_pool/pairs/ag-N_pair.png  original (left) | ours (right)
           datasets/rule_pool/pairs/index.csv      which circuits were drawn, and how delivery went

Comparable: the site verdict is "match" or none, or "notation" in a category that keeps the drawn
circuit (Source as port, Naming, Optional part), the same test as the test set's candidates. "Block
omitted / expanded", "error" verdicts are left out: the figure then shows other blocks or other
connections than the netlist, so a difference would say nothing about placement.

Code-only agents (no model call), so a rerun gives the same drawings. Everything under pairs/
holds textbook screenshots or is drawn next to them, so it stays local (.gitignore); the
observations made by looking at the pairs go to induction/pairs.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import to_spice                                   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
POOL = ROOT / "datasets" / "rule_pool"
NETLISTS = ROOT / "datasets" / "sources" / "netlists"
OUT = POOL / "pairs"
DELIVER = ROOT / "scripts" / "delivery" / "deliver_schematic.py"


TEST_NOTATION = ("Source as port", "Naming", "Optional part")   # as rule_pool_fetch.py


def comparable(rec: dict) -> bool:
    return rec["spice_ok"] == "True" and (
        rec["verdict"] in ("match", "none")
        or (rec["verdict"] == "notation" and rec["notation_category"] in TEST_NOTATION))


def spice(cid: str, rec: dict) -> str:
    raw = (NETLISTS / f"{cid}.cir").read_text(encoding="utf-8")
    ports = (NETLISTS / f"{cid}.ports").read_text(encoding="utf-8").split()
    header = [f"* {cid}: {rec['name']}", f"* {rec['book']}, page {rec['page']}",
              "* AnalogGenie Dataset netlist (pinned revision), converted by scripts/datasets/to_spice.py."]
    return to_spice.to_spice(cid, to_spice.read_analoggenie(raw), ports, header)


def side_by_side(original: Path, ours: Path, path: Path) -> None:
    from PIL import Image
    a, b = Image.open(original).convert("RGB"), Image.open(ours).convert("RGB")
    h = 700
    a, b = (im.resize((round(im.width * h / im.height), h)) for im in (a, b))
    pair = Image.new("RGB", (a.width + b.width + 40, h), "white")
    pair.paste(a, (0, 0))
    pair.paste(b, (a.width + 40, 0))
    pair.save(path)


def svg_to_png(svg: Path, png: Path) -> None:
    import resvg_py                               # the rasterizer agents/formal_support.py uses
    png.write_bytes(resvg_py.svg_to_bytes(svg_path=str(svg), background="#ffffff", height=1400))


def run(cid: str, rec: dict) -> dict:
    d = OUT / cid
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    sp = d / f"{cid}.sp"
    sp.write_text(spice(cid, rec), encoding="ascii")
    # ordinary delivery first; only if nothing passes, the opt-in net-label recovery (its drawing
    # replaces some wires by labels, so the pair then says less about wiring)
    for flags in ([], ["--recover-congestion"]):
        out = d / ("delivery" if not flags else "delivery_recovered")
        p = subprocess.run([sys.executable, str(DELIVER), str(sp), "--out", str(out), "--optimize", *flags],
                           capture_output=True, text=True, cwd=ROOT)
        (d / f"{out.name}.log").write_text(p.stdout + p.stderr, encoding="utf-8")
        report = out / "delivery.json"
        rep = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
        if rep.get("drawing"):
            break
    svgs = [out / rep["drawing"]] if rep.get("drawing") else []
    row = {"id": cid, "devices": rec["devices"], "verdict": rec["verdict"],
           "notation": rec["notation_category"], "exit": p.returncode,
           "delivered_from": rep.get("delivered_from", ""), "ir": rep.get("ir_status", ""),
           "svg": rep.get("svg_status", "")}
    if svgs:
        ours = d / f"{cid}_ours.png"
        svg_to_png(svgs[0], ours)
        side_by_side(POOL / "figures" / f"{cid}.png", ours, OUT / f"{cid}_pair.png")
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    args = ap.parse_args()
    cand = {r["id"]: r for r in csv.DictReader(open(POOL / "candidates.csv", encoding="utf-8"))}
    pilot = [r["id"] for r in csv.DictReader(open(POOL / "pilot.csv", encoding="utf-8"))]
    ids = [i for i in pilot if comparable(cand[i]) and (not args.ids or i in args.ids)]
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for cid in ids:
        rows.append(run(cid, cand[cid]))
        print(rows[-1], flush=True)
    if not args.ids:
        with open(OUT / "index.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"{len(rows)} comparable pilot circuits; skipped: "
          f"{[i for i in pilot if not comparable(cand[i])]}")


if __name__ == "__main__":
    main()
