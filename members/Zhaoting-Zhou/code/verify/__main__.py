"""CLI: python -m verify <netlist.json> <layout.json> [-o report.json]
exit 0 = pass, 1 = fail, 2 = unverifiable"""
import argparse
import json
import sys

from .core import verify


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m verify")
    ap.add_argument("netlist")
    ap.add_argument("layout")
    ap.add_argument("-o", "--output")
    a = ap.parse_args(argv)
    rep = verify(json.load(open(a.netlist, encoding="utf-8")), json.load(open(a.layout, encoding="utf-8")))
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(rep["summary"])
    return {"pass": 0, "fail": 1}.get(rep["ir_status"], 2)


if __name__ == "__main__":
    sys.exit(main())
