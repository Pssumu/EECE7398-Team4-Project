"""
A minimal MCP server (JSON-RPC 2.0 over stdin/stdout, one message per line) that serves the L1
workbench's tools (agents/l1/workbench.py) to Claude Code. Started by Claude Code itself, from the
--mcp-config that agents/l1/claude_agent.py writes:

    python agents/l1/mcp_server.py SPEC.json

SPEC.json: {"spice": netlist path, "session": session JSON path, "pics": picture folder,
            "max_tries": int}. The server rebuilds the circuit's placement (deterministic: stage 2
analysis, stage 3 placement, routing), so Claude starts from exactly the drawing the code-only agent
starts from. Nothing but protocol messages goes to stdout (everything else goes to stderr).
"""
from __future__ import annotations

import base64
import json
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

EDIT_ITEM = {"type": "object", "description": "one edit: {\"op\": NAME, ...fields}", "additionalProperties": True}
TOOLS = [
    {"name": "look", "description": "The circuit (devices, nets, structure), the current drawing with exact pin "
     "positions, its numbers (Level 1 problems, wire length/bends/area, rubric, symmetry/grouping faults, whether "
     "the placement's grid is kept), the problems found with where they are, the REORDER scopes and tries left.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "picture", "description": "The picture of the current drawing, or of a candidate by its id.",
     "inputSchema": {"type": "object", "properties": {"candidate": {"type": "string", "description": "candidate id; empty = the current drawing"}}}},
    {"name": "try_edits", "description": "Apply a batch of edits on a copy of the current drawing (or of a candidate "
     "given as base), re-route every wire, verify and measure. Returns a candidate id and its numbers with the change "
     "against the current drawing, and whether it can be kept. Nothing changes until you keep it.",
     "inputSchema": {"type": "object", "properties": {
         "edits": {"type": "array", "minItems": 1, "maxItems": 12, "items": EDIT_ITEM},
         "base": {"type": "string", "description": "a candidate id to build on; empty = the current drawing"}},
         "required": ["edits"]}},
    {"name": "keep", "description": "Make a candidate the current drawing (refused only if it breaks connectivity "
     "or adds a symmetry/grouping fault). Other candidates are dropped, since they were measured against the old drawing.",
     "inputSchema": {"type": "object", "properties": {"candidate": {"type": "string"}}, "required": ["candidate"]}},
    {"name": "revert", "description": "Go back to an earlier kept drawing; 0 is the placement.",
     "inputSchema": {"type": "object", "properties": {"step": {"type": "integer", "minimum": 0}}, "required": ["step"]}},
    {"name": "netlist", "description": "The netlist read back from the drawing (geometry only: wires, pins, rails and "
     "written names), as SPICE, and every difference from the original netlist (shorts, nets drawn in pieces, missing "
     "devices) with where it is, which stage should change and how.",
     "inputSchema": {"type": "object", "properties": {"candidate": {"type": "string", "description": "candidate id; empty = the current drawing"}}}},
    {"name": "finish", "description": "The current drawing is final. Say in one or two sentences what you did and why you stop.",
     "inputSchema": {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}},
]


def load(spec_path: str):
    from agents.l1.workbench import Workbench
    from agents.loop.mocks import MockEnv
    from agents.place import place
    from agents.rubric.structure_lite import analyze
    from agents.spice import read_spice
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    n = read_spice(spec["spice"])
    s = analyze(n)
    env = MockEnv()
    return Workbench(n, place(n, s), s, env, Path(spec["pics"]), spec.get("max_tries", 80), Path(spec["session"]))


def call(wb, name: str, args: dict) -> list[dict]:
    if name == "look":
        return [{"type": "text", "text": wb.look()}]
    if name == "picture":
        path = wb.picture(args.get("candidate", "") or "")
        data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
        return [{"type": "image", "data": data, "mimeType": "image/png"}]
    if name == "try_edits":
        return [{"type": "text", "text": wb.try_edits(args.get("edits") or [], args.get("base", "") or "")}]
    if name == "keep":
        return [{"type": "text", "text": wb.keep(args["candidate"])}]
    if name == "revert":
        return [{"type": "text", "text": wb.revert(int(args["step"]))}]
    if name == "netlist":
        return [{"type": "text", "text": wb.netlist(args.get("candidate", "") or "")}]
    if name == "finish":
        return [{"type": "text", "text": wb.finish(args.get("summary", ""))}]
    raise ValueError(f"unknown tool {name!r}")


def main() -> None:
    out = sys.stdout
    sys.stdout = sys.stderr                      # stray prints must not corrupt the protocol
    wb = load(sys.argv[1])

    def send(msg: dict) -> None:
        out.write(json.dumps(msg) + "\n")
        out.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:                          # a notification: no answer
            continue
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}}, "serverInfo": {"name": "l1", "version": "1"}}})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            try:
                content = call(wb, params.get("name"), params.get("arguments") or {})
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": content, "isError": False}})
            except Exception as err:             # the tool's error goes back to Claude, the server keeps running
                traceback.print_exc()
                send({"jsonrpc": "2.0", "id": mid, "result": {
                    "content": [{"type": "text", "text": f"error: {err}"}], "isError": True}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}})


if __name__ == "__main__":
    main()
