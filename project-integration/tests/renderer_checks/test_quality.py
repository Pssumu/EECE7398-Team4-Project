"""Independent tests of metrics and route acceptance against real team layouts."""
import copy
import unittest
from unittest.mock import patch
try:
    from agents.ir import Layout, Netlist, Wire, Rail
    from agents.examples import five_t_ota
    from agents.loop.mocks import MockEnv
    from agents.spice import read_spice
    from agents.rubric.structure_lite import analyze
    from agents.place import place
    import agents
    from pathlib import Path
    from circuitviz.alessio import SchemdrawEnv
    from circuitviz.quality import metrics
    AVAILABLE=True
except ModuleNotFoundError as e:
    if e.name!='agents':raise
    AVAILABLE=False

@unittest.skipUnless(AVAILABLE,'Alessio agents package required')
class QualityTests(unittest.TestCase):
    def test_crossing_and_length_ignore_redundant_splits(self):
        n=Netlist('x',[])
        one=Layout('x',[],wires=[Wire('a',[(0,2),(4,2)]),Wire('b',[(2,0),(2,4)])])
        split=Layout('x',[],wires=[Wire('a',[(0,2),(2,2),(4,2)]),Wire('b',[(2,0),(2,2),(2,4)])])
        a,b=metrics(n,one),metrics(n,split)
        self.assertEqual((a['crossings'],a['net_contacts'],a['wire_length'],a['bends']),(1,0,8,0))
        self.assertEqual(tuple(a[k] for k in ('crossings','net_contacts','wire_length','bends')),tuple(b[k] for k in ('crossings','net_contacts','wire_length','bends')))
    def test_bends_not_count_collinear_points(self):
        n=Netlist('x',[]);layout=Layout('x',[],wires=[Wire('a',[(0,0),(1,0),(3,0),(3,2),(3,3)])])
        self.assertEqual(metrics(n,layout)['bends'],1)
    def test_diagonal_fails_and_area_covers_rail(self):
        n=Netlist('x',[])
        with self.assertRaisesRegex(ValueError,'diagonal'):
            metrics(n,Layout('x',[],wires=[Wire('a',[(0,0),(1,1)])]))
        layout=Layout('x',[],rails=[Rail('rail',0,-50,50),Rail('gnd',10,-50,50)])
        self.assertGreaterEqual(metrics(n,layout)['area'],1000)
    def test_real_short_case_improved_and_failure_reported(self):
        folder=Path(agents.__file__).resolve().parent.parent
        path=folder/'datasets'/'subsets'/'proto20'/'spice'/'ag-1006.sp'
        if not path.exists(): self.skipTest('optional proto20 dataset unavailable')
        n=read_spice(path); layout=place(n,analyze(n)); baseline=MockEnv(); old=baseline.route(n,layout)
        env=SchemdrawEnv(); improved=env.route(n,layout)
        self.assertEqual(baseline.verify(n,old).shorts,2)
        self.assertEqual(env.verify(n,improved).shorts,0)
        self.assertTrue(env.verify(n,improved).exact)
        with patch('circuitviz.optimized_router.CandidateRouter.route_ordered',side_effect=ValueError('test failure')):
            fallback=env.route(n,layout)
        self.assertEqual(fallback,old)
        self.assertTrue(any(c['status']=='failed' and c['error']=='test failure' for c in env.last_route_report['candidates']))

    def test_quality_gate_and_no_input_mutation(self):
        n,_,layout=five_t_ota(); old=MockEnv().route(n,layout); original=copy.deepcopy(layout)
        env=SchemdrawEnv(); new=env.route(n,layout)
        self.assertEqual(layout,original)
        self.assertEqual(env.verify(n,new).exact,True)
        for k in ('crossings','net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes'):
            self.assertLessEqual(metrics(n,new)[k],metrics(n,old)[k])
        self.assertIn('selected',env.last_route_report)

if __name__=='__main__':unittest.main()
