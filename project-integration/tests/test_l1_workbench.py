"""Tests for the L1 workbench Claude drives (agents/l1/workbench.py) and its MCP server's tool list.
They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_l1_workbench.py"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.l1.loop import problems  # noqa: E402
from agents.l1.workbench import Workbench, replay  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()
SPICE = next(ROOT.glob("datasets/*/spice/ag-142.sp"))


def _bench(tmp):
    n = read_spice(SPICE)
    s = analyze(n)
    placed = place(n, s)
    return n, s, placed, Workbench(n, placed, s, ENV, Path(tmp) / "pics", max_tries=10, session=Path(tmp) / "s.json")


def test_veto_only_on_correctness():
    with tempfile.TemporaryDirectory() as tmp:
        n, s, placed, wb = _bench(tmp)
        out = wb.try_edits([{"op": "MOVE", "items": ["R0"], "dx": 0, "dy": 2}])   # breaks R0/R2's mirror
        assert "CANNOT BE KEPT: shorts 0 at the start -> 1" in out and "SYM 1" in out   # also a short
        assert wb.keep("c1").startswith("refused")
        out = wb.try_edits([{"op": "NAME", "net": "net37"}])          # an L2 edit
        assert "not an L1 edit" in out and wb.tries == 2
        out = wb.try_edits([{"op": "MOVE", "items": ["port:VIN1"], "dx": -2, "dy": 0}])
        assert "can be kept" in out


def test_keep_revert_and_replay():
    with tempfile.TemporaryDirectory() as tmp:
        n, s, placed, wb = _bench(tmp)
        wb.try_edits([{"op": "MOVE", "items": ["port:VIN1"], "dx": -2, "dy": 0}])
        wb.try_edits([{"op": "MOVE", "items": ["port:VOUT2"], "dx": 2, "dy": 0}], base="c1")
        assert wb.keep("c2").startswith("kept c2 as step 1")
        assert len(wb.cur.chain) == 2
        lay = replay(n, placed, s, ENV, wb.cur.chain)
        assert problems(ENV.metrics(n, lay)) == problems(wb.cur.metrics)
        wb.revert(0)
        assert wb.cur is wb.start
        wb.finish("test")
        sess = json.loads((Path(tmp) / "s.json").read_text(encoding="utf-8"))
        assert sess["finished"] == "test" and [e["tool"] for e in sess["events"]][-1] == "finish"


def test_server_lists_the_tools():
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "spec.json"
        spec.write_text(json.dumps({"spice": str(SPICE), "session": str(Path(tmp) / "s.json"),
                                    "pics": str(Path(tmp) / "pics"), "max_tries": 3}))
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope", "arguments": {}}}]
        p = subprocess.run([sys.executable, str(ROOT / "agents" / "l1" / "mcp_server.py"), str(spec)],
                           input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, timeout=300)
        out = [json.loads(line) for line in p.stdout.splitlines()]
        assert [m["id"] for m in out] == [1, 2, 3]                        # no answer to the notification
        assert [t["name"] for t in out[1]["result"]["tools"]] == ["look", "picture", "try_edits", "keep", "revert", "netlist", "finish"]
        assert out[2]["result"]["isError"] is True


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
