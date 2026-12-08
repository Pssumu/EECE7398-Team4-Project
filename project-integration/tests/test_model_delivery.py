"""Exercise the real L1/L2 agents and formal delivery with a fake model client."""
import json
from pathlib import Path

import jsonschema
import pytest

pytest.importorskip('schemdraw')

from agents.llm.claude_cli import LLMError, LLMResult
from agents.l1.model_agent import SCHEMA as L1_SCHEMA
from agents.critic.vision_critic import CRITIQUE_SCHEMA
from agents.refiner.llm_refiner import REFINER_SCHEMA
from scripts.delivery import deliver_schematic


SOURCE=Path(__file__).resolve().parent/'data/netlist_ir/samples/ag-1605.spi'


def test_model_agents_use_real_formal_pipeline(monkeypatch,tmp_path):
    calls=[]

    class FakeClaude:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,prompt,schema,system='',images=()):
            calls.append(schema)
            if schema is L1_SCHEMA:
                assert len(images)==1 and Path(images[0]).read_bytes().startswith(b'\x89PNG')
                import resvg_py
                svg=Path(images[0]).with_suffix('.svg')
                assert Path(images[0]).read_bytes()==resvg_py.svg_to_bytes(
                    svg_path=str(svg),background='#ffffff',width=1600)
                output={'candidates':[{'why':'try moving a resistor',
                                       'edits':[{'op':'MOVE','items':['R1'],'dx':2,'dy':0}]}]}
            elif schema is CRITIQUE_SCHEMA:
                assert len(images)==1 and Path(images[0]).read_bytes().startswith(b'\x89PNG')
                output={'critiques':[{'rule':'R1','targets':['R1'],'message':'inspect R1',
                                      'severity':'medium','source':'picture','code_ref':0}],
                        'rejected_code_findings':[]}
            elif schema is REFINER_SCHEMA:
                assert not images and 'R1' in prompt
                output={'candidates':[{'why':'try moving a resistor',
                                       'edits':[{'op':'MOVE','items':['R1'],'dx':2,'dy':0}]}]}
            else:
                raise AssertionError('unexpected model schema')
            jsonschema.validate(output,schema)
            self.stats['cached']+=1
            return LLMResult(output,True,'fake')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',FakeClaude)
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    assert calls[0] is L1_SCHEMA and CRITIQUE_SCHEMA in calls and REFINER_SCHEMA in calls
    assert manifest['model_run']['l1_attempts']>=1 and manifest['model_run']['l2_attempts']>=1
    assert manifest['model_run']['calls']['live']==0
    assert manifest['ir_status']==manifest['svg_status']=='pass'
    assert (out/'drawing.svg').is_file() and (out/'truth.json').is_file()
    assert any(json.loads(line)['event']=='attempt' for line in (out/'l1.jsonl').read_text().splitlines())
    assert any(json.loads(line)['event']=='attempt' for line in (out/'l2.jsonl').read_text().splitlines())
    index=json.loads((out/'stages/index.json').read_text())
    assert all(index[name]['status']=='completed' for name in ('structure','placement','baseline','l1','l2','final'))
    assert (out/'stages/netlist.json').is_file() and (out/'stages/netlist_adapter.json').is_file()
    assert json.loads((out/'stages/final.verification.json').read_text())['svg_status']=='pass'


def test_model_failure_falls_back_only_to_verified_baseline(monkeypatch,tmp_path):
    class BrokenClaude:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,*args,**kwargs):
            raise LLMError('offline and not cached')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',BrokenClaude)
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['delivered_from']=='baseline'
    assert manifest['optimization_attempted'] and not manifest['optimized']
    assert manifest['ir_status']==manifest['svg_status']=='pass'
    assert 'offline and not cached' in manifest['model_run']['fallback_reason']
    assert len(manifest['model_run']['request_failures'])==3
    assert (out/'drawing.svg').exists()
    index=json.loads((out/'stages/index.json').read_text())
    assert index['l1']['status']=='failed' and index['l2']['status']=='skipped'


def test_l2_failure_retries_then_falls_back_to_baseline(monkeypatch,tmp_path):
    class L2Failure:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,prompt,schema,system='',images=()):
            if schema is L1_SCHEMA:
                return LLMResult({'candidates':[]},True,'fake')
            raise LLMError('L2 model unavailable')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',L2Failure)
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model-offline'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['optimization_mode']=='model' and manifest['delivered_from']=='baseline'
    assert manifest['model_run']['failed_stage']=='L2'
    assert len(manifest['model_run']['request_failures'])==3
    index=json.loads((out/'stages/index.json').read_text())
    assert index['l1']['status']=='completed' and index['l2']['status']=='failed'
    assert (out/'stages/final.json').read_bytes()==(out/'stages/baseline.json').read_bytes()


def test_no_unverified_baseline_is_delivered(monkeypatch,tmp_path):
    real_env=deliver_schematic.SchemdrawEnv
    class BrokenRenderer(real_env):
        def render(self,n,layout,path):
            Path(path).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
            return str(path)

    monkeypatch.setattr(deliver_schematic,'SchemdrawEnv',BrokenRenderer)
    out=tmp_path/'delivery'
    # --no-local-ground: ground symbols render through formal_svg, not this broken renderer
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model-offline','--no-local-ground'])==1
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['delivered_from']=='none' and not (out/'drawing.svg').exists()
    assert json.loads((out/'stages/baseline.verification.json').read_text())['svg_status']!='pass'


def test_l2_is_blocked_when_l1_input_cannot_pass_formal_gate(monkeypatch,tmp_path):
    from agents.loop.interfaces import VerifyResult
    class L1Only:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}
        def ask(self,prompt,schema,system='',images=()):
            assert schema is L1_SCHEMA, 'L2 must not be called with an unverified input'
            return LLMResult({'candidates':[]},True,'fake')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',L1Only)
    monkeypatch.setattr('agents.formal_support.StrictFormalEnv.verify',
                        lambda self,n,layout: VerifyResult(False,['forced formal failure'],exact=False))
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model-offline'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['model_run']['blocked_stage']=='L2'
    assert json.loads((out/'stages/index.json').read_text())['l2']['status']=='blocked'


def test_offline_requires_model(tmp_path):
    with pytest.raises(SystemExit):
        deliver_schematic.main([str(SOURCE),'--out',str(tmp_path/'delivery'),'--optimize','--model-offline'])


def test_judge_requires_model_mode_and_reports_its_use(monkeypatch,tmp_path):
    from agents.judge.pairwise import JUDGE_SCHEMA
    with pytest.raises(SystemExit):
        deliver_schematic.main([str(SOURCE),'--out',str(tmp_path/'rule'),'--optimize','--judge'])
    pictures=[]

    class FakeClaude:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,prompt,schema,system='',images=()):
            if schema is JUDGE_SCHEMA:
                # the two pictures are separate files (not both current.png), both present now
                assert len(images)==2 and images[0]!=images[1] and all(Path(i).is_file() for i in images)
                pictures.append([Path(i).name for i in images])
                # prefers the candidate (drawn as a.png) in both orders
                first='picture1' if Path(images[0]).name=='a.png' else 'picture2'
                output={'differences':[],'winner':first,'confidence':'high','reason':'r'}
            elif schema is L1_SCHEMA:
                output={'candidates':[]}
            elif schema is REFINER_SCHEMA:
                output={'candidates':[{'why':'try moving a resistor','edits':[{'op':'MOVE','items':['R1'],'dx':dx,'dy':0}]}
                                      for dx in (1,-1,2)]}
            elif schema is CRITIQUE_SCHEMA:
                output={'critiques':[{'rule':'R1','targets':['R1'],'message':'inspect R1',
                                      'severity':'medium','source':'picture','code_ref':0}],
                        'rejected_code_findings':[]}
            else:
                raise AssertionError('unexpected model schema')
            jsonschema.validate(output,schema)
            self.stats['cached']+=1
            return LLMResult(output,True,'fake')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',FakeClaude)
    monkeypatch.setattr('agents.loop.loop.l2_score_all',lambda *a,**k:({},0.5))   # a flat rubric: ties go to the judge
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline','--judge','--judge-max','2'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    stats=manifest['model_run']['judge']
    assert stats['max_comparisons']==2 and 1<=stats['comparisons']==len(pictures)//2<=2 and stats['preferred']>=1
    assert manifest['model_run']['l2_accepted']>=1
    assert all(names in (['a.png','b.png'],['b.png','a.png']) for names in pictures)


def test_judge_failures_keep_the_delivery_and_its_request_budget(monkeypatch,tmp_path):
    """Codex review of 6.5: a failing picture folder counts as no preference (the drawing is still
    delivered), and a flaky judge request is not retried, so the requests stay within 2 * --judge-max."""
    from agents.judge.pairwise import JUDGE_SCHEMA
    judge_requests=[]

    class FakeClaude:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,prompt,schema,system='',images=()):
            if schema is JUDGE_SCHEMA:
                judge_requests.append(1)
                raise LLMError('flaky')
            if schema is L1_SCHEMA:
                output={'candidates':[]}
            elif schema is REFINER_SCHEMA:
                output={'candidates':[{'why':'w','edits':[{'op':'MOVE','items':['R1'],'dx':dx,'dy':0}]}
                                      for dx in (1,-1,2)]}
            else:
                output={'critiques':[{'rule':'R1','targets':['R1'],'message':'inspect R1',
                                      'severity':'medium','source':'picture','code_ref':0}],
                        'rejected_code_findings':[]}
            self.stats['cached']+=1
            return LLMResult(output,True,'fake')
    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',FakeClaude)
    monkeypatch.setattr('agents.loop.loop.l2_score_all',lambda *a,**k:({},0.5))
    out=tmp_path/'flaky'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline','--judge','--judge-max','3'])==0
    stats=json.loads((out/'delivery.json').read_text())['model_run']['judge']
    assert stats['comparisons']==3==stats['failures'] and len(judge_requests)<=2*3

    def no_folder(*a,**k):
        raise OSError('no space left')
    import types
    monkeypatch.setattr('agents.judge.pairwise.tempfile',types.SimpleNamespace(mkdtemp=no_folder))   # only the judge's folder
    out=tmp_path/'nofolder'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline','--judge'])==0
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['delivered_from']!='none' and manifest['model_run']['judge']['failures']>=1
    assert manifest['model_run']['fallback_reason'] is None


@pytest.mark.parametrize('extra',[['--judge-max','11'],['--judge-keep','OUT/judge'],['--judge-keep','OUT'],
                                  ['--judge-keep','OUT/..']])
def test_judge_arguments_keep_the_request_cap_and_an_empty_delivery_directory(tmp_path,extra):
    """--judge-max above 10 would exceed D4's 20 requests; a picture directory inside (or around) --out
    would make the delivery directory non-empty and fail the whole delivery."""
    out=tmp_path/'out'
    extra=[x.replace('OUT',str(out)) for x in extra]
    with pytest.raises(SystemExit):
        deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--judge',*extra])
    assert not out.exists()
