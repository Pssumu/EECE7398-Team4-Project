"""ISSUES_CN I-01: a net with several ports must pass the SVG layer when drawn by the formal renderer."""
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(PROJECT.parent / 'members/Yeyaohui11/routing-schemdraw'))
pytest.importorskip('schemdraw')

from acceptance.convert import verify_layout  # noqa: E402
from agents.ir import Layout, load_json  # noqa: E402
from agents.spice import read_spice  # noqa: E402
from agents.ye_render import SchemdrawEnv  # noqa: E402
from netlist_ir import parse_file  # noqa: E402

# ag-88 (VB1 x3), ag-389 (VCLK1 x2), ag-1038 (VLATCH2 x3): layout.ports not in (net, x, y) order
CASES = ['ag-88', 'ag-389', 'ag-1038']


@pytest.mark.parametrize('cid', CASES)
def test_repeated_ports_pass_svg_layer(cid, tmp_path):
    spice = PROJECT / 'datasets/subsets/proto20/spice' / f'{cid}.sp'
    saved = PROJECT / 'results/runs/verify_l1_claude_runs/run2' / cid / 'layout.json'
    if not (spice.exists() and saved.exists()):
        pytest.skip('proto20 data or the saved layout is unavailable')
    layout = load_json(Layout, saved)
    assert layout.ports != sorted(layout.ports, key=lambda p: (p.net, p.x, p.y))  # the case the fix is for
    before = list(layout.ports)
    svg = tmp_path / 'drawing.svg'
    SchemdrawEnv(formal_svg=True).render(read_spice(spice), layout, svg)
    assert layout.ports == before                                                 # the input is not changed
    rep = verify_layout(parse_file(spice), layout, svg=svg.read_text(encoding='utf-8'), n=read_spice(spice))
    assert (rep['ir_status'], rep['svg_status']) == ('pass', 'pass'), rep['summary']
