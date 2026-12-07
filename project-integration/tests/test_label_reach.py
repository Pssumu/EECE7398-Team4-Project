"""L2 step 6.6 (docs/L2_RULES_DISCUSSION_CN.md 10.9, D7): the formal renderer keeps a port's text within
1 grid of its circle (the acceptance's label_detached limit), and net-label recovery starts from the
most finished layout (final, then L1's, then the baseline) so the L1 and L2 edits are kept."""
import json
from pathlib import Path

import pytest

pytest.importorskip('schemdraw')

from agents.eval import subsets
from agents.graph import analyze
from agents.place.initial import place
from agents.spice import read_spice
from agents.ye_render import SchemdrawEnv
from circuitviz.formal_svg import port_text_fits
from circuitviz.quality import _point_dist, labels

SOURCE = Path(__file__).resolve().parent / 'data/netlist_ir/samples/ag-1605.spi'


def _errors(o):
    if isinstance(o, dict):
        return ([o] if 'kind' in o and 'message' in o else []) + [e for v in o.values() for e in _errors(v)]
    if isinstance(o, list):
        return [e for v in o for e in _errors(v)]
    return []


def _far_ports(texts, layout, reach=1.0):
    return [t.owner for t in texts if t.kind == 'port'
            and min(_point_dist(t.box, p.x, p.y) for p in layout.ports if p.net == t.owner) > reach]


def test_formal_port_text_stays_within_one_grid(tmp_path):
    """ag-142's baseline: the free placement pushes VOUT2's text more than 1 grid away; the formal
    renderer only takes spots whose measured ink box is within 1 grid, and its SVG passes the
    acceptance's label_detached check."""
    from acceptance.convert import verify_layout
    from netlist_ir import parse_file
    from netlist_ir.adapter import to_netlist
    index, rec = next((i, r) for i, r in subsets.circuits(None) if r['id'] == 'ag-142')
    n = read_spice(index.parent / rec['spice'])
    env = SchemdrawEnv(formal_svg=True)
    layout = env.route(n, place(n, analyze(n)))
    assert _far_ports(labels(n, layout)[0], layout) == ['VOUT2']
    placed = labels(n, layout, port_fits=port_text_fits)[0]
    assert all(any(port_text_fits(t.owner, t.box, p.x, p.y) for p in layout.ports if p.net == t.owner)
               for t in placed if t.kind == 'port')
    from agents.export import merge_overlaps
    svg = tmp_path / 'b.svg'
    exported, _ = merge_overlaps(layout)
    env.render(n, exported, str(svg))
    truth = parse_file(index.parent / rec['spice'])
    rep = verify_layout(truth, exported, svg=svg.read_text(encoding='utf-8'), n=to_netlist(truth))
    kinds = {e['kind'] for e in _errors(rep)}
    assert 'label_detached' not in kinds


def test_ink_box_decides_not_the_estimated_box():
    """Codex review: an estimated box 0.95 grid left of the port can put the ink beyond 1 grid
    (the estimate is wider than the glyphs, which are centred in it); such a spot is refused."""
    from circuitviz.quality import _text_size
    w, h = _text_size('VIN2')
    box = (-0.95 - w, -h / 2, -0.95, h / 2)
    assert abs(_point_dist(box, 0, 0) - 0.95) < 1e-9 and not port_text_fits('VIN2', box, 0, 0)
    near = (-0.45 - w, -h / 2, -0.45, h / 2)
    assert port_text_fits('VIN2', near, 0, 0)


def _deliver_with_fake_recovery(monkeypatch, tmp_path, refuse):
    from scripts.delivery import deliver_schematic
    import circuitviz.congestion_recovery as cr
    real = deliver_schematic.deliver_verified
    seen = []

    def ordinary_fails(truth, n, candidates, env, out):
        if 'normal-delivery-' in str(out):
            return {'delivered_from': 'none'}
        return real(truth, n, candidates, env, out)

    def fake_recover(truth, n, layout, env, **kw):
        seen.append(layout)
        if refuse:
            raise cr.RecoveryUnavailable('refused')
        return layout, {'method': 'label_recovery'}
    monkeypatch.setattr(deliver_schematic, 'deliver_verified', ordinary_fails)
    monkeypatch.setattr(cr, 'recover_congestion', fake_recover)
    out = tmp_path / 'd'
    deliver_schematic.main([str(SOURCE), '--out', str(out), '--optimize', '--recover-congestion'])
    from agents.ir import Layout, load_json
    return seen, json.loads((out / 'delivery.json').read_text())['congestion_recovery'], \
        load_json(Layout, out / 'stages' / 'final.json')


def test_label_recovery_starts_from_the_final_layout(monkeypatch, tmp_path):
    seen, rec, final = _deliver_with_fake_recovery(monkeypatch, tmp_path, refuse=False)
    assert seen == [final] and rec['status'] == 'candidate_verified' and rec['recovered_from'] == 'final'


def test_label_recovery_tries_each_distinct_base_once(monkeypatch, tmp_path):
    seen, rec, final = _deliver_with_fake_recovery(monkeypatch, tmp_path, refuse=True)
    assert seen[0] == final and all(a != b for i, a in enumerate(seen) for b in seen[i + 1:])
    assert rec['status'] == 'unavailable' and len(rec['unavailable_from']) == len(seen)
