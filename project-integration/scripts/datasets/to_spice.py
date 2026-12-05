"""
Write a SPICE netlist for every circuit of a dataset, converted from the source's ORIGINAL netlist
(datasets/<set>/original/<id>/). Only the syntax changes: same devices, same pins, same net names.
Nothing is filled in: a netlist that cannot be written in SPICE exactly as the source gives it
is "not fully SPICE-compatible" and gets no file (select_verified_set.py leaves such circuits out).

Usage (from the project root):
    python scripts/datasets/to_spice.py datasets/verified93 [datasets/razavi_cmos96 ...]

Writes datasets/<set>/spice/<id>.sp, adds a "spice" field to index.json and a column to index.csv,
and checks every file by reading it back and comparing it with the original, device by device.

Fully SPICE-compatible means:
  - every device is a SPICE primitive (M, Q, D, R, C, L, I, V);
  - every pin SPICE needs is given by the source. In practice: a MOS needs its body pin, and 7
    Image2Net circuits give 3-pin MOS only, so they are not compatible;
  - net and device names can be used as they are (no characters SPICE cannot take, no two names
    that differ only in case, since SPICE ignores case).

Source syntax. Both sources use the same Cadence/Spectre form "NAME (nets) type":
  AnalogGenie  netlist.cir   M0 (D G S B) pmos4 | Q0 (C B E S) npn | D0 (anode cathode) diode |
                             R0 (a b) resistor. Pin orders as in the authors' own reader
                             (SPICE2GRAPH_full.py).
               ports.txt     the circuit's ports, written as the .subckt pin list
  Image2Net    netlist.json  component_type + port_connection. Pin orders as in the authors' own
                             writer (validation/utils_ged.py, generate_spectre_netlist_from_json):
                             MOS Drain Gate Source Body, BJT Collector Base Emitter, two-terminal
                             Pos Neg, diode/current In Out.

SPICE written:
  * header comments: id, name, book and page, original file and its pinned URL
  .subckt <id> <ports>      AnalogGenie only. Image2Net publishes no port list, so its netlists
                            are flat.
  Mxx D G S B nmos4|pmos4
  Qxx C B E npn|pnp         a substrate of 0 (AnalogGenie, always) is not written: a 3-node Q has
                            its substrate on 0 in SPICE, so the meaning is the same, and readers
                            that only know "Q c b e model" (e.g. PySpice) read it right
  Dxx anode cathode diode
  Rxx n1 n2 | Cxx | Lxx     no values: the sources have none
  Ixx n+ n-                 current flows from n+ through the source to n- (Image2Net In -> Out)
Image2Net devices have no names; they are named by letter in file order (M0, M1, ..., R0, ...).
Spectre escapes in net names ("Vout\\+") are unescaped ("Vout+").
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

LETTER = {"nmos": "M", "pmos": "M", "npn": "Q", "pnp": "Q", "diode": "D", "resistor": "R",
          "capacitor": "C", "inductor": "L", "isource": "I", "vsource": "V"}
TWO_PIN = ("P", "N")
PINS = {"nmos": ("D", "G", "S", "B"), "pmos": ("D", "G", "S", "B"),
        "npn": ("C", "B", "E", "SUB"), "pnp": ("C", "B", "E", "SUB"),
        "diode": ("A", "K"), "resistor": TWO_PIN, "capacitor": TWO_PIN, "inductor": TWO_PIN,
        "isource": TWO_PIN, "vsource": TWO_PIN}
REQUIRED = {"nmos": ("D", "G", "S", "B"), "pmos": ("D", "G", "S", "B"), "npn": ("C", "B", "E"),
            "pnp": ("C", "B", "E")}

AG_TYPES = {"nmos4": "nmos", "pmos4": "pmos", "npn": "npn", "pnp": "pnp", "diode": "diode",
            "resistor": "resistor", "capacitor": "capacitor", "inductor": "inductor"}
I2N_TYPES = {"NMOS": "nmos", "PMOS": "pmos", "NPN": "npn", "PNP": "pnp", "Diode": "diode",
             "Res": "resistor", "Cap": "capacitor", "Ind": "inductor", "Current": "isource",
             "Voltage": "vsource"}
I2N_PINS = {"Drain": "D", "Gate": "G", "Source": "S", "Body": "B", "Collector": "C", "Base": "B",
            "Emitter": "E", "Pos": "P", "Neg": "N", "Positive": "P", "Negative": "N",
            "In": "P", "Out": "N"}
I2N_DIODE = {"In": "A", "Out": "K"}

PIN_ORDER_NOTE = ("* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | "
                  "R C L node1 node2 | I n+ n- (current n+ -> source -> n-)")
BAD_NET = re.compile(r"[\s()=,;$]")


def unescape(net: str) -> str:
    """Spectre writes special characters in net names with a backslash: Vout\\+ means Vout+."""
    return re.sub(r"\\(.)", r"\1", net)


# ----------------------------------------------------------------------------- read the originals

def read_analoggenie(text: str) -> list[dict]:
    devices = []
    for line in text.splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"\s*(\S+)\s*\(([^)]*)\)\s*(\S+)\s*", line)
        if not m:
            raise ValueError(f"unreadable AnalogGenie line: {line!r}")
        name, nets, cell = m.group(1), m.group(2).split(), m.group(3)
        if cell not in AG_TYPES:
            raise ValueError(f"device type {cell!r} has no SPICE primitive")
        kind = AG_TYPES[cell]
        pins = PINS[kind]
        if kind in ("npn", "pnp") and len(nets) == 3:
            pins = pins[:3]
        if len(nets) != len(pins):
            raise ValueError(f"{len(nets)} nets for {cell}: {line!r}")
        devices.append({"name": name, "kind": kind, "pins": dict(zip(pins, map(unescape, nets)))})
    return devices


def read_image2net(golden: dict) -> list[dict]:
    devices, count = [], Counter()
    for d in golden["ckt_netlist"]:
        ctype = d["component_type"]
        if ctype not in I2N_TYPES:
            raise ValueError(f"device type {ctype!r} has no SPICE primitive")
        kind = I2N_TYPES[ctype]
        names = I2N_DIODE if kind == "diode" else I2N_PINS
        pins = {names[p]: unescape(n) for p, n in d["port_connection"].items()}
        letter = LETTER[kind]
        devices.append({"name": f"{letter}{count[letter]}", "kind": kind, "pins": pins})
        count[letter] += 1
    return devices


def read_source(fmt: str, text: str) -> list[dict]:
    """fmt "cir" (AnalogGenie) or "json" (Image2Net golden)."""
    return read_analoggenie(text) if fmt == "cir" else read_image2net(json.loads(text))


# ----------------------------------------------------------------------------- compatibility

def incompatibilities(devices: list[dict], ports: list[str]) -> list[str]:
    """Why the netlist cannot be written in SPICE exactly as the source gives it ([] = compatible)."""
    out = []
    for kind_set, what in ((("nmos", "pmos"), "MOS"), (("npn", "pnp"), "BJT")):
        short = [d["name"] for d in devices if d["kind"] in kind_set
                 and not all(p in d["pins"] for p in REQUIRED[d["kind"]])]
        if short:
            out.append(f"{what} with fewer pins than SPICE needs (body not given in the source): {' '.join(short)}")
    nets = {n for d in devices for n in d["pins"].values()} | set(ports)
    out += [f"net {n!r} has a character SPICE cannot take" for n in sorted(nets) if BAD_NET.search(n)]
    for what, names in (("net", nets), ("device", [d["name"] for d in devices])):
        low = Counter(n.lower() for n in names)
        out += [f"{what} names differ only in case (SPICE ignores case): {k}" for k, v in low.items() if v > 1]
    out += [f"{d['name']}: a {d['kind']} must start with {LETTER[d['kind']]} in SPICE"
            for d in devices if not d["name"].upper().startswith(LETTER[d["kind"]])]
    if len(set(ports)) != len(ports):
        out.append("duplicate port")
    return out


def check_source(fmt: str, text: str, ports: list[str] | None = None) -> list[str]:
    """Compatibility of an original netlist given as text ([] = fully SPICE-compatible)."""
    try:
        return incompatibilities(read_source(fmt, text), ports or [])
    except ValueError as e:
        return [str(e)]


# ----------------------------------------------------------------------------- write SPICE

def spice_line(dev: dict) -> tuple[str, bool]:
    """One SPICE device line; also says whether a substrate of 0 was left out."""
    kind, pins, name = dev["kind"], dev["pins"], dev["name"]
    if kind in ("nmos", "pmos"):
        return " ".join([name, *(pins[p] for p in "DGSB"), kind + "4"]), False
    if kind in ("npn", "pnp"):
        sub0 = pins.get("SUB") == "0"
        nodes = [pins[p] for p in PINS[kind] if p in pins and not (p == "SUB" and sub0)]
        return " ".join([name, *nodes, kind]), sub0
    if kind == "diode":
        return f"{name} {pins['A']} {pins['K']} diode", False
    return f"{name} {pins['P']} {pins['N']}", False


def ascii_text(s: str) -> str:
    return s.replace("·", "-").encode("ascii", "replace").decode("ascii")


def to_spice(cid: str, devices: list[dict], ports: list[str], header: list[str]) -> str:
    reasons = incompatibilities(devices, ports)
    if reasons:
        raise ValueError(f"{cid}: not fully SPICE-compatible: {'; '.join(reasons)}")
    lines, sub0 = [], []
    for dev in devices:
        line, s = spice_line(dev)
        lines.append(line)
        if s:
            sub0.append(dev["name"])
    head = [ascii_text(h) for h in header] + [PIN_ORDER_NOTE]
    if sub0:
        head.append(f"* Substrate of {' '.join(sub0)} is 0 in the source; not written, because "
                    "a 3-node Q has its substrate on 0 in SPICE.")
    sub = cid.replace("-", "_")
    body = ([f".subckt {sub} {' '.join(ports)}"] + lines + [f".ends {sub}"]) if ports else lines
    return "\n".join(head + body + [".end", ""])


# ----------------------------------------------------------------------------- read SPICE back

def read_spice(text: str) -> tuple[list[dict], list[str]]:
    """Independent reader for the files written above: devices (as in the original) and ports."""
    devices, ports = [], []
    for line in text.splitlines():
        tok = line.split()
        if not tok or tok[0].startswith("*"):
            continue
        key = tok[0].lower()
        if key == ".subckt":
            ports = tok[2:]
            continue
        if key in (".ends", ".end"):
            continue
        name, letter = tok[0], tok[0][0].upper()
        if letter == "M":
            d, g, s, b, model = tok[1:]
            devices.append({"name": name, "kind": model.removesuffix("4"),
                            "pins": {"D": d, "G": g, "S": s, "B": b}})
        elif letter == "Q":
            *nodes, model = tok[1:]
            pins = dict(zip(("C", "B", "E", "SUB"), nodes))
            pins.setdefault("SUB", "0")          # SPICE default for a 3-node Q
            devices.append({"name": name, "kind": model, "pins": pins})
        elif letter == "D":
            a, k, _ = tok[1:]
            devices.append({"name": name, "kind": "diode", "pins": {"A": a, "K": k}})
        else:
            kind = {"R": "resistor", "C": "capacitor", "L": "inductor", "I": "isource", "V": "vsource"}[letter]
            p, n = tok[1:]
            devices.append({"name": name, "kind": kind, "pins": {"P": p, "N": n}})
    return devices, ports


def with_default_substrate(devices: list[dict]) -> list[dict]:
    """BJTs whose source gives no substrate compare equal to SPICE's default 0."""
    return [{**d, "pins": {**d["pins"], "SUB": d["pins"].get("SUB", "0")}} if d["kind"] in ("npn", "pnp")
            else d for d in devices]


# ----------------------------------------------------------------------------- per dataset

def convert_set(set_dir: Path) -> list[dict]:
    set_dir = Path(set_dir)
    index = json.loads((set_dir / "index.json").read_text(encoding="utf-8"))
    (set_dir / "spice").mkdir(exist_ok=True)
    results = []
    for rec in index["circuits"]:
        cid = rec["id"]
        orig = set_dir / "original" / cid
        src = json.loads((orig / "source.json").read_text(encoding="utf-8"))
        res = {"id": cid, "ok": False, "spice": None}
        results.append(res)
        if (orig / "netlist.cir").exists():
            fmt, src_file = "cir", "netlist.cir"
            ports = (orig / "ports.txt").read_text(encoding="utf-8").split()
        elif (orig / "netlist.json").exists():
            fmt, src_file, ports = "json", "netlist.json", []
        else:
            res["problems"] = ["no original netlist"]
            continue
        raw = (orig / src_file).read_text(encoding="utf-8")
        res["problems"] = check_source(fmt, raw, ports)
        if res["problems"]:
            continue
        devices = read_source(fmt, raw)
        raw_nets = ([n for group in re.findall(r"\(([^)]*)\)", raw) for n in group.split()] if fmt == "cir" else
                    [n for d in json.loads(raw)["ckt_netlist"] for n in d["port_connection"].values()])
        page = ((src.get("page") or "").split(" keywords:")[0].splitlines() or [""])[0].strip()
        numeric = bool(re.fullmatch(r"[\d\s,\-]+", page))      # papers: the page file holds a citation
        header = [f"* {cid}: {rec.get('name', '')}",
                  f"* {rec.get('book') or src.get('book') or src['dataset']}"
                  + (f", page {page}" if page and numeric else "")]
        if page and not numeric:
            header.append(f"* From: {page}")
        header += [f"* Original netlist ({src['dataset']}, made by people): original/{cid}/{src_file}",
                   f"*   {src['urls'][src_file]}",
                   "* Converted to SPICE syntax by scripts/datasets/to_spice.py: same devices, pins and net names.",
                   "* No component values or device models: the source has none."]
        if not ports:
            header.append("* The source has no port list, so this netlist is flat (no .subckt).")
        changed = sorted({f"{n} -> {unescape(n)}" for n in raw_nets if unescape(n) != n})
        if changed:
            header.append(f"* Net names unescaped from Spectre syntax: {', '.join(changed)}")
        path = set_dir / "spice" / f"{cid}.sp"
        path.write_text(to_spice(cid, devices, ports, header), encoding="ascii", newline="\n")

        back = read_spice(path.read_text(encoding="ascii"))
        if back != (with_default_substrate(devices), ports):
            res["problems"] = ["read-back differs from the original"]
            continue
        res.update(ok=True, devices=len(devices), ports=len(ports), spice=f"spice/{cid}.sp")
    write_index(set_dir, index, {r["id"]: r for r in results})
    return results


def write_index(set_dir: Path, index: dict, results: dict[str, dict]) -> None:
    for rec in index["circuits"]:
        rec["spice"] = results[rec["id"]]["spice"]
    (set_dir / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    csv_path = set_dir / "index.csv"
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0].keys()) if rows else ["id"]
    if "spice" not in cols:
        cols.insert(cols.index("source_netlist") + 1 if "source_netlist" in cols else len(cols), "spice")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for row in rows:
            w.writerow({**row, "spice": results[row["id"]]["spice"] or ""})


def main() -> None:
    sets = sys.argv[1:] or [str(p.parent) for p in sorted((ROOT / "datasets").glob("*/spice"))]
    failed = False
    for s in sets:
        results = convert_set(Path(s) if Path(s).is_absolute() else ROOT / s)
        ok = sum(r["ok"] for r in results)
        print(f"{s}: {ok}/{len(results)} fully SPICE-compatible, written and checked against the original")
        for r in results:
            if not r["ok"]:
                failed = True
                print(f"  {r['id']}: {r['problems']}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
