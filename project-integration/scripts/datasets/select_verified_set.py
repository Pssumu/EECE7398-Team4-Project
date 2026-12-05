"""
Pick circuits for which we hold a genuine human-drawn ORIGINAL figure and a human-made ORIGINAL
netlist that an independent check found to agree, then build the dataset folder: gallery
pictures, original netlists and figures, provenance.

Usage (from the project root):
    python scripts/datasets/select_verified_set.py                 # select 100, keep the fully SPICE-compatible
                                                          # ones -> datasets/verified<count> (verified93)
    python scripts/datasets/select_verified_set.py --razavi        # every qualifying figure of Razavi's
                                                          # "Design of Analog CMOS Integrated Circuits"
                                                          # -> datasets/razavi_cmos<count>
    python scripts/datasets/select_verified_set.py --no-download   # selection only (index files)

Output in the dataset folder:
    index.json, index.csv   one record per circuit
    svg/<id>.svg, png/<id>.png   the gallery picture (site SVG, converted locally to PNG; standing rule).
                            NOTE: drawn by an AI agent from the source figure, not by a person.
    original/<id>/          source netlist + source figure (human-made) + provenance (fetch_originals.py)
    spice/<id>.sp           the source netlist in SPICE syntax (to_spice.py; same devices, pins, nets)
    browse.html             source figure next to the gallery redraw, for every circuit

Selection rules:
    - Source dataset must document human-made netlists AND publish the figure (audit: datasets/SOURCES.md):
        AnalogGenie  figures are textbook / paper screenshots; "each schematic is manually drawn in an
                     industry-standard circuit design tool" (paper Sec. 2.3); the repo keeps the page
                     number and the Cadence screenshot of every circuit
        Image2Net    only its validation set: "104 manually verified pairs" (paper), validation/golden
    - Left out: AnalogRetriever (netlists generated / repaired by GPT, dataset card + paper Sec. 4.1),
      CircuitThink (how its netlists were made is not documented; paper not accessible),
      AMS-Net (held out for the AMSchem-Bench comparison; netlists partly algorithmic),
      community uploads (no original netlist or figure outside the gallery)
    - The gallery's own check must say "match": the netlist of the redraw (drawn from the figure, not
      from the netlist) and the dataset's netlist are the same graph. Verdicts "notation" (e.g. an
      ideal source written as a port), "error" and "unclear" are left out.
    - Same structural filters as validation100: one sheet, netlistable, only primitive devices,
      at least 2 MOS, at most 40 devices; tiers easy <= 9, medium 10-19, hard 20-40 devices
    - Default mode leaves out AnalogGenie #1-444 (Razavi CMOS book), so it is disjoint from the
      --razavi set. Quotas: every hard circuit available up to n/3, the rest split evenly between
      medium and easy. Inside a tier: round-robin over circuit families, least-used source first,
      then least-used book, seeded shuffle.
    - --razavi: every qualifying AnalogGenie #1-444 circuit (no quotas), sorted by figure number.
    - After selection, only fully SPICE-compatible circuits are kept (to_spice.py): the original
      netlist must convert to SPICE with nothing filled in. Left out: Image2Net circuits whose
      golden netlist gives MOS transistors without a body pin (SPICE needs 4). The selection is
      not redone, so the kept circuits are exactly those of the 100 that pass; the folder is
      named by the count kept, and index.json lists what was left out and why.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import random
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_originals as fo                      # noqa: E402
import select_validation_set as sv                # noqa: E402
import to_spice                                   # noqa: E402

ROOT = sv.ROOT
QUALIFYING = {"AnalogGenie": "analoggenie", "Image2Net": "image2net"}
RAZAVI_CMOS = range(1, 445)                       # AnalogGenie Dataset/data_categorization.md


def number(cid: str) -> int:
    return int(cid.partition("-")[2])


def pool() -> list[dict]:
    """Structurally eligible gallery circuits whose source and site check qualify."""
    cands = [c for c in sv.candidates() if c["source"] in QUALIFYING]
    out = []
    for c in cands:
        site = fo.site_comparisons(QUALIFYING[c["source"]]).get(c["id"])
        if not site or site["verdict"] != "match":
            continue
        out.append({**c, "site_verdict": "match"})
    golden = fo.image2net_golden_map([c["id"] for c in out if c["source"] == "Image2Net"])
    out = [c for c in out if c["source"] != "Image2Net" or golden.get(c["id"])]
    for c in out:
        c["book"] = fo.ag_book(number(c["id"])) if c["source"] == "AnalogGenie" else "Image2Net (papers / web)"
        c.pop("cites_razavi", None)
    return out


def source_netlist(c: dict) -> tuple[str, str, list[str]]:
    """(format, text, ports) of the circuit's original netlist, cached in datasets/sources/netlists/."""
    n = number(c["id"])
    if c["source"] == "AnalogGenie":
        files = {"cir": f"{fo.AG}/Dataset/{n}/{n}.cir", "ports": f"{fo.AG}/Dataset/{n}/Port{n}.txt"}
    else:
        golden = fo.image2net_golden_map([c["id"]])[c["id"]]["golden"]
        files = {"json": f"{fo.I2N}/validation/golden/{golden}.json"}
    text = {}
    for ext, url in files.items():
        path = fo.CACHE / "netlists" / f"{c['id']}.{ext}"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(fo.get(url))
        text[ext] = path.read_text(encoding="utf-8")
    fmt = "cir" if "cir" in text else "json"
    return fmt, text[fmt], text.get("ports", "").split()


def spice_filter(records: list[dict]) -> tuple[list[dict], dict[str, list[str]]]:
    """Keep the circuits whose original netlist is fully SPICE-compatible; the rest with reasons."""
    left_out = {}
    for r in records:
        if reasons := to_spice.check_source(*source_netlist(r)):
            left_out[r["id"]] = reasons
    return [r for r in records if r["id"] not in left_out], left_out


def pick(cands: list[dict], k: int, rng: random.Random, used_src: Counter, used_book: Counter) -> list[dict]:
    by_family: dict[str, list[dict]] = defaultdict(list)
    for c in sorted(cands, key=lambda c: c["id"]):
        by_family[c["family"]].append(c)
    for lst in by_family.values():
        rng.shuffle(lst)
    families = sorted(by_family)
    rng.shuffle(families)
    chosen: list[dict] = []
    while len(chosen) < k and any(by_family.values()):
        for fam in families:
            lst = by_family[fam]
            if len(chosen) >= k or not lst:
                continue
            best = min(range(len(lst)), key=lambda i: (used_src[lst[i]["source"]], used_book[lst[i]["book"]], i))
            c = lst.pop(best)
            chosen.append(c)
            used_src[c["source"]] += 1
            used_book[c["book"]] += 1
    return chosen


def select(p: list[dict], n: int, rng: random.Random) -> list[dict]:
    p = [c for c in p if not (c["source"] == "AnalogGenie" and number(c["id"]) in RAZAVI_CMOS)]
    tiers = {t: [c for c in p if c["tier"] == t] for t, _, _ in sv.TIERS}
    used_src, used_book = Counter(), Counter()
    hard = pick(tiers["hard"], min(len(tiers["hard"]), n // 3), rng, used_src, used_book)
    rest = n - len(hard)
    medium = pick(tiers["medium"], rest // 2 + rest % 2, rng, used_src, used_book)
    easy = pick(tiers["easy"], n - len(hard) - len(medium), rng, used_src, used_book)
    if len(hard) + len(medium) + len(easy) < n:
        print(f"warning: only {len(hard) + len(medium) + len(easy)} of {n} circuits available")
    return easy + medium + hard


def write_browser(records: list[dict], out: Path) -> None:
    cards = []
    for tier, _, _ in sv.TIERS:
        cards.append(f"<h2>{tier}</h2><div class=grid>")
        for r in (r for r in records if r["tier"] == tier):
            fig = r.get("source_figure")
            cards.append(
                f"<section><b>{html.escape(r['name'] or '')}</b><br><small>{r['id']} · {r['family']} · "
                f"{r['device_count']} devices · {html.escape(r['book'])}"
                + (f" · p. {html.escape(r['page'])}" if r.get("page") else "") + "</small><div class=pair>"
                + (f"<figure><img loading=lazy src='{fig}'><figcaption>source figure (human)</figcaption></figure>"
                   if fig else "<figure><p>no source figure</p></figure>")
                + f"<figure><img loading=lazy src='{r['svg']}'><figcaption>gallery redraw (AI agent)</figcaption>"
                  "</figure></div>"
                + (f"<small><a href='{r['spice']}'>SPICE netlist</a></small>" if r.get("spice") else "")
                + "</section>")
        cards.append("</div>")
    (out / "browse.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>{out.name}</title><style>"
        "body{font:14px system-ui;margin:16px;background:#fff;color:#111}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}"
        "section{border:1px solid #ddd;border-radius:6px;padding:8px}"
        ".pair{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px}figure{margin:0}"
        "figcaption{font-size:12px;color:#555;text-align:center}"
        "img{width:100%;height:200px;object-fit:contain;background:#fff}"
        "@media(max-width:480px){.grid{grid-template-columns:1fr}}</style>"
        f"<h1>{out.name} ({len(records)} circuits)</h1>"
        "<p>Left: the original figure from the source dataset (textbook / paper, drawn by people). "
        "Right: the Analog Canvas redraw, drawn by an AI agent and checked to have the same netlist.</p>"
        + "".join(cards), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--razavi", action="store_true", help="every qualifying Razavi CMOS book figure")
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-download", action="store_true")
    args = ap.parse_args()

    p = pool()
    print(f"qualifying circuits: {len(p)}  {dict(Counter((c['source'], c['tier']) for c in p))}")
    if args.razavi:
        records = sorted((c for c in p if c["source"] == "AnalogGenie" and number(c["id"]) in RAZAVI_CMOS),
                         key=lambda c: number(c["id"]))
    else:
        records = select(p, args.n, random.Random(args.seed))
    records, left_out = spice_filter(records)
    print(f"not fully SPICE-compatible, left out: {len(left_out)}")
    for cid, reasons in left_out.items():
        print(f"  {cid}: {'; '.join(reasons)[:110]}")
    name = f"razavi_cmos{len(records)}" if args.razavi else f"verified{len(records)}"
    out = Path(args.out) if args.out else ROOT / "datasets" / name

    for other in sorted((ROOT / "datasets").glob("*/index.json")):
        if other.parent.resolve() != out.resolve():
            ids = {c["id"] for c in json.loads(other.read_text(encoding="utf-8"))["circuits"]}
            print(f"overlap with {other.parent.name}: {len(ids & {r['id'] for r in records})}")

    for r in records:
        r.pop("curation", None)
        r["preview_url"] = sv.preview_url(r)
        r["svg"], r["png"] = f"svg/{r['id']}.svg", f"png/{r['id']}.png"
        r["gallery_drawing"] = "AI agent redraw (Analog Canvas batch drawing); netlist checked equal to the source"

    def save_index() -> None:
        (out / "index.json").write_text(json.dumps(
            {"mode": "razavi_cmos" if args.razavi else "verified", "seed": None if args.razavi else args.seed,
             "n": len(records), "selected_n": None if args.razavi else args.n,
             "rules": __doc__.split("Selection rules:")[1].strip(), "provenance": "datasets/SOURCES.md",
             "left_out_not_spice_compatible": left_out, "circuits": records}, indent=2), encoding="utf-8")
        with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
            cols = ["id", "name", "tier", "family", "device_count", "mos_count", "source", "book", "page",
                    "site_verdict", "fixed_by", "source_netlist", "spice", "source_figure", "preview_url"]
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in records:
                w.writerow({**r, "fixed_by": ";".join(r["fixed_by"])})

    out.mkdir(parents=True, exist_ok=True)
    (out / "svg").mkdir(exist_ok=True)
    (out / "png").mkdir(exist_ok=True)
    save_index()

    print("\nper tier x family:")
    table = Counter((r["tier"], r["family"]) for r in records)
    for fam in sorted({r["family"] for r in records}):
        print(f"  {fam:22s}" + "".join(f"{table[(t, fam)]:>8d}" for t, _, _ in sv.TIERS))
    print(f"  {'':22s}" + "".join(f"{t:>8s}" for t, _, _ in sv.TIERS))
    print("per source:", dict(Counter(r["source"] for r in records)))
    print("per book:", dict(Counter(r["book"] for r in records)))
    if args.no_download:
        return

    errors = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for fut in as_completed([ex.submit(sv.fetch_picture, r, out) for r in records]):
            if err := fut.result():
                errors.append(err)
    print(f"\ngallery pictures: {len(records) - len(errors)}/{len(records)} ok")
    for e in errors:
        print("  failed:", e)

    results = {r["id"]: r for r in fo.process(out)}
    for r in records:
        res = results[r["id"]]
        files = res.get("files", {})
        r["source_netlist"] = next((v for k, v in files.items() if k.startswith("netlist")), None)
        r["source_figure"] = next((v for k, v in files.items() if k.startswith("figure")), None)
        r["page"] = (res.get("page") or "").splitlines()[0] if res.get("page") else None
    save_index()
    spice = {s["id"]: s for s in to_spice.convert_set(out)}
    for r in records:
        r["spice"] = spice[r["id"]].get("spice") if spice[r["id"]]["ok"] else None
    save_index()
    write_browser(records, out)
    bad = [r["id"] for r in records if not (r["source_netlist"] and r["source_figure"] and r["spice"])]
    print(f"\ncomplete (source netlist + SPICE + source figure): {len(records) - len(bad)}/{len(records)}  ->  {out}")
    if bad or errors:
        print("  missing originals:", bad)
        sys.exit(1)


if __name__ == "__main__":
    main()
