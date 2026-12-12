"""Local ground symbols must remain readable and electrically verifiable."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
pytest.importorskip('schemdraw')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agents.formal_support import formal_report, merge_overlaps
from agents.ir import Wire
from agents.place import place
from agents.rubric.structure_lite import analyze
from acceptance.delivery import deliver_verified
from circuitviz.alessio import SchemdrawEnv
from circuitviz.local_ground import GroundStyleEnv, local_ground_candidate
from netlist_ir import parse_file
from netlist_ir.adapter import to_netlist


@pytest.fixture
def example():
    truth = parse_file(ROOT / 'tests/data/netlist_ir/l2_reference_style.sp')
    n = to_netlist(truth)
    raw = SchemdrawEnv(formal_svg=True)
    layout = raw.route(n, place(n, analyze(n)))
    return truth, n, raw, layout


def test_multiple_ground_symbols_survive_actual_svg_acceptance(example, tmp_path):
    truth, n, raw, layout = example
    candidate, points = local_ground_candidate(n, layout)
    assert candidate is not None and len(points) == 2
    assert not any(r.net == '0' for r in candidate.rails)
    env = GroundStyleEnv(raw)
    env.register(candidate, points)
    report = formal_report(env, truth, n, candidate)
    assert report['ir_status'] == report['svg_status'] == 'pass'
    path = tmp_path / 'drawn.svg'
    env.render(n, candidate, path)
    # One ground net: each symbol is a textbook ground, one leader and three bars, no text.
    import xml.etree.ElementTree as ET
    groups = [g for g in ET.parse(path).getroot() if g.get('data-kind') == 'ground']
    assert len(groups) == 2
    assert all(len([x for x in g if x.tag.endswith('line')]) == 4 for g in groups)
    assert not any(x.tag.endswith('text') for g in groups for x in g)
    # A ground symbol moved off its pin must be rejected by the SVG checker.
    from acceptance.convert import verify_layout
    tree = ET.parse(path)
    group = next(g for g in tree.getroot() if g.get('data-kind') == 'ground')
    for x in group:
        for k in ('x1', 'x2'):
            x.set(k, str(float(x.get(k)) + 2 * candidate.grid))
    bad_svg = ET.tostring(tree.getroot(), encoding='unicode')
    assert verify_layout(truth, candidate, svg=bad_svg, n=n)['svg_status'] != 'pass'


def test_unnamed_ground_needs_exactly_one_ground_net(example, tmp_path):
    """The SVG reader names an unnamed ground symbol from the netlist's one ground net."""
    import copy
    truth, n, raw, layout = example
    candidate, points = local_ground_candidate(n, layout)
    candidate, _ = merge_overlaps(candidate)        # as formal_report exports it
    env = GroundStyleEnv(raw)
    env.register(candidate, points)
    path = tmp_path / 'drawn.svg'
    env.render(n, candidate, path)
    from acceptance.convert import verify_layout
    assert verify_layout(truth, candidate, svg=path.read_text(), n=n)['svg_status'] == 'pass'
    two = copy.deepcopy(truth)          # the same drawing, judged against a truth with two ground nets
    other = next(k for k, v in two['nets'].items() if (v.get('role') or {}).get('kind') != 'ground')
    two['nets'][other]['role'] = {**(two['nets'][other].get('role') or {}), 'kind': 'ground'}
    report = verify_layout(two, candidate, svg=path.read_text(), n=n)
    assert report['svg_status'] == 'fail'
    assert any(d['kind'] == 'ground_ambiguous' for d in report['diffs'])


def test_obstructed_ground_falls_back_to_rail(example):
    _, n, _, layout = example
    candidate, points = local_ground_candidate(n, layout)
    assert candidate is not None
    rail_y = next(r.y for r in layout.rails if r.net == '0')
    assert all(y != rail_y for _, _, y in points)              # right under the pins
    # A wire just under the pins: the symbols go where the ground wires reach the rail instead.
    for _, x, y in points:
        layout.wires.append(Wire('Vin', [(x-2, y+1), (x+2, y+1)]))
    tapped, taps = local_ground_candidate(n, layout)
    assert tapped is not None and taps and all(y == rail_y for _, _, y in taps)
    assert not any(r.net == '0' for r in tapped.rails)
    assert any(w.net == '0' for w in tapped.wires)             # the routed ground wires stay
    # Under the rail too: the rail is kept.
    for _, x, y in taps:
        layout.wires.append(Wire('Vin', [(x-2, y+1), (x+2, y+1)]))
    blocked, points = local_ground_candidate(n, layout)
    assert blocked is None and not points
    assert any(r.net == '0' for r in layout.rails)


def test_rejected_styled_svg_keeps_original_layout(example, tmp_path):
    truth, n, raw, layout = example
    candidate, points = local_ground_candidate(n, layout)
    assert candidate is not None
    class RejectStyled(GroundStyleEnv):
        def render(self, n, layout, path):
            if self.points_for(layout):
                raise ValueError('synthetic styled rendering failure')
            return super().render(n, layout, path)
    env = RejectStyled(raw)
    env.register(candidate, points)
    manifest = deliver_verified(truth, n, [('final', candidate), ('final', layout)], env, tmp_path / 'delivery')
    assert manifest['delivered_from'] == 'final'
    assert len(manifest['attempts']) == 2
    assert manifest['attempts'][0]['reason'] == 'synthetic styled rendering failure'
    assert manifest['attempts'][1]['svg_status'] == 'pass'
    delivered = json.loads((tmp_path / 'delivery/layout.json').read_text())
    assert any(r['net'] == '0' for r in delivered['rails'])


def test_local_ground_cli_records_delivery(example, tmp_path):
    script = ROOT / 'scripts/deliver_schematic.py'
    if not script.exists():
        script = ROOT / 'scripts/delivery/deliver_schematic.py'
    out = tmp_path / 'result'
    subprocess.run([sys.executable, str(script), str(ROOT/'tests/data/netlist_ir/l2_reference_style.sp'),
                    '--out', str(out), '--optimize', '--l1-iters', '1', '--l2-rounds', '3',
                    '--local-ground'], check=True, capture_output=True, text=True)
    manifest = json.loads((out/'delivery.json').read_text())
    assert manifest['ir_status'] == manifest['svg_status'] == 'pass'
    assert manifest['local_ground'] == {'requested': True, 'applied': True, 'symbols': 2}
