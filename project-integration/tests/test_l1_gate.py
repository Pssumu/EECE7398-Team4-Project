"""Tests for the L1 gate's grid and edge rules and the proposal's score as L1's objective
(agents/l1/loop.py), and the router keeping wires inside the rails. They never call Claude.
Run:  python -m pytest tests   (or)   python tests/test_l1_gate.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.dsl.apply import apply  # noqa: E402
from agents.l1.loop import HARD, L1Config, grid_kept, grid_of, objective_score, run_l1  # noqa: E402
from agents.l1.rule_agent import RuleL1Agent  # noqa: E402
from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.checks import score_all  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402

ENV = MockEnv()


def _one(cid):
    n = read_spice(next(ROOT.glob(f"datasets/*/spice/{cid}.sp")))
    s = analyze(n)
    return n, s, ENV.route(n, place(n, s))


def test_gate_keeps_rows_columns_and_edge_ports():
    n, s, lay = _one("ag-1006")
    g = grid_of(n, lay)
    assert grid_kept(n, lay, g) is None
    row_mate = apply([{"op": "MOVE", "items": ["M7"], "dx": 0, "dy": 1}], n, lay, s).layout
    assert grid_kept(n, row_mate, g).startswith("grid:")                 # a part lifted off its row
    side = apply([{"op": "MOVE", "items": ["M7"], "dx": 1, "dy": 0}], n, lay, s).layout
    assert grid_kept(n, side, g).startswith("grid:")                     # ... or off its column
    whole = apply([{"op": "REORDER", "scope": "AX1", "swap": 0}], n, lay, s).layout
    assert grid_kept(n, whole, g) is None                                # whole columns may move
    edge_net = g["edge"][0][0]
    inside = apply([{"op": "MOVE", "items": [f"port:{edge_net}"], "dx": 6 if g["edge"][0][2] == "left" else -6, "dy": 0}],
                   n, lay, s).layout
    assert grid_kept(n, inside, g).startswith("edge:")


def test_wires_stay_between_the_rails():
    for cid in ("ag-1006", "ag-749", "ag-983"):
        n, s, lay = _one(cid)
        top, bottom = min(r.y for r in lay.rails), max(r.y for r in lay.rails)
        assert all(top <= y <= bottom for w in lay.wires for _, y in w.points), cid


def test_score_objective_keeps_the_hard_metrics():
    n, s, lay = _one("ag-142")
    r = run_l1(n, place(n, s), s, ENV, RuleL1Agent(), L1Config(objective="score"))
    start, end = ENV.metrics(n, lay), ENV.metrics(n, r.layout)
    assert all(end[k] <= start[k] for k in HARD)
    o0 = objective_score(start, score_all(n, lay, s)[1] and {k: v.score for k, v in score_all(n, lay, s)[0].items()}, start, L1Config().weights)
    o1 = objective_score(end, {k: v.score for k, v in score_all(n, r.layout, s)[0].items()}, start, L1Config().weights)
    assert o1 <= o0 + 1e-9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
