"""CLI: python -m parser <netlist.sp> -o <out.netlist.json>"""
import argparse
import sys

from .core import ParseError, dump, parse_file


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m parser", description="SPICE -> netlist.json")
    ap.add_argument("netlist")
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args(argv)
    try:
        ir = parse_file(args.netlist)
    except ParseError as e:
        print(f"parse_failed: {e}", file=sys.stderr)
        return 2
    dump(ir, args.output)
    print(f"wrote {args.output}: {len(ir['devices'])} devices, {len(ir['nets'])} nets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
