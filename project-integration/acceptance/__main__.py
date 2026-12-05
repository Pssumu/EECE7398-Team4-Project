"""CLI: python -m acceptance <netlist.json> <layout.json> [--svg drawing.svg] [-o report.json]

exit 0 = every requested layer passes, 1 = a layer fails,
     2 = none fails but a requested layer is unverifiable (including an input file that cannot be
         read: bad JSON, wrong version or fields), 3 = the verifier itself crashed.
The IR layer is always requested; the SVG layer only with --svg.
layout.json may be the verifier's input (layout_version 0.1-draft) or an agents/ir.py Layout
(schema_version 0.1); the latter is converted (acceptance/convert.py, shared junction rule)."""
import argparse
import json
import sys
import traceback

from .core import exit_code, input_error, svg_unreadable, verify


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m acceptance")
    ap.add_argument("netlist")
    ap.add_argument("layout")
    ap.add_argument("--svg", help="drawing to check (SVG layer); omit to check the IR layer only")
    ap.add_argument("-o", "--output")
    a = ap.parse_args(argv)
    try:
        svg, svg_problem = None, None
        if a.svg:
            try:
                svg = open(a.svg, encoding="utf-8").read()
            except FileNotFoundError:
                svg = ""                      # requested but missing: reported, not a crash
            except (OSError, UnicodeDecodeError) as e:
                svg_problem = f"{a.svg} cannot be read: {e}"   # IR layer still judged (finding 11)
        rep = None
        try:
            netlist = json.load(open(a.netlist, encoding="utf-8"))
        except (OSError, ValueError) as e:
            rep = input_error("netlist", str(e), bool(a.svg))
        if rep is None:
            try:
                layout = json.load(open(a.layout, encoding="utf-8"))
            except (OSError, ValueError) as e:
                rep = input_error("layout", str(e), bool(a.svg))
        if rep is None and isinstance(layout, dict) and "schema_version" in layout and "layout_version" not in layout:
            from agents.ir import IRFormatError, Layout, load_json
            from .convert import verify_layout
            try:
                lay = load_json(Layout, a.layout)
            except (IRFormatError, ValueError, TypeError, KeyError) as e:
                reason = "unsupported_version" if layout.get("schema_version") != "0.1" else None
                rep = input_error("layout", str(e), bool(a.svg), reason)
            else:
                rep = verify_layout(netlist, lay, svg=svg)
        elif rep is None:
            rep = verify(netlist, layout, svg=svg)
        if svg_problem and rep.get("ir_reason") is None:
            rep = svg_unreadable(rep, svg_problem)
        elif svg_problem:
            rep["svg_reason"] = rep["svg_reason"] if rep["svg_reason"] != "not_requested" else "svg_unreadable"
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
