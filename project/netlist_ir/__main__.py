"""CLI.
    python -m netlist_ir parse IN.sp -o netlist.json [--top NAME]    SPICE -> 0.2 (exit 2 = parse_failed)
    python -m netlist_ir check netlist.json [...]                     schema + rules (exit 1 = invalid)
    python -m netlist_ir adapt netlist.json -o netlist.ir.json        0.2 -> agents/ir.py (exit 2 = refused)
"""
import argparse
import json
import sys

from .check import check
from .parser import ParseError, dump, parse_file


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m netlist_ir")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse")
    p.add_argument("netlist")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--top")
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    a = sub.add_parser("adapt")
    a.add_argument("netlist")
    a.add_argument("-o", "--output", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "parse":
        try:
            ir = parse_file(args.netlist, top=args.top)
        except ParseError as e:
            print(f"parse_failed ({e.code}): {e}", file=sys.stderr)
            return 2
        dump(ir, args.output)
        print(f"wrote {args.output}: {len(ir['devices'])} devices, {len(ir['nets'])} nets, "
              f"{len(ir['warnings'])} warning(s)")
        return 0
    if args.cmd == "check":
        bad = 0
        for f in args.files:
            problems = check(json.loads(open(f, encoding="utf-8").read()))
            print(f"{f}: {'ok' if not problems else 'INVALID'}")
            for line in problems:
                print(f"  - {line}")
            bad += bool(problems)
        return 1 if bad else 0
    from agents.ir import save_json
    from .adapter import AdapterError, to_netlist
    try:
        n = to_netlist(json.loads(open(args.netlist, encoding="utf-8").read()))
    except AdapterError as e:
        for prob in e.problems:
            print(f"refused ({prob['code']}): {prob['message']}", file=sys.stderr)
        return 2
    save_json(n, args.output)
    print(f"wrote {args.output}: {len(n.devices)} devices")
    return 0


if __name__ == "__main__":
    sys.exit(main())
