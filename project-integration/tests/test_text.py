"""Tests for where names go in the stand-in picture (agents/loop/text_place.py) and the Level 1 count
"text_clashes".  Run:  python -m pytest tests   (or)   python tests/test_text.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.examples import five_t_ota  # noqa: E402
from agents.ir import Layout, NetLabel, Wire  # noqa: E402
from agents.loop.gate import gate  # noqa: E402
from agents.loop.interfaces import VerifyResult  # noqa: E402
from agents.loop.mocks import HARD, MockEnv  # noqa: E402
from agents.loop.text_place import place_text, text_clashes  # noqa: E402
from scripts.pipeline.check_text_clearance import drawn  # noqa: E402

N = five_t_ota()[0]


def _sheet(labels, wires):
    return Layout("t", placements=[], labels=labels, wires=wires)


def test_a_name_moves_off_a_wire_to_a_clear_side():
    # a wire of another net runs just above the point, through the usual spot (above-right)
    lay = _sheet([NetLabel("X", 30, 30)], [Wire("Y", [(25, 29), (40, 29)])])
    (t,) = place_text(N, lay)
    assert t.box[1] > 30                          # below the point now
    assert text_clashes(N, lay) == []


def test_two_names_at_neighbouring_points_are_kept_apart():
    lay = _sheet([NetLabel("AAA", 30, 30), NetLabel("BBB", 31, 30)], [])
    a, b = place_text(N, lay)
    assert not (max(a.box[0], b.box[0]) < min(a.box[2], b.box[2]) and max(a.box[1], b.box[1]) < min(a.box[3], b.box[3]))
    assert text_clashes(N, lay) == []


def test_a_name_with_no_room_is_counted():
    walls = [Wire("Y", [(20, 29), (40, 29)]), Wire("Y", [(20, 31), (40, 31)]),
             Wire("Z", [(29, 20), (29, 40)]), Wire("Z", [(31, 20), (31, 40)])]
    lay = _sheet([NetLabel("LONGNAME", 30, 30)], walls)
    assert len(text_clashes(N, lay)) == 1
    assert MockEnv().metrics(N, lay)["text_clashes"] == 1
    assert MockEnv(text="fixed").metrics(N, lay)["text_clashes"] == 0      # the old stand-in: no count


def test_the_drawn_text_stays_inside_the_planned_boxes():
    n, _, lay = five_t_ota()
    env = MockEnv()
    lay = env.route(n, lay)
    planned = place_text(n, lay)
    fig, ax = env.draw(n, lay)
    for p, d in zip(planned, drawn(fig, ax, [(t.kind, t.owner) for t in planned])):
        assert p.text == d.text
        assert d.box[0] >= p.box[0] - 0.05 and d.box[1] >= p.box[1] - 0.05
        assert d.box[2] <= p.box[2] + 0.05 and d.box[3] <= p.box[3] + 0.05


def test_the_gate_refuses_an_edit_that_adds_a_text_clash():
    base = dict.fromkeys(HARD, 0.0) | {"wire_length": 100.0, "bends": 10.0, "area": 400.0}
    d = gate(VerifyResult(True, []), base | {"text_clashes": 1.0}, 0.9, base, 0.5)
    assert not d.accepted and "text_clashes" in d.reason
    assert gate(VerifyResult(True, []), base, 0.9, base, 0.5).accepted


def test_text_modes():
    try:
        MockEnv(text="other")
    except ValueError:
        pass
    else:
        raise AssertionError("an unknown text mode must be refused")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
