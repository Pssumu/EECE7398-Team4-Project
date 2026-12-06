"""Complex-circuit fallback must preserve inputs and pass both validators."""
import copy
import tempfile
import unittest
from pathlib import Path

try:
    from agents.ir import Device, DeviceType, Layout, NetLabel, Netlist, Placement
    from agents.place import place
    from agents.rubric.structure_lite import analyze
    from acceptance.convert import verify_layout
    from netlist_ir import parse_file
    from netlist_ir.adapter import to_netlist
    from circuitviz.alessio import SchemdrawEnv
    from circuitviz.congestion_recovery import RecoveryUnavailable, _label_seed, recover_congestion
    AVAILABLE=True
except ModuleNotFoundError as e:
    if e.name not in ('agents','acceptance','netlist_ir'):
        raise
    AVAILABLE=False

PROJECT=Path(__file__).resolve().parents[2]
REPO=PROJECT.parent


@unittest.skipUnless(AVAILABLE,'shared project is required')
class CongestionRecoveryTests(unittest.TestCase):
    def test_rejects_distinct_nets_sharing_a_pin_anchor(self):
        n=Netlist('collision',[Device('R1',DeviceType.RESISTOR,{'P':'a','N':'b'}),
                               Device('R2',DeviceType.RESISTOR,{'P':'c','N':'d'})])
        layout=Layout('collision',[Placement('R1',0,0),Placement('R2',0,0)])
        with self.assertRaisesRegex(RecoveryUnavailable,'share an anchor'):
            _label_seed(n,layout)

    def test_existing_labels_are_not_discarded(self):
        n=Netlist('x',[]); layout=Layout('x',[],labels=[NetLabel('x',0,0)])
        with self.assertRaisesRegex(RecoveryUnavailable,'existing net labels'):
            recover_congestion({},n,layout,SchemdrawEnv(formal_svg=True))
        self.assertEqual(layout.labels,[NetLabel('x',0,0)])

    def test_invalid_limits_cannot_disable_the_safety_gate(self):
        n=Netlist('x',[]); layout=Layout('x',[])
        with self.assertRaises(ValueError):
            recover_congestion({},n,layout,SchemdrawEnv(formal_svg=True),max_crossings=float('nan'))

    def test_complex_sample_recovers_without_mutating_input(self):
        source=PROJECT/'tests/data/netlist_ir/samples/tapx4d26wf.spi'
        truth=parse_file(source); n=to_netlist(truth); original=place(n,analyze(n))
        saved=copy.deepcopy(original); saved_netlist=copy.deepcopy(n)
        env=SchemdrawEnv(formal_svg=True)
        result,info=recover_congestion(truth,n,original,env)
        self.assertEqual(original,saved)
        self.assertEqual(n,saved_netlist)
        self.assertEqual(info['scale'],2)
        self.assertLess(info['labels'],sum(len(d.pins) for d in n.devices))
        self.assertLessEqual(info['metrics']['crossings'],20)
        self.assertTrue(all(info['structural_after'][k]<=v for k,v in info['structural_before'].items()))
        for key in ('net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes'):
            self.assertEqual(info['metrics'][key],0,key)
        self.assertTrue(any(x['status']=='wire_restored' for x in info['nets']))
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'drawing.svg';env.render(n,result,path)
            report=verify_layout(truth,result,svg=path.read_text(),n=n)
        self.assertEqual((report['ir_status'],report['svg_status']),('pass','pass'),report['summary'])
        self.assertEqual(report['metrics']['ir']['nets_matched'],24)
        self.assertEqual(report['metrics']['svg']['nets_matched'],24)
