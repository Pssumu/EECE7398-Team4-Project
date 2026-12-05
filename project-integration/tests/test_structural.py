"""Tests for the structural correctness checks (agents/rubric/structural.py).
Run:  python -m pytest tests   (or)   python tests/test_structural.py"""
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents.dsl import apply_one  # noqa: E402
from agents.dsl.geometry import FLIP_H, transform_orientation  # noqa: E402
from agents.eval.gallery_adapter import load_gallery  # noqa: E402
from agents.eval.perturb import device_into_stage, mirror_drawing  # noqa: E402
from agents.examples import five_t_ota  # noqa: E402
from agents.rubric.structural import check_all, faults  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402


def _moved(layout, dev, fn):
    out = copy.deepcopy(layout)
    fn(next(p for p in out.placements if p.device == dev))
    return out


def test_symmetric_ota_has_no_faults():
    n, _, l = five_t_ota()
    s = analyze(n)
    assert faults(n, l, s) == {"SYM": 0, "GRP": 0}
    assert check_all(n, l, s)["SYM"].items >= 3          # pair row, loads row, halves, mirror


def test_sym_catches_each_fault():
    n, _, l = five_t_ota()
    s = analyze(n)
    off_row = _moved(l, "M2", lambda p: setattr(p, "y", p.y - 3))
    assert any("not on one row" in v for _, v in check_all(n, off_row, s)["SYM"].violations)
    crossed = apply_one({"op": "SWAP", "a": "M3", "b": "M4"}, n, l, s)
    assert any("crossed" in v for _, v in check_all(n, crossed, s)["SYM"].violations)
    same_way = _moved(l, "M2", lambda p: transform_orientation(p, FLIP_H))
    assert any("mirror images" in v for _, v in check_all(n, same_way, s)["SYM"].violations)


def test_grp_catches_a_device_inside_another_stage():
    n, l, _ = load_gallery(ROOT / "datasets/gallery-download/entries/ag-142.json")
    s = analyze(n)
    assert faults(n, l, s)["GRP"] == 0
    broken = device_into_stage(n, l, s)
    assert faults(n, broken, s)["GRP"] > 0
    assert "sits inside stage" in check_all(n, broken, s)["GRP"].violations[0][1]


def test_mirroring_the_drawing_changes_nothing():
    for cid in ("ag-142", "ag-364", "ag-1028"):
        n, l, _ = load_gallery(ROOT / f"datasets/gallery-download/entries/{cid}.json")
        s = analyze(n)
        assert faults(n, mirror_drawing(n, l, s), s) == faults(n, l, s), cid


def test_textbook_stagger_is_a_fault_but_only_never_worse_is_enforced():
    # Allen & Holberg draw this differential pair on two rows with both gates left (step P):
    # the check reports it, and the gate only forbids making it worse.
    n, l, _ = load_gallery(ROOT / "datasets/gallery-download/entries/ag-1028.json")
    assert faults(n, l, analyze(n))["SYM"] > 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
