"""
Fetch the ORIGINAL source material of every circuit in a dataset that the gallery redrew from a
public dataset: the source netlist (when the source publishes one), the source figure, and the
gallery's own check of the two against each other.

Usage (from the project root):
    python scripts/datasets/fetch_originals.py datasets/verified93 [datasets/razavi_cmos96 ...]

Writes, for each circuit with a known source, datasets/<set>/original/<id>/:
    netlist.<ext>  source netlist, verbatim
    figure.<ext>   source schematic image (the book / paper figure the gallery redrew), verbatim
    page.txt       AnalogGenie only: its Pagenumber file (book page, sometimes the book/paper name)
    cadence.png    AnalogGenie only: the authors' Cadence screenshot of the schematic they entered
    ports.txt      AnalogGenie only: its port list
    record.json    CircuitThink only: the full source record (includes device bounding boxes)
    boxes.json     Image2Net only: device bounding boxes (Labelme format)
    source.json    provenance, site check, figure check, device-count comparison with the gallery
and, per dataset, original/summary.json, original/summary.csv, original/compare.html
(source figure next to the gallery redraw). index.json is left untouched.

Gallery id -> source files. Every URL is pinned to a fixed revision so reruns get identical files.
    ag-N    AnalogGenie      Dataset/N/N.cir, BookN.png, PortN.txt, PagenumberN.txt, CadenceN.png  MIT
    ar-N    AnalogRetriever  iccad2026/spice/spiceN.txt, iccad2026/images/imgN.jpg   masala-chai-derived
                             (its dataset card: netlists are LLM-generated / LLM-repaired)
    ct-NNN  CircuitThink     circuit_data.json entry "NNN" (field "answer"), image/NNN.png        Apache-2.0
    i2n-N   Image2Net        device_identification/N.png + N.json; a netlist only for the circuits in
                             its manually verified validation set (validation/golden/MMM.json), found
                             by matching the figure against validation/images/MMM.png            Apache-2.0
    other   community uploads have no source dataset -> nothing to fetch

Site check: the gallery compares each redraw's netlist with the dataset's netlist (datasets/sources/
comparisons/<key>.json, fetched once from /api/gallery/sources/<key>/comparisons). Verdicts:
match, notation (same circuit written differently), error (dataset netlist wrong), unclear
(figure ambiguous), figure-only (dataset has no netlist).

Device-count check: "core" devices (MOS, BJT, R, C, L, diode) are counted in the source netlist
and in the gallery drawing. Independent sources are reported separately, because the redraws
often turn a bias port into a current source or drop stimulus sources.

NOTE: the gallery redraws themselves were drawn by an AI agent (Analog Canvas `pnpm draw:batch`,
docs/agent/batch-drawing.md), not by people. The human-made items are the source figure and,
for the qualifying datasets, the source netlist. See datasets/SOURCES.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "datasets" / "sources"
UA = {"User-Agent": "Mozilla/5.0 (research client)"}
SITE = "https://analog-canvas.tokenzhang.com"

AG = "https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90"
CT = "https://raw.githubusercontent.com/7jiangyq/CircuitThink/f6cdfd69668266eb5d4c979a75964b35c05ec7b5"
I2N_SHA = "2ffd41b2255726eb1be215fa7ba1d9808c80c808"
I2N = f"https://raw.githubusercontent.com/LAD021/ci2n_datasets/{I2N_SHA}"
AR = ("https://huggingface.co/datasets/eulermaxwell/AnalogRetriever-data/resolve/"
      "0c053b6580315d8a89c629d67994a6da4575a17f")

SOURCES = {
    "ag": {"dataset": "AnalogGenie", "site_key": "analoggenie", "license": "MIT",
           "home": "https://github.com/xz-group/AnalogGenie"},
    "ar": {"dataset": "AnalogRetriever", "site_key": "analogretriever", "license": "masala-chai-derived",
           "home": "https://huggingface.co/datasets/eulermaxwell/AnalogRetriever-data",
           "note": "source netlists are LLM-generated / LLM-repaired (dataset card)"},
    "ct": {"dataset": "CircuitThink", "site_key": "circuitthink", "license": "Apache-2.0",
           "home": "https://github.com/7jiangyq/CircuitThink"},
    "i2n": {"dataset": "Image2Net", "site_key": "image2net", "license": "Apache-2.0",
            "home": "https://github.com/LAD021/ci2n_datasets",
            "note": "netlists only for the manually verified validation set (validation/golden)"},
}

# AnalogGenie Dataset/data_categorization.md: which book each circuit number comes from.
AG_BOOKS = (
    (1, 444, "Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed."),
    (445, 603, "Razavi, RF Microelectronics, 2nd ed."),
    (604, 665, "Camenzind, Designing Analog Chips"),
    (666, 821, "Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed."),
    (822, 932, "Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed."),
    (933, 1044, "Allen, Holberg, CMOS Analog Circuit Design, 3rd ed."),
)

CORE = ("nmos", "pmos", "npn", "pnp", "resistor", "capacitor", "inductor", "diode")
SOURCES_T = ("current-source", "voltage-source")
GALLERY_DRAWING = ("AI agent redraw of the source figure (Analog Canvas batch drawing, "
                   "docs/agent/batch-drawing.md); not drawn by a person")


def ag_book(n: int) -> str:
    return next((b for lo, hi, b in AG_BOOKS if lo <= n <= hi), "papers / other circuits")


# ----------------------------------------------------------------------------- download

def get(url: str) -> bytes | None:
    """GET a URL; None on 404."""
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


_ct_cache: dict[str, dict] | None = None


def circuitthink_records() -> dict[str, dict]:
    global _ct_cache
    if _ct_cache is None:
        _ct_cache = {r["id"]: r for r in json.loads(get(f"{CT}/circuit_data.json"))}
    return _ct_cache


_site_cache: dict[str, dict[str, dict]] = {}


def site_comparisons(site_key: str, refresh: bool = False) -> dict[str, dict]:
    """The gallery's redraw-vs-dataset netlist verdicts for one dataset, cached in datasets/sources/."""
    if site_key not in _site_cache or refresh:
        path = CACHE / "comparisons" / f"{site_key}.json"
        if refresh or not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(get(f"{SITE}/api/gallery/sources/{site_key}/comparisons"))
        _site_cache[site_key] = {c["id"]: c for c in json.loads(path.read_text(encoding="utf-8"))["comparisons"]}
    return _site_cache[site_key]


def site_check(cid: str) -> dict | None:
    prefix = cid.partition("-")[0]
    if prefix not in SOURCES:
        return None
    c = site_comparisons(SOURCES[prefix]["site_key"]).get(cid)
    if c is None:
        return {"verdict": None, "note": "the gallery lists no comparison for this circuit"}
    return {k: c.get(k) for k in ("verdict", "category", "detail", "reason")}


# ----------------------------------------------------------------------------- Image2Net golden map

def _thumb(data: bytes):
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    w, h = im.size
    return list(im.convert("L").resize((24, 24)).tobytes()), w / h


def image2net_golden_map(ids: list[str]) -> dict[str, dict]:
    """Find, for each i2n id, the Image2Net validation circuit drawn in the same figure.

    The validation set (validation/images/MMM.png + validation/golden/MMM.json) uses its own
    numbering, so the figures are compared: 24x24 grayscale thumbnails, mean absolute difference
    below 5 (of 255) and the same aspect ratio within 2%. Cached in datasets/sources/image2net_golden_map.json.
    """
    path = CACHE / "image2net_golden_map.json"
    cached = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = [i for i in ids if i not in cached]
    if todo:
        tree = json.loads(get(f"https://api.github.com/repos/LAD021/ci2n_datasets/git/trees/{I2N_SHA}?recursive=1"))
        stems = sorted(Path(t["path"]).stem for t in tree["tree"]
                       if t["path"].startswith("validation/images/") and t["path"].endswith(".png"))
        with ThreadPoolExecutor(8) as ex:
            val = dict(zip(stems, ex.map(lambda s: _thumb(get(f"{I2N}/validation/images/{s}.png")), stems)))
            figs = dict(zip(todo, ex.map(lambda i: get(f"{I2N}/device_identification/{i[4:]}.png"), todo)))
        for cid, data in figs.items():
            if data is None:
                cached[cid] = None
                continue
            pix, ratio = _thumb(data)
            dist, stem = min((sum(abs(a - b) for a, b in zip(pix, vp)) / len(pix), s)
                             for s, (vp, vr) in val.items() if abs(vr - ratio) / ratio < 0.02) \
                if any(abs(vr - ratio) / ratio < 0.02 for _, vr in val.values()) else (999.0, None)
            cached[cid] = {"golden": stem, "distance": round(dist, 2)} if dist < 5 else None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(sorted(cached.items())), indent=1), encoding="utf-8")
    return {i: cached.get(i) for i in ids}


# ----------------------------------------------------------------------------- netlist parsing

def _kind(token: str) -> str:
    t = token.lower()
    for key, kind in (("nmos", "nmos"), ("pmos", "pmos"), ("npn", "npn"), ("pnp", "pnp"),
                      ("cap", "capacitor"), ("res", "resistor"), ("ind", "inductor"), ("diode", "diode"),
                      ("currentsource", "current-source"), ("isource", "current-source"),
                      ("voltagesource", "voltage-source"), ("vsource", "voltage-source")):
        if key in t:
            return kind
    return f"other:{token}"


def count_analoggenie(text: str) -> Counter:
    """Lines like  'M2 (VCONT3 VB1 IB1 VDD) pmos4'  -> device type is the last token."""
    c = Counter()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith(("*", ".", "//")):
            c[_kind(line.split()[-1])] += 1
    return c


def count_spice(text: str) -> Counter:
    """Standard SPICE: device letter + .model lines decide the type.
    Lines with fewer than 3 tokens are skipped: every device line has at least 3, and this drops
    the SPICE title line (the first line of a SPICE file is a title, e.g. just 'spice')."""
    models = {m.group(1).lower(): m.group(2).lower()
              for m in re.finditer(r"^\s*\.model\s+(\S+)\s+(\w+)", text, re.I | re.M)}
    letter = {"r": "resistor", "c": "capacitor", "l": "inductor", "d": "diode",
              "v": "voltage-source", "i": "current-source"}
    c = Counter()
    for line in text.splitlines():
        tok = line.split()
        if len(tok) < 3 or tok[0].startswith(("*", ".", "+")):
            continue
        first = tok[0][0].lower()
        if first in letter:
            c[letter[first]] += 1
        elif first == "m" and len(tok) >= 6:
            c[_kind(models.get(tok[5].lower(), tok[5]))] += 1
        elif first == "q" and len(tok) >= 5:
            model = next((models[t.lower()] for t in tok[4:] if t.lower() in models), tok[-1])
            c[_kind(model)] += 1
        else:
            c[f"other:{tok[0][0].upper()}"] += 1
    return c


def count_circuitthink(answer: str) -> Counter:
    """Lines like  '[M1 node5 node6 node1 NMOS]'; a last token '0' marks a port, not a device."""
    c = Counter()
    for item in re.findall(r"\[([^\]]+)\]", answer):
        last = item.split()[-1]
        if last != "0":
            c[_kind(last)] += 1
    return c


I2N_TYPES = {"nmos": "nmos", "pmos": "pmos", "npn": "npn", "pnp": "pnp", "res": "resistor",
             "cap": "capacitor", "ind": "inductor", "diode": "diode", "current": "current-source",
             "voltage": "voltage-source"}


def count_image2net(golden: dict) -> Counter:
    """validation/golden JSON: {"ckt_netlist": [{"component_type": "NMOS", "port_connection": {...}}]}."""
    return Counter(I2N_TYPES.get(d["component_type"].lower(), f"other:{d['component_type']}")
                   for d in golden["ckt_netlist"])


def compare(src: Counter, gallery: dict) -> dict:
    core_src = {k: src.get(k, 0) for k in CORE if src.get(k, 0)}
    core_gal = {k: gallery.get(k, 0) for k in CORE if gallery.get(k, 0)}
    return {
        "core_match": core_src == core_gal,
        "core_source": core_src,
        "core_gallery": core_gal,
        "sources_source": {k: src[k] for k in SOURCES_T if src.get(k)},
        "sources_gallery": {k: gallery[k] for k in SOURCES_T if gallery.get(k)},
        "unrecognised_source_types": sorted(k for k in src if k.startswith("other:")),
    }


def figure_check(path: Path) -> dict:
    """The source figure opens as an image; record its size and hash (it is stored verbatim)."""
    from PIL import Image
    data = path.read_bytes()
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            return {"ok": True, "format": im.format, "width": im.width, "height": im.height,
                    "sha256": hashlib.sha256(data).hexdigest()}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ----------------------------------------------------------------------------- per circuit

def fetch_one(rec: dict, set_dir: Path, i2n_map: dict[str, dict]) -> dict:
    cid = rec["id"]
    prefix, _, num = cid.partition("-")
    if prefix not in SOURCES or not num.isdigit():
        return {"id": cid, "dataset": None, "status": "no source dataset (community upload)"}
    out = set_dir / "original" / cid
    out.mkdir(parents=True, exist_ok=True)
    info = {"id": cid, **{k: v for k, v in SOURCES[prefix].items() if k != "site_key"},
            "files": {}, "urls": {}}

    def save(name: str, url: str, data: bytes | None = None) -> bool:
        """Store a file (downloading it from url unless data is given); reuse it if already on disk."""
        info["urls"][name] = url
        path = out / name
        if not path.exists():
            data = data if data is not None else get(url)
            if data is None:
                return False
            path.write_bytes(data)
        info["files"][name] = f"original/{cid}/{name}"
        return True

    def text(name: str) -> str:
        return (out / name).read_text(encoding="utf-8", errors="replace")

    n = int(num)
    counts: Counter | None = None
    if prefix == "ag":
        if save("netlist.cir", f"{AG}/Dataset/{n}/{n}.cir"):
            counts = count_analoggenie(text("netlist.cir"))
        save("ports.txt", f"{AG}/Dataset/{n}/Port{n}.txt")
        if not save("figure.png", f"{AG}/Dataset/{n}/Book{n}.png"):
            info["figure_note"] = "no book figure in the source"
        # one circuit (1046) names its page file without the number
        if (save("page.txt", f"{AG}/Dataset/{n}/Pagenumber{n}.txt")
                or save("page.txt", f"{AG}/Dataset/{n}/Pagenumber.txt")):
            info["page"] = text("page.txt").strip()
        save("cadence.png", f"{AG}/Dataset/{n}/Cadence{n}.png")
        info["book"] = ag_book(n)
        info["netlist_format"] = "analoggenie (Spectre): NAME (nets) TYPE   (MOS nets: D G S B)"
    elif prefix == "ar":
        if save("netlist.sp", f"{AR}/iccad2026/spice/spice{n}.txt"):
            counts = count_spice(text("netlist.sp"))
        save("figure.jpg", f"{AR}/iccad2026/images/img{n}.jpg")
        info["netlist_format"] = "SPICE"
    elif prefix == "ct":
        r = circuitthink_records().get(f"{n:03d}")
        if r is not None:
            answer = r["answer"].split("<answer>")[-1].split("</answer>")[0].strip()
            save("netlist.txt", f"{CT}/circuit_data.json#{r['id']}", answer.encode("utf-8"))
            save("record.json", f"{CT}/circuit_data.json#{r['id']}",
                 json.dumps(r, ensure_ascii=False, indent=2).encode("utf-8"))
            counts = count_circuitthink(answer)
            save("figure.png", f"{CT}/image/{r['image']}")
        info["netlist_format"] = "circuitthink: [NAME nets... TYPE], MOS nets G D S; a last token 0 marks a port"
    elif prefix == "i2n":
        save("figure.png", f"{I2N}/device_identification/{n}.png")
        save("boxes.json", f"{I2N}/device_identification/{n}.json")
        golden = i2n_map.get(cid)
        if golden:
            if save("netlist.json", f"{I2N}/validation/golden/{golden['golden']}.json"):
                counts = count_image2net(json.loads(text("netlist.json")))
            info["golden_match"] = {**golden, "image": f"{I2N}/validation/images/{golden['golden']}.png"}
            info["netlist_format"] = "image2net golden JSON: component_type + port_connection {Drain, Gate, Source, ...}"
        else:
            info["netlist_format"] = None
            info["netlist_note"] = "not in Image2Net's validation set: no netlist published"

    info["has_netlist"] = counts is not None
    fig = next((k for k in info["files"] if k.startswith("figure")), None)
    info["has_figure"] = fig is not None
    if fig:
        info["figure_check"] = figure_check(out / fig)
    if counts is not None:
        info["device_check"] = compare(counts, rec["device_types"])
    info["site_check"] = site_check(cid)
    info["gallery_drawing"] = {"by": GALLERY_DRAWING, "fixed_by_people": rec.get("fixed_by") or []}
    info["status"] = "ok" if (counts is not None or prefix == "i2n") and info["has_figure"] else "incomplete"
    (out / "source.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


# ----------------------------------------------------------------------------- reports

def write_reports(set_dir: Path, records: list[dict], results: list[dict]) -> None:
    by_id = {r["id"]: r for r in records}
    rows = []
    for res in results:
        chk = res.get("device_check") or {}
        site = res.get("site_check") or {}
        rows.append({
            "id": res["id"], "name": by_id[res["id"]]["name"], "tier": by_id[res["id"]]["tier"],
            "dataset": res.get("dataset") or "community", "status": res["status"],
            "book": res.get("book", ""), "page": (res.get("page") or "").splitlines()[0] if res.get("page") else "",
            "site_verdict": site.get("verdict") or "", "site_category": site.get("category") or "",
            "netlist": next((v for k, v in res.get("files", {}).items() if k.startswith("netlist")), ""),
            "figure": next((v for k, v in res.get("files", {}).items() if k.startswith("figure")), ""),
            "figure_ok": (res.get("figure_check") or {}).get("ok", ""),
            "core_match": chk.get("core_match", ""),
            "core_source": json.dumps(chk.get("core_source", "")),
            "core_gallery": json.dumps(chk.get("core_gallery", "")),
            "sources_source": json.dumps(chk.get("sources_source", "")),
            "sources_gallery": json.dumps(chk.get("sources_gallery", "")),
        })
    odir = set_dir / "original"
    odir.mkdir(exist_ok=True)
    (odir / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    with open(odir / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    cards = []
    for row, res in zip(rows, results):
        if row["dataset"] == "community":
            continue
        rec = by_id[row["id"]]
        netlist = ""
        if row["netlist"]:
            netlist = html.escape((set_dir / row["netlist"]).read_text(encoding="utf-8", errors="replace"))
        mark = {True: "core devices match", False: "core devices DIFFER", "": "no source netlist"}[row["core_match"]]
        where = " · ".join(x for x in (row["book"], f"p. {row['page']}" if row["page"] else "") if x)
        fig = f"<img loading=lazy src='../{row['figure']}'>" if row["figure"] else "<p>no source figure</p>"
        cadence = res.get("files", {}).get("cadence.png")
        cards.append(
            f"<section><h3>{html.escape(rec['name'] or '')} <small>({row['id']}, {row['tier']})</small></h3>"
            f"<p class={'ok' if row['site_verdict'] == 'match' else 'warn'}>site check: "
            f"<b>{row['site_verdict'] or 'none'}</b> {html.escape(row['site_category'])}"
            f" · {mark} · source {row['core_source']} vs gallery {row['core_gallery']}"
            + (f" · {html.escape(where)}" if where else "") + "</p><div class=pair>"
            f"<figure><figcaption>Source figure, human-drawn ({row['dataset']})</figcaption>{fig}</figure>"
            f"<figure><figcaption>Gallery redraw (AI agent)</figcaption>"
            f"<img loading=lazy src='../{rec['svg']}'></figure></div>"
            + (f"<details><summary>authors' Cadence entry of the netlist</summary>"
               f"<img loading=lazy src='../{cadence}'></details>" if cadence else "")
            + (f"<details><summary>source netlist</summary><pre>{netlist}</pre></details>" if netlist else "")
            + "</section>")
    (odir / "compare.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>{set_dir.name} originals</title><style>"
        "body{font:14px system-ui;margin:16px;background:#fff;color:#111}"
        "section{border-top:1px solid #ccc;padding:8px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}"
        "figure{margin:0}img{width:100%;max-height:360px;object-fit:contain;background:#fff}"
        ".ok{color:#176b2c}.warn{color:#9a5b00}pre{background:#f5f5f5;padding:8px;overflow:auto}"
        "@media(max-width:700px){.pair{grid-template-columns:1fr}}</style>"
        f"<h1>{set_dir.name}: source figure vs gallery redraw</h1>" + "".join(cards),
        encoding="utf-8")


def process(set_dir: Path) -> list[dict]:
    """Fetch the originals of every circuit in set_dir/index.json and write the reports."""
    records = json.loads((set_dir / "index.json").read_text(encoding="utf-8"))["circuits"]
    i2n_map = image2net_golden_map([r["id"] for r in records if r["id"].startswith("i2n-")])
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(lambda r: fetch_one(r, set_dir, i2n_map), records))
    if any(r.get("dataset") for r in results):
        write_reports(set_dir, records, results)

    print(f"\n{set_dir.name}: {len(records)} circuits")
    per = Counter(r.get("dataset") or "community (no source)" for r in results)
    for ds, k in per.most_common():
        sub = [r for r in results if (r.get("dataset") or "community (no source)") == ds]
        nets = sum(r.get("has_netlist", False) for r in sub)
        figs = sum((r.get("figure_check") or {}).get("ok", False) for r in sub)
        match = sum((r.get("device_check") or {}).get("core_match", False) for r in sub)
        site = sum((r.get("site_check") or {}).get("verdict") == "match" for r in sub)
        print(f"  {ds:24s} {k:3d} circuits | source netlist {nets:3d} | valid source figure {figs:3d}"
              f" | site check match {site:3d} | core devices match {match:3d}")
    for r in results:
        if r["status"] == "incomplete":
            print("  incomplete:", r["id"], r.get("files"))
        if (r.get("device_check") or {}).get("unrecognised_source_types"):
            print("  unrecognised types:", r["id"], r["device_check"]["unrecognised_source_types"])
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("datasets", nargs="+", help="dataset folders, e.g. datasets/verified93 (relative to the project root)")
    for arg in ap.parse_args().datasets:
        process((ROOT / arg) if not Path(arg).is_absolute() else Path(arg))


if __name__ == "__main__":
    main()
