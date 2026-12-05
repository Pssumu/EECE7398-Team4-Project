"""A delivery must correspond to the exact dual-verified SVG and layout."""
import copy
import json
from pathlib import Path

import pytest

from acceptance.delivery import deliver_verified
from agents.ir import Layout, Netlist, load_json

FIX=Path(__file__).resolve().parents[2]/'members/Zhaoting-Zhou/fixtures/five_t_ota/ok'


@pytest.fixture
def sample():
    return (json.loads((FIX/'netlist.json').read_text()),load_json(Netlist,FIX/'netlist.ir.json'),
            load_json(Layout,FIX/'layout.json'))


class ReferenceRenderer:
    def render(self,n,layout,path):
        Path(path).write_text((FIX/'expected.svg').read_text(),encoding='utf-8')


class InvalidRenderer:
    def render(self,n,layout,path):
        Path(path).write_text('<svg><g/></svg>',encoding='utf-8')


def test_skips_bad_final_and_delivers_verified_baseline(tmp_path,sample):
    truth,n,good=sample
    bad=copy.deepcopy(good); bad.wires=[]
    out=tmp_path/'result'
    result=deliver_verified(truth,n,[('final',bad),('baseline',good)],ReferenceRenderer(),out)
    assert result['delivered_from']=='baseline'
    assert result['attempts'][0]['ir_status']=='fail'
    assert result['ir_status']==result['svg_status']=='pass'
    assert (out/'drawing.svg').exists() and (out/'layout.json').exists()


def test_unverifiable_svg_is_not_delivered(tmp_path,sample):
    truth,n,layout=sample; out=tmp_path/'result'
    result=deliver_verified(truth,n,[('final',layout)],InvalidRenderer(),out)
    assert result['delivered_from']=='none'
    assert result['attempts'][0]['svg_status']=='unverifiable'
    assert not (out/'drawing.svg').exists()
    assert not list(out.glob('.candidate-*.svg'))


def test_svg_failure_falls_back_to_another_verified_candidate(tmp_path,sample):
    class FirstInvalid:
        calls=0
        def render(self,n,layout,path):
            self.calls+=1
            content='<svg><g/></svg>' if self.calls==1 else (FIX/'expected.svg').read_text()
            Path(path).write_text(content,encoding='utf-8')
    truth,n,layout=sample; out=tmp_path/'result'
    result=deliver_verified(truth,n,[('final',layout),('last_ok',layout)],FirstInvalid(),out)
    assert result['delivered_from']=='last_ok'
    assert result['attempts'][0]['svg_status']=='unverifiable'
    assert result['attempts'][1]['svg_status']=='pass'
    assert (out/'drawing.svg').read_text()==(FIX/'expected.svg').read_text()


def test_verified_label_recovery_keeps_its_origin(tmp_path,sample):
    truth,n,layout=sample
    result=deliver_verified(truth,n,[('label_recovery',layout)],ReferenceRenderer(),tmp_path/'result')
    assert result['delivered_from']=='label_recovery'


def test_existing_output_is_never_overwritten(tmp_path,sample):
    truth,n,layout=sample; (tmp_path/'drawing.svg').write_text('keep')
    with pytest.raises(ValueError,match='must be empty'):
        deliver_verified(truth,n,[('final',layout)],ReferenceRenderer(),tmp_path)
    assert (tmp_path/'drawing.svg').read_text()=='keep'
