"""Yaohui's real-circuit checks, run against this project's data (ISSUES_CN I-09).

Copied from members/Yeyaohui11/routing-schemdraw/tests/test_label_repair.py
(test_repair_real_short_cases_without_mutation, test_zero_limit_and_validation) and tests/test_quality.py
(test_real_short_case_improved_and_failure_reported). Those read <project>/data/subsets, the old layout,
so on project-integration (datasets/subsets) they are skipped. The members folder is read-only for the
team, so the copies live here with the new path; the assertions are unchanged.
"""
import copy
import tempfile
import sys
import warnings
from pathlib import Path
from unittest.mock import patch

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(PROJECT.parent / 'members/Yeyaohui11/routing-schemdraw'))
pytest.importorskip('schemdraw')

from agents.loop.mocks import MockEnv  # noqa: E402
from agents.place import place  # noqa: E402
from agents.rubric.structure_lite import analyze  # noqa: E402
from agents.spice import read_spice  # noqa: E402
from circuitviz.alessio import SchemdrawEnv  # noqa: E402
from circuitviz.label_repair import repair_shorts_with_labels  # noqa: E402
from circuitviz.quality import labels, net_label_leaders  # noqa: E402

PROTO20 = PROJECT / 'datasets' / 'subsets' / 'proto20' / 'spice'


def _spice(ident):
    p = PROTO20 / f'{ident}.sp'
    if not p.exists():
        pytest.skip('proto20 dataset unavailable')
    return read_spice(p)


def _circuit(ident):
    n = _spice(ident)
    return n, SchemdrawEnv().route(n, place(n, analyze(n)))


@pytest.mark.parametrize('ident', ['ag-734', 'ag-983'])
def test_repair_real_short_cases_without_mutation(ident):
    n, original = _circuit(ident)
    saved = copy.deepcopy(original)
    assert MockEnv().verify(n, original).shorts > 0
    fixed, changes = repair_shorts_with_labels(n, original)
    assert original == saved
    assert changes
    assert MockEnv().verify(n, fixed).exact
    assert fixed.labels
    text, clashes = labels(n, fixed)
    assert len(net_label_leaders(fixed, text)) == len(fixed.labels)
    assert not any(any('leader' in x for x in hits) for _, hits in clashes)
    with tempfile.TemporaryDirectory() as td, warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        path = Path(td) / 'schematic.svg'
        SchemdrawEnv().render(n, fixed, path)
        assert '<svg' in path.read_text()


def test_zero_limit_and_validation():
    n, original = _circuit('ag-734')
    fixed, changes = repair_shorts_with_labels(n, original, max_replacements=0)
    assert fixed == original and changes == []
    with pytest.raises(ValueError):
        repair_shorts_with_labels(n, original, max_replacements=-1)


def test_real_short_case_improved_and_failure_reported():
    n = _spice('ag-1006')
    layout = place(n, analyze(n))
    baseline = MockEnv()
    old = baseline.route(n, layout)
    env = SchemdrawEnv()
    improved = env.route(n, layout)
    assert baseline.verify(n, old).shorts == 2
    assert env.verify(n, improved).shorts == 0
    assert env.verify(n, improved).exact
    with patch('circuitviz.optimized_router.CandidateRouter.route_ordered', side_effect=ValueError('test failure')):
        fallback = env.route(n, layout)
    assert fallback == old
    assert any(c['status'] == 'failed' and c['error'] == 'test failure' for c in env.last_route_report['candidates'])
