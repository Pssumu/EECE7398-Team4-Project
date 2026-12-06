"""Schemdraw output must survive the team's independent geometry checker."""
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from agents.ir import Device, DeviceType, Layout, Mirror, Netlist, Placement, load_json, pin_position
    from agents.pipeline import run_from_spice
    from acceptance.convert import verify_layout
    from circuitviz.alessio import SchemdrawEnv
    AVAILABLE = True
except ModuleNotFoundError as e:
    if e.name not in ('agents', 'acceptance'):
        raise
    AVAILABLE = False

PROJECT = Path(__file__).resolve().parents[2]
REPO = PROJECT.parent
FIXTURES = REPO / 'members' / 'Zhaoting-Zhou' / 'fixtures'
NS = '{http://www.w3.org/2000/svg}'


@unittest.skipUnless(AVAILABLE, 'project/ agents and acceptance are required')
class FormalSvgTests(unittest.TestCase):
    def inputs(self, case):
        root = FIXTURES / case / 'ok'
        return (json.loads((root/'netlist.json').read_text()),
                load_json(Netlist, root/'netlist.ir.json'), load_json(Layout, root/'layout.json'))

    def test_shared_fixtures_pass_both_layers(self):
        with tempfile.TemporaryDirectory() as td:
            for case in ('five_t_ota', 'ok_body'):
                with self.subTest(case=case):
                    truth,n,layout = self.inputs(case)
                    path=Path(td)/(case+'.svg')
                    SchemdrawEnv(formal_svg=True).render(n,layout,path)
                    report=verify_layout(truth,layout,svg=path.read_text(),n=n)
                    self.assertEqual((report['ir_status'],report['svg_status']),('pass','pass'),report['summary'])

    def test_missing_drawn_dot_is_detected(self):
        truth,n,layout=self.inputs('five_t_ota')
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'good.svg'
            SchemdrawEnv(formal_svg=True).render(n,layout,path)
            tree=ET.parse(path); root=tree.getroot()
            dot=next(g for g in root if g.get('data-kind')=='junction')
            root.remove(dot)
            report=verify_layout(truth,layout,svg=ET.tostring(root,encoding='unicode'),n=n)
            self.assertEqual(report['ir_status'],'pass')
            self.assertEqual(report['svg_status'],'fail')
            self.assertTrue(any(d['kind']=='missing_junction' and d['layer']=='svg' for d in report['diffs']),report['summary'])

    def test_symbol_pin_positions_under_rotation_and_mirror(self):
        cases = [(DeviceType.NMOS, 'DGSB'), (DeviceType.PMOS, 'DGSB'),
                 (DeviceType.NPN, 'CBE'), (DeviceType.PNP, 'CBE'),
                 (DeviceType.RESISTOR, 'PN'), (DeviceType.CAPACITOR, 'PN'),
                 (DeviceType.INDUCTOR, 'PN'), (DeviceType.DIODE, 'AK'),
                 (DeviceType.VSOURCE, 'PN'), (DeviceType.ISOURCE, 'PN')]
        with tempfile.TemporaryDirectory() as td:
            for dtype, pins in cases:
                for mirror in Mirror:
                    for rotation in (0,90,180,270):
                        with self.subTest(dtype=dtype,mirror=mirror,rotation=rotation):
                            d=Device('X1',dtype,{p:p for p in pins})
                            n=Netlist('single',[d]); p=Placement('X1',0,0,rotation=rotation,mirror=mirror,show_body=True)
                            path=Path(td)/'symbol.svg'
                            SchemdrawEnv(formal_svg=True).render(n,Layout('single',[p]),path)
                            root=ET.parse(path).getroot()
                            for pin in pins:
                                g=next(g for g in root if g.get('data-kind')=='pin' and g.get('data-pin')==pin)
                                line=g.find(NS+'line'); x,y=pin_position(p,dtype,pin)
                                self.assertAlmostEqual(float(line.get('x2')),x*10)
                                self.assertAlmostEqual(float(line.get('y2')),y*10)

    def test_real_hierarchical_circuit_accepts_the_generated_svg(self):
        source=PROJECT/'tests/data/netlist_ir/samples/ag-1605.spi'
        with tempfile.TemporaryDirectory() as td:
            result=run_from_spice(source,SchemdrawEnv(formal_svg=True),picture=str(Path(td)/'drawing.svg'))
            report=result.acceptance
            self.assertEqual((report['ir_status'],report['svg_status']),('pass','pass'),report['summary'])
            self.assertEqual(report['metrics']['ir']['nets_matched'],13)
            self.assertEqual(report['metrics']['svg']['nets_matched'],13)
