"""Tests for the Manhattan maze router (agents/loop/maze.py, proposal stage 4) and stage 3's column
ordering as an edit for the L1 agents (agents/place/order.py, REORDER). They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_route_order.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.dsl.apply import apply  # noqa: E402
from agents.l1.loop import L1View, problems  # noqa: E402
from agents.l1.model_agent import build_prompt  # noqa: E402
from agents.l1.rule_agent import RuleL1Agent  # noqa: E402
from agents.loop.maze import Grid  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.place.order import scopes  # noqa: E402
from agents.rubric.structural import faults  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def _one(cid):
    n = read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))
    s = analyze(n)
    return n, s, place(n, s)


def test_maze_goes_around_a_symbol_and_crosses_rather_than_runs_along():
    g = Grid([(4, -2, 8, 2)], (-5, -10, 20, 10))                 # a symbol between start and goal
    g.add_path("B", [(10, -8), (10, 8)])                          # another net, vertical
    path = g.search("A", (0, 0), [(14, 0)])
    assert path[0] == (0, 0) and path[-1] == (14, 0)
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        assert x0 == x1 or y0 == y1                               # Manhattan
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1):
                assert not (4 <= x <= 8 and -2 <= y <= 2)         # never through the symbol
                assert not (x == 10 and x0 == x1)                 # never along net B
    assert g.search("A", (0, 0), [(6, 0)]) is None                # an end walled in by the symbol


def test_maze_router_is_the_default_and_cleaner_than_the_detours():
    assert ENV.router == "maze"
    detour = MockEnv(router="detour")
    total = [0, 0]
    for cid in ("ag-1006", "ag-734", "ag-749"):
        n, s, lay = _one(cid)
        a, b = ENV.route(n, lay), detour.route(n, lay)
        assert ENV.verify(n, a).ok and not [w for w in a.wires for p, q in zip(w.points, w.points[1:])
                                            if p[0] != q[0] and p[1] != q[1]]
        ma, mb = ENV.metrics(n, a), detour.metrics(n, b)
        # what the maze guarantees: never more wires through parts or touching another net (both
        # can be 0); crossings may rise where that costs a detour, so the total only falls over the three
        assert ma["net_contacts"] + ma["through_symbols"] <= mb["net_contacts"] + mb["through_symbols"], cid
        total[0] += problems(ma)
        total[1] += problems(mb)
    assert total[0] < total[1], total


def test_reorder_by_barycentre_reduces_problems_and_keeps_symmetry():
    n, s, lay = _one("ag-983")
    before = problems(ENV.metrics(n, ENV.route(n, lay)))
    r = apply([{"op": "REORDER", "scope": "S1"}], n, lay, s)
    assert not r.rejected
    routed = ENV.route(n, r.layout)
    assert ENV.verify(n, routed).ok and problems(ENV.metrics(n, routed)) < before - 10
    n, s, lay = _one("ag-1006")                                   # inside a symmetry group: mirrored
    r = apply([{"op": "REORDER", "scope": "AX1", "swap": 0}], n, lay, s)
    assert not r.rejected and faults(n, ENV.route(n, r.layout), s) == {"SYM": 0, "GRP": 0}
    xs = lambda L: (min(p.x for p in L.placements), max(p.x for p in L.placements))   # noqa: E731
    assert xs(r.layout) == xs(lay)                                 # the drawing keeps its width
    bad = apply([{"op": "REORDER", "scope": "AX9"}], n, lay, s)
    assert bad.rejected and "unknown scope" in bad.rejected[0][1]


def test_both_l1_agents_get_the_ordering_tool():
    n, s, lay = _one("ag-983")
    routed = ENV.route(n, lay)
    view = L1View(ENV.metrics(n, routed), [], [], 0)
    first = RuleL1Agent().propose(n, routed, s, view)
    assert first and all(b[0]["op"] == "REORDER" for b in first)  # a pass starts with stage 3's tool
    assert {b[0]["scope"] for b in first} == {sc for sc, _ in scopes(n, routed, s)}
    prompt = build_prompt(n, routed, s, view)
    listed = ", ".join(f"{sc} ({k} columns)" for sc, k in scopes(n, routed, s))
    assert "REORDER(scope" in prompt and f"REORDER scopes in this drawing: {listed}." in prompt


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
