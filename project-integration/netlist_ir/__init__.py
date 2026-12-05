"""netlist.json IR v0 (ir_version 0.2): the connectivity truth, and the bridge to agents/ir.py.

    parser.py    SPICE -> netlist.json (0.2)            parse_file / parse_text, ParseError
    roles.py     net role hints (drawing only, never connectivity)
    check.py     schema + cross-reference rules          check / validate, IRError
    adapter.py   0.2 -> agents.ir.Netlist (schema 0.1)   to_netlist, AdapterError

Copied into the shared project from members/Zhaoting-Zhou/code on 2026-12-03 (parser, roles,
check) and extended; see project/change_logs/2026-12-03_shared_work/.
"""
from .check import IRError, check, validate
from .parser import IR_VERSION, ParseError, parse_file, parse_text

__all__ = ["IR_VERSION", "IRError", "ParseError", "check", "parse_file", "parse_text", "validate"]
