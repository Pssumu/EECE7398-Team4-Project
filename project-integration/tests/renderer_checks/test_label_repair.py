"""Repair and visualization regression tests against the team's actual layouts."""
import copy
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

try:
    import agents
    from agents.ir import Device, DeviceType, Layout, NetLabel, Netlist, Placement, Wire
    from agents.loop.mocks import MockEnv
    from agents.place import place
    from agents.rubric.structure_lite import analyze
    from agents.spice import read_spice
    from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
    from circuitviz.label_repair import repair_shorts_with_labels
    from circuitviz.optimized_router import CandidateRouter
    from circuitviz.quality import labels, net_label_leaders, _leader_hits
    AVAILABLE=True
except ModuleNotFoundError as e:
    if e.name != 'agents': raise
    AVAILABLE=False


@unittest.skipUnless(AVAILABLE, 'Alessio agents package required')
class LabelRepairTests(unittest.TestCase):
    def _circuit(self, ident):
        p=Path(agents.__file__).resolve().parent.parent/'datasets'/'subsets'/'proto20'/'spice'/f'{ident}.sp'
        if not p.exists(): self.skipTest('optional proto20 dataset unavailable')
        n=read_spice(p)
        return n, SchemdrawEnv().route(n, place(n, analyze(n)))

    def test_repair_real_short_cases_without_mutation(self):
        for ident in ('ag-734','ag-983'):
            with self.subTest(circuit=ident):
                n, original=self._circuit(ident)
                saved=copy.deepcopy(original)
                self.assertGreater(MockEnv().verify(n,original).shorts,0)
                fixed, changes=repair_shorts_with_labels(n, original)
                self.assertEqual(original,saved)
                self.assertTrue(changes)
                self.assertTrue(MockEnv().verify(n,fixed).exact)
                self.assertTrue(fixed.labels)
                text, clashes=labels(n,fixed)
                self.assertEqual(len(net_label_leaders(fixed,text)),len(fixed.labels))
                self.assertFalse(any(any('leader' in x for x in hits) for _,hits in clashes))
                with tempfile.TemporaryDirectory() as td, warnings.catch_warnings():
                    warnings.simplefilter('ignore',UserWarning)
                    path=Path(td)/'schematic.svg'
                    SchemdrawEnv().render(n,fixed,path)
                    self.assertIn('<svg',path.read_text())

    def test_zero_limit_and_validation(self):
        n, original=self._circuit('ag-734')
        fixed, changes=repair_shorts_with_labels(n,original,max_replacements=0)
        self.assertEqual(fixed,original);self.assertEqual(changes,[])
        with self.assertRaises(ValueError): repair_shorts_with_labels(n,original,max_replacements=-1)

    def test_reject_unattached_net_label(self):
        n=Netlist('test',[Device('R1',DeviceType.RESISTOR,{'P':'a','N':'b'})])
        layout=Layout('test',[Placement('R1',0,0)],labels=[NetLabel('a',30,30)])
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'lack a visible attachment'):
                SchemdrawEnv().render(n,layout,Path(td)/'x.svg')

    def test_leader_detects_foreign_wire(self):
        layout=Layout('test',[],wires=[Wire('other',[(1,-1),(1,1)])])
        hits=_leader_hits(layout,'mine',(0,0),(2,0),{'symbol':[],'dot':[]},[])
        self.assertIn('foreign net',hits)

    def test_warns_for_hidden_mos_body_on_distinct_net(self):
        n=Netlist('test',[Device('M1',DeviceType.NMOS,{'D':'d','G':'g','S':'s','B':'bulk'})])
        layout=Layout('test',[Placement('M1',0,0,show_body=False)])
        with tempfile.TemporaryDirectory() as td:
            with self.assertWarnsRegex(UserWarning,'body terminals.*hidden'):
                SchemdrawEnv().render(n,layout,Path(td)/'x.svg')

    def test_four_terminal_mode_prepares_copy_and_refuses_hidden_or_missing(self):
        from agents.examples import five_t_ota
        n, _, initial=five_t_ota()
        previous=copy.deepcopy(initial)
        prepared=prepare_mos_bodies(n,initial)
        self.assertEqual(initial,previous)
        self.assertTrue(all(p.show_body for p in prepared.placements))
        env=SchemdrawEnv(require_mos_bodies=True)
        self.assertFalse(env.verify(n,initial).ok)
        self.assertFalse(env.verify(n,initial).exact)
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,'body is not visible'):
                env.render(n,initial,Path(td)/'bad.svg')
            routed=env.route(n,prepared)
            self.assertTrue(env.verify(n,routed).exact)
            env.render(n,routed,Path(td)/'full.svg')
        broken=copy.deepcopy(n)
        del broken.devices[0].pins['B']
        with self.assertRaisesRegex(ValueError,'four-terminal mode requires'):
            prepare_mos_bodies(broken,initial)

    def test_no_second_maze_search_for_hard_fallback(self):
        class Grid:
            def search(self,*args): raise AssertionError('duplicate search')
        router=CandidateRouter()
        with patch.object(MockEnv,'_maze',return_value=[(0,0),(2,0)]), \
             patch.object(CandidateRouter,'_path_parts',return_value=(1,0)):
            self.assertEqual(router._maze((0,0),(2,0),'a',[],[],[],Grid()),[(0,0),(2,0)])

if __name__=='__main__': unittest.main()
