"""
Pick a validation set of human-drawn circuits from the Analog Canvas gallery dump, balanced
over difficulty and circuit family, and download each circuit's schematic picture.

Usage (from the project root):
    python scripts/datasets/select_validation_set.py                    # 100 circuits + pictures -> datasets/validation100
    python scripts/datasets/select_validation_set.py --n 100 --seed 7 --no-download
    python scripts/datasets/select_validation_set.py --razavi           # every eligible circuit that cites Razavi
                                                               # -> datasets/razavi<count> (textbook reference set)

Pictures rule (all datasets): download the SVG from the gallery site and convert it locally to
PNG; the site serves SVG only. Never re-render gallery circuits ourselves.

Output in datasets/validation100/ (or datasets/razavi<count>/):
    index.json    one record per circuit (id, name, source, tier, family, counts, paths)
    index.csv     the same, for a spreadsheet
    svg/<id>.svg  the picture exactly as the gallery renders it (Razavi textbook style)
    png/<id>.png  the same picture as PNG on white (input for the vision model)
    browse.html   open in a browser to eyeball every picture

Selection rules:
    - not flagged aiGenerated, author not an AI model           -> human-made
    - AMS-Net source left out: it overlaps AMSchem-Bench (AMSnet 2.0), keep that clean for later
    - one sheet (no hierarchy), extractable netlist ("netlistable")
    - only primitive devices (MOS, BJT, R, C, L, diode, sources): no op-amp boxes, logic gates, switches
    - at least 2 MOS transistors
    - difficulty tiers by device count, as in AMSchem-Bench: easy <= 9, medium 10-19, hard 20-40
    - inside each tier: round-robin over circuit families, preferring the least-used source,
      then human-curated entries (fixedBy / curationRevision)
    - --razavi: same filters, but take ALL circuits whose name or description cites Razavi
      (no tier quotas); they are textbook figures / end-of-chapter problems
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import random
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
GALLERY = ROOT / "datasets" / "gallery-download"
BASE_URL = "https://analog-canvas.tokenzhang.com"

SYMBOL_TYPES = {"port", "port-filled", "ground", "vdd-port"}     # drawing symbols, not devices
DEVICE_TYPES = {"nmos", "pmos", "npn", "pnp", "resistor", "capacitor", "inductor",
                "diode", "current-source", "voltage-source"}
AI_AUTHOR_PREFIXES = ("Claude", "GPT", "Gemini")
HELD_OUT_SOURCES = ("AMS-Net",)
TIERS = (("easy", 1, 9), ("medium", 10, 19), ("hard", 20, 40))

# First match wins, so specific families come before generic ones.
FAMILIES = (
    ("comparator", ("comparator", "latch", "sense amplifier")),
    ("bandgap_reference", ("bandgap", "voltage reference", "ptat")),
    ("ldo_regulator", ("ldo", "regulator")),
    ("opamp_ota", ("operational amplifier", "op amp", "op-amp", "opamp", "ota", "two-stage",
                   "two stage", "folded cascode", "telescopic")),
    ("oscillator", ("oscillator", "vco", "ring oscillator")),
    ("rf", ("lna", "mixer", "low noise amplifier", "rf")),
    ("switched_cap_sh", ("switched capacitor", "sample and hold", "track and hold")),
    ("filter", ("filter",)),
    ("current_mirror_bias", ("current mirror", "current source", "current reference", "bias")),
    ("amplifier_basic", ("amplifier", "common source", "common gate", "source follower", "cascode",
                         "differential pair", "gain stage", "inverter")),
)


def family_of(entry: dict) -> str:
    text = " | ".join([*(entry.get("tags") or []), entry.get("name") or "",
                       entry.get("description") or ""]).lower()
    for fam, keywords in FAMILIES:
        if any(re.search(rf"\b{re.escape(k)}\b", text) for k in keywords):
            return fam
    return "other"


def source_of(author: str) -> str:
    return author.removesuffix(" (redrawn)") if author.endswith("(redrawn)") else "community"


def candidates() -> list[dict]:
    index = json.loads((GALLERY / "index.json").read_text(encoding="utf-8"))
    out, seen = [], set()
    for e in index:
        author = e.get("author") or ""
        if e.get("aiGenerated") or author.startswith(AI_AUTHOR_PREFIXES):
            continue
        if author.startswith(HELD_OUT_SOURCES) or not e.get("netlistable"):
            continue
        project = json.loads(json.loads((GALLERY / "entries" / f"{e['id']}.json")
                                        .read_text(encoding="utf-8"))["projectText"])
        if len(project["documents"]) != 1:
            continue
        types = [i["type"] for i in project["documents"][0]["instances"]]
        if not set(types) <= SYMBOL_TYPES | DEVICE_TYPES:
            continue
        mos = sum(t in ("nmos", "pmos") for t in types)
        n_dev = sum(t not in SYMBOL_TYPES for t in types)
        tier = next((name for name, lo, hi in TIERS if lo <= n_dev <= hi), None)
        if mos < 2 or tier is None:
            continue
        signature = ((e.get("name") or "").lower(), tuple(sorted(Counter(types).items())))
        if signature in seen:                      # same name + same parts = duplicate
            continue
        seen.add(signature)
        out.append({
            "id": e["id"],
            "name": e.get("name"),
            "source": source_of(author),
            "author": author,
            "tier": tier,
            "family": family_of(e),
            "cites_razavi": bool(re.search(r"razavi", f"{e.get('name')} {e.get('description')}", re.I)),
            "device_count": n_dev,
            "mos_count": mos,
            "device_types": dict(Counter(t for t in types if t not in SYMBOL_TYPES)),
            "tags": e.get("tags") or [],
            "fixed_by": e.get("fixedBy") or [],
            "curation_revision": e.get("curationRevision") or 0,
            "curation": 2 if e.get("fixedBy") else 1 if e.get("curationRevision") else 0,
            "preview_revision": e.get("previewRevision"),
            "gallery_entry": f"gallery-download/entries/{e['id']}.json",
        })
    return out


def pick(cands: list[dict], k: int, rng: random.Random) -> list[dict]:
    by_family: dict[str, list[dict]] = defaultdict(list)
    for c in cands:
        by_family[c["family"]].append(c)
    for lst in by_family.values():
        rng.shuffle(lst)
    families = sorted(by_family)
    rng.shuffle(families)
    chosen: list[dict] = []
    per_source: Counter = Counter()
    while len(chosen) < k and any(by_family.values()):
        for fam in families:
            lst = by_family[fam]
            if len(chosen) >= k or not lst:
                continue
            best = min(range(len(lst)), key=lambda i: (per_source[lst[i]["source"]], -lst[i]["curation"]))
            c = lst.pop(best)
            chosen.append(c)
            per_source[c["source"]] += 1
    return chosen


def preview_url(rec: dict) -> str:
    return (f"{BASE_URL}/api/gallery/{rec['id']}/preview.svg"
            f"?v={quote(rec['preview_revision'] or '')}&render=formula-label-v5")


def fetch_picture(rec: dict, out: Path) -> str | None:
    """Download the SVG (if missing) and convert it to a PNG on white. Returns an error or None."""
    svg_path, png_path = out / rec["svg"], out / rec["png"]
    try:
        if not svg_path.exists():
            req = urllib.request.Request(preview_url(rec), headers={"User-Agent": "Mozilla/5.0 (research client)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not data.lstrip().startswith(b"<svg"):
                return f"{rec['id']}: response is not an SVG"
            svg_path.write_bytes(data)
        if not png_path.exists():
            import resvg_py
            from PIL import Image
            raw = bytes(resvg_py.svg_to_bytes(svg_string=svg_path.read_text(encoding="utf-8"), zoom=2))
            img = Image.open(io.BytesIO(raw)).convert("RGBA")
            white = Image.new("RGBA", img.size, "white")
            white.alpha_composite(img)
            white.convert("RGB").save(png_path)
    except Exception as exc:                       # keep going; report at the end
        return f"{rec['id']}: {exc}"
    return None


def write_browser(records: list[dict], out: Path) -> None:
    cards = []
    for tier, _, _ in TIERS:
        cards.append(f"<h2>{tier}</h2><div class=grid>")
        for r in (r for r in records if r["tier"] == tier):
            cards.append(
                f"<figure><img loading=lazy src='{r['svg']}'><figcaption><b>{html.escape(r['name'] or '')}</b>"
                f"<br>{r['family']} · {r['device_count']} devices · {html.escape(r['source'])}"
                f"<br><small>{r['id']}</small></figcaption></figure>")
        cards.append("</div>")
    (out / "browse.html").write_text(
        f"<!doctype html><meta charset=utf-8><title>{out.name}</title><style>"
        "body{font:14px system-ui;margin:16px;background:#fff;color:#111}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}"
        "figure{margin:0;border:1px solid #ddd;border-radius:6px;padding:8px}"
        "img{width:100%;height:220px;object-fit:contain;background:#fff}</style>"
        f"<h1>{out.name} ({len(records)} circuits)</h1>" + "".join(cards),
        encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--razavi", action="store_true", help="take every eligible circuit that cites Razavi")
    ap.add_argument("--out", default=None, help="output folder (default datasets/validation<n> or datasets/razavi<count>)")
    ap.add_argument("--no-download", action="store_true")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    pool = candidates()
    print(f"eligible circuits: {len(pool)}")

    records: list[dict] = []
    if args.razavi:
        def natural(r: dict) -> list:
            return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", r["name"] or "")]
        records = sorted((c for c in pool if c["cites_razavi"]), key=natural)
        out = Path(args.out) if args.out else ROOT / "datasets" / f"razavi{len(records)}"
    else:
        out = Path(args.out) if args.out else ROOT / "datasets" / f"validation{args.n}"
        quotas = {name: args.n // len(TIERS) + (i < args.n % len(TIERS)) for i, (name, _, _) in enumerate(TIERS)}
        for tier, k in quotas.items():
            tier_pool = [c for c in pool if c["tier"] == tier]
            got = pick(tier_pool, k, rng)
            if len(got) < k:
                print(f"warning: only {len(got)}/{k} circuits available for tier {tier}")
            records += got

    # report overlap with any other dataset already built under datasets/
    for other in sorted((ROOT / "datasets").glob("*/index.json")):
        if other.parent.resolve() == out.resolve():
            continue
        other_ids = {c["id"] for c in json.loads(other.read_text(encoding="utf-8"))["circuits"]}
        print(f"overlap with {other.parent.name}: {len(other_ids & {r['id'] for r in records})}")

    for r in records:
        r.pop("curation")
        r["preview_url"] = preview_url(r)
        r["svg"], r["png"] = f"svg/{r['id']}.svg", f"png/{r['id']}.png"

    out.mkdir(parents=True, exist_ok=True)
    (out / "svg").mkdir(exist_ok=True)
    (out / "png").mkdir(exist_ok=True)
    (out / "index.json").write_text(json.dumps(
        {"mode": "razavi" if args.razavi else "validation", "seed": None if args.razavi else args.seed,
         "n": len(records), "rules": __doc__.split("Selection rules:")[1].strip(),
         "circuits": records}, indent=2), encoding="utf-8")
    with open(out / "index.csv", "w", newline="", encoding="utf-8") as f:
        cols = ["id", "name", "tier", "family", "device_count", "mos_count", "source", "author",
                "fixed_by", "curation_revision", "preview_url"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow({**r, "fixed_by": ";".join(r["fixed_by"])})
    write_browser(records, out)

    print("\nper tier x family:")
    table = Counter((r["tier"], r["family"]) for r in records)
    for fam in sorted({r["family"] for r in records}):
        print(f"  {fam:22s}" + "".join(f"{table[(t, fam)]:>8d}" for t, _, _ in TIERS))
    print(f"  {'':22s}" + "".join(f"{t:>8s}" for t, _, _ in TIERS))
    print("per source:", dict(Counter(r["source"] for r in records)))
    print("human-curated (fixedBy):", sum(bool(r["fixed_by"]) for r in records))

    if args.no_download:
        return
    errors = []
    with ThreadPoolExecutor(max_workers=4) as pool_ex:
        for fut in as_completed([pool_ex.submit(fetch_picture, r, out) for r in records]):
            if err := fut.result():
                errors.append(err)
    print(f"\npictures: {len(records) - len(errors)}/{len(records)} ok  ->  {out}")
    for e in errors:
        print("  failed:", e)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
