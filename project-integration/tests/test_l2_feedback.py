"""L2 must use feedback, explore later critiques and keep edits atomic."""
import json

from agents.examples import five_t_ota
from agents.ir import Structure
from agents.llm.claude_cli import LLMResult
from agents.loop.interfaces import Critique, VerifyResult
from agents.loop.loop import LoopConfig, run
from agents.loop.mocks import HARD, SOFT
from agents.refiner.llm_refiner import LLMRefiner


class StableEnv:
    """Isolate L2 decisions; separate formal integration tests exercise the real router."""
    def route(self, n, layout):
        return layout

    def verify(self, n, layout):
        return VerifyResult(True, exact=True)

    def metrics(self, n, layout):
        return {k: 0.0 for k in (*HARD, *SOFT)}


class OneCritic:
    def critique(self, n, layout, s):
        return [Critique('R10', ['BIAS'], 'improve the bias port')]


def score_by_bias(n, layout, structure):
    x=next(p.x for p in layout.ports if p.net=='BIAS')
    return (0.8 if x < 0 else 0.5), {}


def no_faults(n, layout, structure):
    return {'SYM':0,'GRP':0}


def test_rejected_candidate_feedback_enables_a_different_accepted_candidate(tmp_path):
    class FeedbackRefiner:
        seen=[]
        def propose_with_feedback(self, c, n, layout, s, feedback):
            self.seen.append(feedback)
            dx=-1 if feedback else 1
            return [[{'op':'MOVE','items':['port:BIAS'],'dx':dx,'dy':0}]]

    n,s,layout=five_t_ota()
    refiner=FeedbackRefiner()
    result=run(n,layout,s,StableEnv(),OneCritic(),refiner,LoopConfig(max_rounds=2),
               log_path=tmp_path/'l2.jsonl',score_fn=score_by_bias,faults_fn=no_faults)
    assert refiner.seen[0]==[] and 'no gain' in refiner.seen[1][0]['reason']
    assert refiner.seen[1][0]['edits'][0]['dx']==1
    assert result.accepted and next(p.x for p in result.layout.ports if p.net=='BIAS')==-1
    assert result.score>result.start_score


def test_invalid_edit_cancels_the_whole_candidate(tmp_path):
    class PartiallyInvalid:
        def propose(self, c, n, layout, s):
            return [[{'op':'MOVE','items':['port:BIAS'],'dx':-1,'dy':0},
                     {'op':'MOVE','items':['UNKNOWN_DEVICE'],'dx':1,'dy':0}]]

    n,s,layout=five_t_ota()
    result=run(n,layout,s,StableEnv(),OneCritic(),PartiallyInvalid(),LoopConfig(max_rounds=1),
               log_path=tmp_path/'l2.jsonl',score_fn=score_by_bias,faults_fn=no_faults)
    records=[json.loads(line) for line in (tmp_path/'l2.jsonl').read_text().splitlines()]
    attempt=next(x for x in records if x['event']=='attempt')
    assert not result.accepted and result.layout==layout
    assert 'edit batch rejected' in attempt['decision'] and 'UNKNOWN_DEVICE' in attempt['decision']


def test_later_critiques_are_not_starved_by_round_limit():
    class FourCritiques:
        def critique(self,n,layout,s):
            return [Critique('R10',[],f'issue {i}') for i in range(4)]
    class NoEdits:
        seen=[]
        def propose(self,c,n,layout,s):
            self.seen.append(c.message)
            return []
    n,s,layout=five_t_ota()
    refiner=NoEdits()
    run(n,layout,s,StableEnv(),FourCritiques(),refiner,
        LoopConfig(max_rounds=2,patience=2,max_critiques=3),score_fn=score_by_bias,faults_fn=no_faults)
    assert refiner.seen[:3]==['issue 0','issue 1','issue 2']
    assert refiner.seen[3]=='issue 3'


def test_model_prompt_contains_structure_limits_and_bounded_feedback():
    class Capture:
        prompt=''
        def ask(self,prompt,schema,system='',images=()):
            self.prompt=prompt
            return LLMResult({'candidates':[]},True,'fake')
    n,_,layout=five_t_ota()
    stub=Capture()
    refiner=LLMRefiner(llm=stub)
    feedback=[{'edits':[{'op':'MOVE','items':['M1'],'dx':i,'dy':0}],
               'reason':f'rejected reason {i}'} for i in range(8)]
    assert refiner.propose_with_feedback(Critique('GRP',['M1'],'group'),n,layout,
                                         Structure(n.name),feedback)==[]
    assert 'PLACE_BIAS is unavailable' in stub.prompt
    assert 'rejected reason 7' in stub.prompt and 'rejected reason 0' not in stub.prompt


def test_best_candidate_is_selected_instead_of_first_acceptable():
    class TwoMoves:
        def propose(self,c,n,layout,s):
            return [[{'op':'MOVE','items':['port:BIAS'],'dx':-1,'dy':0}],
                    [{'op':'MOVE','items':['port:BIAS'],'dx':-2,'dy':0}]]
    def score(n,layout,s):
        x=next(p.x for p in layout.ports if p.net=='BIAS')
        return 0.5 + max(-x,0)*0.1, {}
    n,s,layout=five_t_ota()
    first=run(n,layout,s,StableEnv(),OneCritic(),TwoMoves(),LoopConfig(max_rounds=1,pick='first'),
              score_fn=score,faults_fn=no_faults)
    best=run(n,layout,s,StableEnv(),OneCritic(),TwoMoves(),LoopConfig(max_rounds=1,pick='best'),
             score_fn=score,faults_fn=no_faults)
    assert next(p.x for p in first.layout.ports if p.net=='BIAS')==-1
    assert next(p.x for p in best.layout.ports if p.net=='BIAS')==-2
    assert best.score>first.score and best.attempts==2
