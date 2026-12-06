"""CLI: python -m ir <netlist.json> [...]  (exit 0 = all valid)"""
import json
import sys

from .check import check


def main(argv=None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print("usage: python -m ir <netlist.json> [...]", file=sys.stderr)
        return 2
    bad = 0
    for p in paths:
        problems = check(json.loads(open(p).read()))
        if problems:
            bad += 1
            print(f"{p}: INVALID")
            for line in problems:
                print(f"  - {line}")
        else:
            print(f"{p}: ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
