import unittest
from collections import Counter
try:
    from agents.ir import Layout,Netlist,Wire
    from agents.examples import five_t_ota
    from circuitviz.quality import measure,metrics
    from circuitviz.recommend import recommend,symmetry_score
    from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
    from agents.l1.loop import L1Config,run_l1
    from agents.l1.rule_agent import RuleL1Agent
    from agents.loop.loop import LoopConfig,run
    from agents.loop.interfaces import Critique
    from agents.loop.rule_agents import RuleCritic,RuleRefiner
    AVAILABLE=True
except ModuleNotFoundError as e:
    if e.name!='agents':raise
    AVAILABLE=False

@unittest.skipUnless(AVAILABLE,'Alessio agents package required')
class UnifiedMetricsTests(unittest.TestCase):
    def test_findings_and_counts_share_same_geometry(self):
        n=Netlist('test',[])
        layout=Layout('test',[],wires=[Wire('a',[(0,2),(2,2),(4,2)]),Wire('b',[(2,0),(2,4)])])
        counts,findings=measure(n,layout,include_findings=True)
        self.assertEqual(metrics(n,layout),counts)
        self.assertEqual(counts['crossings'],1)
        self.assertEqual(Counter(f['metric'] for f in findings)['crossings'],counts['crossings'])
        advice=[r for r in recommend(n,layout) if r.rule=='L1.crossing']
        self.assertEqual(len(advice),1)
        self.assertEqual(set(advice[0].targets),{'a','b'})
    def test_l1_l2_gate_never_accepts_hidden_body(self):
        n,s,layout=five_t_ota()
        env=SchemdrawEnv(require_mos_bodies=True)
        initial=env.route(n,prepare_mos_bodies(n,layout))
        l1=run_l1(n,initial,s,env,RuleL1Agent(per_problem=2),
                  L1Config(max_iters=1,max_candidates=2),recommend_fn=recommend)
        l2=run(n,l1.layout,s,env,RuleCritic(),RuleRefiner(),
               LoopConfig(max_rounds=1,max_candidates=2,max_critiques=3))
        self.assertTrue(all(p.show_body for p in l2.layout.placements
                            if n.device(p.device).type.value in ('nmos','pmos')))
        self.assertTrue(env.verify(n,l2.layout).exact)

    def test_l2_rejects_even_a_higher_scoring_hidden_body(self):
        n,s,layout=five_t_ota()
        env=SchemdrawEnv(require_mos_bodies=True)
        class Critic:
            def critique(self,n,layout,s):
                return [Critique('body',['M1'],'hide the body')]
        class Refiner:
            def propose(self,c,n,layout,s):
                return [[{'op':'SHOW_BODY','device':'M1','show':False}]]
        def score(n,layout,s):
            return (0.0 if layout.placement('M1').show_body else 1.0),{}
        initial=env.route(n,prepare_mos_bodies(n,layout))
        result=run(n,initial,s,env,Critic(),Refiner(),LoopConfig(max_rounds=1),score_fn=score)
        self.assertEqual(result.attempts,1)
        self.assertEqual(result.accepted,[])
        self.assertTrue(result.layout.placement('M1').show_body)
        self.assertTrue(result.verify.exact)

    def test_findings_cover_all_hard_metrics_for_real_case(self):
        from agents.loop.mocks import MockEnv
        n,s,layout=five_t_ota();routed=MockEnv().route(n,layout)
        m,findings=measure(n,routed,include_findings=True);counts=Counter(f['metric'] for f in findings)
        for key in ('crossings','net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes'):
            self.assertEqual(m[key],counts[key],key)
        self.assertEqual(symmetry_score(n,routed,s),__import__('agents.rubric.structural',fromlist=['sym_matched']).sym_matched(n,routed,s).score)

if __name__=='__main__':unittest.main()
