"""Local supply labels stay readable and agree with the original netlist."""
import json
import subprocess
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

import pytest
pytest.importorskip('schemdraw')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from acceptance.convert import verify_layout
from acceptance.delivery import deliver_verified
from agents.formal_support import formal_report
from agents.ir import Wire
from agents.place import place
from agents.rubric.structure_lite import analyze
from circuitviz.alessio import SchemdrawEnv
from circuitviz.local_ground import GroundStyleEnv, local_ground_candidate
from circuitviz.local_supply import local_supply_candidate
from netlist_ir import parse_file
from netlist_ir.adapter import to_netlist


@pytest.fixture
def example():
    truth = parse_file(ROOT/'tests/data/netlist_ir/l2_reference_style.sp')
    n = to_netlist(truth)
    raw = SchemdrawEnv(formal_svg=True)
    return truth, n, raw, raw.route(n, place(n, analyze(n)))


def test_supply_and_ground_are_distinct_named_nets_in_real_svg(example, tmp_path):
    truth, n, raw, layout = example
    ground, gp = local_ground_candidate(n, layout)
    candidate, sp = local_supply_candidate(n, ground, gp)
    assert candidate is not None and len(gp) == len(sp) == 2
    assert not any(r.net in {'0', 'VDD'} for r in candidate.rails)
    env = GroundStyleEnv(raw)
    env.register(candidate, gp, sp)
    report = formal_report(env, truth, n, candidate)
    assert report['ir_status'] == report['svg_status'] == 'pass'
    svg = tmp_path/'drawing.svg'
    env.render(n, candidate, svg)
    tree = ET.parse(svg)
    groups = [g for g in tree.getroot() if g.get('data-kind') == 'label']
    supply = [g for g in groups if g.get('data-net') == 'VDD']
    ground = [g for g in tree.getroot() if g.get('data-kind') == 'ground']   # one ground net: unnamed
    assert len(supply) == len(ground) == 2
    assert all(len([x for x in g if x.tag.endswith('line')]) == 2 for g in supply)
    assert all(any(x.tag.endswith('text') and x.text == 'VDD' for x in g) for g in supply)
    # SVG verification must reject a supply symbol that visually names ground.
    next(x for x in supply[0] if x.tag.endswith('text')).text = '0'
    assert verify_layout(truth, candidate, svg=ET.tostring(tree.getroot(), encoding='unicode'), n=n)['svg_status'] != 'pass'


def test_obstructed_supply_remains_a_rail(example):
    _, n, _, layout = example
    candidate, points = local_supply_candidate(n, layout)
    assert candidate is not None
    _, x, y = next(iter(points))
    layout.wires.append(Wire('Vin', [(x-2, y-1), (x+2, y-1)]))
    blocked, points = local_supply_candidate(n, layout)
    assert blocked is None and not points
    assert any(r.net == 'VDD' for r in layout.rails)


def test_rejected_supply_svg_falls_back_to_original(example, tmp_path):
    truth, n, raw, layout = example
    candidate, sp = local_supply_candidate(n, layout)
    assert candidate is not None
    class RejectSupply(GroundStyleEnv):
        def render(self, n, layout, path):
            if self.supply_points_for(layout):
                raise ValueError('synthetic supply rendering failure')
            return super().render(n, layout, path)
    env = RejectSupply(raw)
    env.register(candidate, frozenset(), sp)
    manifest = deliver_verified(truth, n, [('final', candidate), ('final', layout)], env, tmp_path/'delivery')
    assert len(manifest['attempts']) == 2
    assert manifest['attempts'][0]['reason'] == 'synthetic supply rendering failure'
    assert manifest['attempts'][1]['svg_status'] == 'pass'
    saved = json.loads((tmp_path/'delivery/layout.json').read_text())
    assert any(r['net'] == 'VDD' for r in saved['rails'])


def test_combined_failure_can_retain_supply_only(example, tmp_path):
    truth, n, raw, layout = example
    ground, gp = local_ground_candidate(n, layout)
    combined, combined_sp = local_supply_candidate(n, ground, gp)
    supply, sp = local_supply_candidate(n, layout)
    assert combined is not None and supply is not None
    class RejectCombined(GroundStyleEnv):
        def render(self, n, layout, path):
            if self.points_for(layout) and self.supply_points_for(layout):
                raise ValueError('synthetic combined rendering failure')
            return super().render(n, layout, path)
    env = RejectCombined(raw)
    env.register(combined, gp, combined_sp)
    env.register(supply, frozenset(), sp)
    manifest = deliver_verified(truth, n, [('final', combined), ('final', supply), ('final', layout)], env, tmp_path/'delivery')
    assert manifest['attempts'][0]['reason'] == 'synthetic combined rendering failure'
    assert manifest['attempts'][1]['svg_status'] == 'pass'
    saved = json.loads((tmp_path/'delivery/layout.json').read_text())
    assert any(r['net'] == '0' for r in saved['rails'])
    assert not any(r['net'] == 'VDD' for r in saved['rails'])


@pytest.mark.parametrize('ground', [False, True])
def test_supply_cli_can_be_used_alone_or_with_ground(example, tmp_path, ground):
    script = ROOT/'scripts/deliver_schematic.py'
    if not script.exists():
        script = ROOT/'scripts/delivery/deliver_schematic.py'
    out = tmp_path/'result'
    args = [sys.executable, str(script), str(ROOT/'tests/data/netlist_ir/l2_reference_style.sp'),
            '--out', str(out), '--optimize', '--l1-iters', '1', '--l2-rounds', '3', '--local-supply']
    args.append('--local-ground' if ground else '--no-local-ground')
    subprocess.run(args, check=True, capture_output=True, text=True)
    manifest = json.loads((out/'delivery.json').read_text())
    assert manifest['ir_status'] == manifest['svg_status'] == 'pass'
    assert manifest['local_supply'] == {'requested': True, 'applied': True, 'symbols': 2}
    if ground:
        assert manifest['local_ground'] == {'requested': True, 'applied': True, 'symbols': 2}
    else:
        saved = json.loads((out/'layout.json').read_text())
        assert any(r['net'] == '0' for r in saved['rails'])
