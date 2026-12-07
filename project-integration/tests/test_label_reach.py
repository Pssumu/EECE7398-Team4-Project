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
from circuitviz.formal_svg import PORT_REACH
from circuitviz.quality import _point_dist, labels

SOURCE = Path(__file__).resolve().parent / 'data/netlist_ir/samples/ag-1605.spi'


def _far_ports(texts, layout, reach=1.0):
    return [t.owner for t in texts if t.kind == 'port'
            and min(_point_dist(t.box, p.x, p.y) for p in layout.ports if p.net == t.owner) > reach]


def test_formal_port_text_stays_within_one_grid():
    """ag-142's baseline: the free placement pushes VOUT2's text more than 1 grid away (rejected as
    label_detached); with the formal renderer's reach every port text stays within 1 grid."""
    index, rec = next((i, r) for i, r in subsets.circuits(None) if r['id'] == 'ag-142')
    n = read_spice(index.parent / rec['spice'])
    layout = SchemdrawEnv(formal_svg=True).route(n, place(n, analyze(n)))
    assert _far_ports(labels(n, layout)[0], layout) == ['VOUT2']
    assert PORT_REACH == 1.0 and _far_ports(labels(n, layout, port_reach=PORT_REACH)[0], layout) == []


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
