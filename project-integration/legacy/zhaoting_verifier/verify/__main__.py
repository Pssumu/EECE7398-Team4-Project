"""CLI: python -m verify <netlist.json> <layout.json> [--svg drawing.svg] [-o report.json]

exit 0 = every requested layer passes, 1 = a layer fails,
     2 = none fails but a requested layer is unverifiable, 3 = the verifier itself crashed.
The IR layer is always requested; the SVG layer only with --svg."""
import argparse
import json
import sys
import traceback

from .core import exit_code, verify


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m verify")
    ap.add_argument("netlist")
    ap.add_argument("layout")
    ap.add_argument("--svg", help="drawing to check (SVG layer); omit to check the IR layer only")
    ap.add_argument("-o", "--output")
    a = ap.parse_args(argv)
    try:
        svg = None
        if a.svg:
            try:
                svg = open(a.svg, encoding="utf-8").read()
            except FileNotFoundError:
                svg = ""                      # requested but missing: reported, not a crash
        rep = verify(json.load(open(a.netlist, encoding="utf-8")),
                     json.load(open(a.layout, encoding="utf-8")), svg=svg)
    except Exception:
        traceback.print_exc()
        return 3
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(rep["summary"])
    return exit_code(rep, svg_requested=bool(a.svg))


if __name__ == "__main__":
    sys.exit(main())
