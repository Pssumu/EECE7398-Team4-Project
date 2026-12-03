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
from scripts import deliver_schematic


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


def test_model_failure_is_reported_and_never_delivered(monkeypatch,tmp_path):
    class BrokenClaude:
        def __init__(self,**kwargs):
            self.stats={'live':0,'cached':0}

        def ask(self,*args,**kwargs):
            raise LLMError('offline and not cached')

    monkeypatch.setattr('agents.llm.claude_cli.ClaudeCLI',BrokenClaude)
    out=tmp_path/'delivery'
    assert deliver_schematic.main([str(SOURCE),'--out',str(out),'--model','--model-offline'])==1
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['delivered_from']=='none' and 'offline and not cached' in manifest['failure']
    assert not (out/'drawing.svg').exists()


def test_offline_requires_model(tmp_path):
    with pytest.raises(SystemExit):
        deliver_schematic.main([str(SOURCE),'--out',str(tmp_path/'delivery'),'--model-offline'])
