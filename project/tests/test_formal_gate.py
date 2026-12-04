"""The intermediate gate must reject actual shorts and broken SVGs."""
import copy
import json
from pathlib import Path

from agents.formal_support import RetryingModel, StrictFormalEnv
from agents.ir import Layout, Netlist, Wire, load_json
from agents.llm.claude_cli import LLMError
from agents.loop.interfaces import VerifyResult

FIX=Path(__file__).resolve().parents[2]/'members/Zhaoting-Zhou/fixtures/five_t_ota/ok'


class PermissiveLegacyEnv:
    def __init__(self, svg):
        self.svg=svg

    def verify(self,n,layout):
        # The old intermediate gate permits existing shorts when their count does not increase.
        return VerifyResult(True, [], shorts=1, exact=False)

    def render(self,n,layout,path):
        Path(path).write_text(self.svg,encoding='utf-8')
        return str(path)


def test_actual_short_rejected_even_when_legacy_gate_allows_it():
    truth=json.loads((FIX/'netlist.json').read_text())
    n=load_json(Netlist,FIX/'netlist.ir.json')
    layout=load_json(Layout,FIX/'layout.json')
    strict=StrictFormalEnv(PermissiveLegacyEnv((FIX/'expected.svg').read_text()),truth)
    assert strict.verify(n,layout).ok
    bad=copy.deepcopy(layout)
    bad.wires.append(Wire('INP',[(0,10),(0,16)]))
    verdict=strict.verify(n,bad)
    assert not verdict.ok and not verdict.exact
    assert 'short' in ' '.join(verdict.differences).lower()


def test_svg_must_pass_as_well_as_layout():
    truth=json.loads((FIX/'netlist.json').read_text())
    n=load_json(Netlist,FIX/'netlist.ir.json')
    layout=load_json(Layout,FIX/'layout.json')
    verdict=StrictFormalEnv(PermissiveLegacyEnv('<svg/>'),truth).verify(n,layout)
    assert not verdict.ok and not verdict.exact


def test_model_request_recovers_after_transient_error():
    class Flaky:
        calls=0
        def ask(self,*args,**kwargs):
            self.calls+=1
            if self.calls==1:
                raise LLMError('temporary failure')
            return 'valid response'
    client=Flaky()
    retry=RetryingModel(client,attempts=3)
    assert retry.ask('prompt',{})=='valid response'
    assert client.calls==2 and retry.failures==['temporary failure']
