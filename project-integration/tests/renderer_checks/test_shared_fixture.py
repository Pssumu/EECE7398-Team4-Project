"""Cross-team draft fixture: verify actual layout and locate visible SVG marks."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
try:
    import agents
    from agents.ir import Layout, Netlist, load_json
    from circuitviz.alessio import SchemdrawEnv
    AVAILABLE=True
except ModuleNotFoundError as e:
    if e.name != 'agents':raise
    AVAILABLE=False

ROOT=Path(__file__).resolve().parents[1]/'examples'/'shared_fixture'
NS={'s':'http://www.w3.org/2000/svg'}

@unittest.skipUnless(AVAILABLE,'Alessio agents package required')
class SharedFixtureTests(unittest.TestCase):
    def test_svg_ids_are_unique_stable_and_visible(self):
        n=load_json(Netlist,ROOT/'team-netlist.json');l=load_json(Layout,ROOT/'team-layout.json')
        with tempfile.TemporaryDirectory() as td:
            env=SchemdrawEnv(require_mos_bodies=True)
            a=Path(td)/'a.svg';b=Path(td)/'b.svg'
            env.render(n,l,a);env.render(n,l,b)
            def ids(path):
                svg=ET.parse(path);return [e.get('id') for e in svg.iter() if e.get('id','').startswith('cv-')]
            first=ids(a)
            self.assertEqual(len(first),len(set(first)))
            self.assertEqual(first,ids(b))
            self.assertTrue(any(x.startswith('cv-wire-') for x in first))
            self.assertTrue(any(x.startswith('cv-pin-') for x in first))
            self.assertTrue(any(x.startswith('cv-device-') for x in first))
            self.assertIn('cv-junction-1-0',first)
    def test_faults_remove_actual_junction_and_crop_viewbox(self):
        good=ET.parse(ROOT/'fixture.svg');missing=ET.parse(ROOT/'fault-missing-dot.svg');cropped=ET.parse(ROOT/'fault-cropped-viewbox.svg')
        ids=lambda tree:{e.get('id') for e in tree.iter() if e.get('id')}
        self.assertEqual(ids(good)-ids(missing),{'cv-junction-1-0'})
        self.assertNotEqual(good.getroot().get('viewBox'),cropped.getroot().get('viewBox'))
        self.assertEqual(cropped.getroot().get('viewBox'),'0 0 1 1')
    def test_zhaoting_draft_geometry_verifier(self):
        code=Path(__file__).resolve().parents[3]/'members'/'Zhaoting-Zhou'/'code'
        if not (code/'verify').exists():self.skipTest('Zhaoting verifier not available')
        sys.path.insert(0,str(code))
        try:
            from verify import verify
            n=json.loads((ROOT/'truth.ir-v0.2.json').read_text())
            good=json.loads((ROOT/'geometry.0.1-draft.json').read_text())
            bad=json.loads((ROOT/'fault-missing-dot.geometry.json').read_text())
            ok=verify(n,good);fault=verify(n,bad)
            self.assertEqual(ok['ir_status'],'pass')
            self.assertEqual(ok['metrics']['ir']['nets_matched'],4)
            self.assertEqual(ok['svg_status'],'unverifiable')
            self.assertEqual(fault['ir_status'],'fail')
            self.assertTrue(any(e['kind']=='ambiguous_t' for e in fault['diffs']))
        finally:
            sys.path.remove(str(code))

if __name__=='__main__':unittest.main()
