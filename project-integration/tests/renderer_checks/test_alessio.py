"""Integration checks; skipped when Alessio's agents package is not on PYTHONPATH."""
import copy
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from agents.examples import five_t_ota
    from agents.ir import Device, DeviceType, Layout, Mirror, Netlist, Placement, Wire
    from agents.l1.loop import L1Config
    from agents.l1.rule_agent import RuleL1Agent
    from agents.loop.loop import LoopConfig
    from agents.loop.rule_agents import RuleCritic, RuleRefiner
    from agents.pipeline import run_pipeline
    from circuitviz.alessio import SchemdrawEnv, _junctions, _symbol
    AVAILABLE = True
except ModuleNotFoundError as e:
    if e.name != 'agents':
        raise
    AVAILABLE = False


@unittest.skipUnless(AVAILABLE, "Add Alessio's directory to PYTHONPATH for integration tests")
class AlessioIntegrationTests(unittest.TestCase):
    def test_real_ota_route_metrics_verify_and_render(self):
        n, _, layout = five_t_ota()
        before = copy.deepcopy(layout)
        env = SchemdrawEnv()
        routed = env.route(n, layout)
        self.assertEqual(layout, before, 'routing must not mutate the input layout')
        self.assertGreater(len(routed.wires), 0)
        self.assertIn('text_clashes', env.metrics(n, routed))
        self.assertTrue(env.verify(n, routed).exact)
        self.assertIn((7, 0), _junctions(n, routed))  # rail T junction
        self.assertIn((7, 6), _junctions(n, routed))  # device pin plus two wires
        with tempfile.TemporaryDirectory() as td:
            svg = Path(td)/'ota.svg'; png = Path(td)/'ota.png'
            self.assertEqual(env.render(n, routed, svg), str(svg))
            ET.parse(svg)
            env.render(n, routed, png)
            self.assertTrue(png.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
            with self.assertRaisesRegex(ValueError, 'supports'):
                env.render(n, routed, Path(td)/'ota.jpg')

    def test_reject_dot_at_foreign_net(self):
        n, _, layout = five_t_ota()
        env = SchemdrawEnv()
        routed = env.route(n, layout)
        routed.wires.append(Wire('FOREIGN', [(7,-1),(7,1)]))
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError, 'visually connect different nets'):
                env.render(n, routed, Path(td)/'bad.svg')

    def test_all_mos_and_bjt_mirrors_and_rotations(self):
        for dtype, pins in [
            (DeviceType.NMOS, {'D':'d','G':'g','S':'s','B':'b'}),
            (DeviceType.PMOS, {'D':'d','G':'g','S':'s','B':'b'}),
            (DeviceType.NPN, {'C':'c','B':'b','E':'e'}),
            (DeviceType.PNP, {'C':'c','B':'b','E':'e'}),
        ]:
            n=Netlist('single', [Device('Q1',dtype,pins)])
            for mirror in Mirror:
                for rotation in (0,90,180,270):
                    with self.subTest(dtype=dtype, mirror=mirror, rotation=rotation):
                        p=Placement('Q1',0,0,rotation=rotation,mirror=mirror,show_body=True)
                        layout=Layout('single',[p])
                        with tempfile.TemporaryDirectory() as td:
                            out=Path(td)/'x.svg'
                            SchemdrawEnv().render(n,layout,out)
                            ET.parse(out)

    def test_voltage_source_positive_end_and_unsupported_device(self):
        import schemdraw
        from agents.ir import pin_position
        for mirror in Mirror:
            for rotation in (0,90,180,270):
                with self.subTest(mirror=mirror,rotation=rotation):
                    drawing=schemdraw.Drawing(show=False)
                    device=Device('V1',DeviceType.VSOURCE,{'P':'plus','N':'minus'})
                    placement=Placement('V1',0,0,rotation=rotation,mirror=mirror)
                    _symbol(drawing,device,placement)
                    anchors=drawing.elements[0].absanchors
                    for anchor,pin in (('start','N'),('end','P')):
                        x,y=pin_position(placement,device.type,pin)
                        self.assertAlmostEqual(anchors[anchor][0],x)
                        self.assertAlmostEqual(anchors[anchor][1],-y)
        n=Netlist('bad',[Device('X1',DeviceType.SUBCKT,{'P0':'a'})])
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError, 'unsupported'):
                SchemdrawEnv().render(n, Layout('bad',[Placement('X1',0,0)]), Path(td)/'x.svg')

    def test_pipeline_with_l1_and_l2(self):
        n, _, _ = five_t_ota()
        with tempfile.TemporaryDirectory() as td:
            r=run_pipeline(n, SchemdrawEnv(), l1_agent=RuleL1Agent(per_problem=1),
                l2=(RuleCritic(),RuleRefiner()), l1_cfg=L1Config(max_iters=1,max_candidates=1),
                l2_cfg=LoopConfig(max_rounds=1,max_candidates=1,max_critiques=1),
                picture=str(Path(td)/'final.svg'))
            self.assertIsNotNone(r.l1); self.assertIsNotNone(r.l2)
            self.assertTrue(Path(r.picture).exists())
            ET.parse(r.picture)

if __name__ == '__main__': unittest.main()
