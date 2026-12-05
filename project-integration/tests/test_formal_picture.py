"""The final report must inspect the SVG actually emitted by the pipeline."""
from pathlib import Path

from agents.loop.mocks import MockEnv
from agents.pipeline import run_from_spice


def test_generated_svg_is_requested_for_final_acceptance(tmp_path):
    class BrokenRenderer(MockEnv):
        def render(self, n, layout, path):
            Path(path).write_text('<svg><g/></svg>', encoding='utf-8')
            return str(path)

    source = Path(__file__).parent / 'data' / 'netlist_ir' / 'rc_divider.sp'
    result = run_from_spice(source, BrokenRenderer(), picture=str(tmp_path / 'drawing.svg'))
    assert result.acceptance['svg_status'] == 'unverifiable'
    assert result.acceptance['svg_reason'] == 'svg_unreadable'
