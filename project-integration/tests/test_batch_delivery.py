"""Per-case isolation must never list an absent or timed-out image as delivered."""
import csv
import importlib.util
import json
from pathlib import Path
import subprocess


SCRIPT=Path(__file__).resolve().parents[1]/'scripts/delivery/batch_schematics.py'
spec=importlib.util.spec_from_file_location('batch_schematics',SCRIPT)
batch=importlib.util.module_from_spec(spec);spec.loader.exec_module(batch)


def test_continues_after_failure_and_requires_the_actual_svg(tmp_path,monkeypatch):
    inputs=tmp_path/'in'; inputs.mkdir()
    for name in ('a.sp','b.sp','c.sp'): (inputs/name).write_text('test')
    def fake(command,**kw):
        name=Path(command[2]).stem; out=Path(command[4]);out.mkdir()
        data={'delivered_from':'final','ir_status':'pass','svg_status':'pass',
              'attempts':[{'origin':'final','report':'report.json'}]}
        (out/'delivery.json').write_text(json.dumps(data))
        (out/'report.json').write_text(json.dumps({'ir_status':'pass','svg_status':'pass'}))
        (out/'layout.json').write_text('{}'); (out/'truth.json').write_text('{}')
        if name=='a': (out/'drawing.svg').write_text('<svg/>')
        return subprocess.CompletedProcess(command,0,stdout='',stderr='')
    monkeypatch.setattr(batch.subprocess,'run',fake)
    out=tmp_path/'out'
    assert batch.main([str(inputs),'--out',str(out)])==1
    with (out/'manifest.csv').open(newline='') as f: rows=list(csv.DictReader(f))
    assert [r['status'] for r in rows]==['delivered','failed','failed']
    assert rows[1]['drawing']==rows[2]['drawing']==''
    assert json.loads((out/'summary.json').read_text())['dual_acceptance_rate']==1/3


def test_timeout_removes_partial_svg_and_records_none(tmp_path,monkeypatch):
    inputs=tmp_path/'in';inputs.mkdir();(inputs/'slow.spi').write_text('test')
    def fake(command,**kw):
        out=Path(command[4]);out.mkdir()
        (out/'drawing.svg').write_text('partial')
        raise subprocess.TimeoutExpired(command,kw['timeout'])
    monkeypatch.setattr(batch.subprocess,'run',fake)
    out=tmp_path/'out'
    assert batch.main([str(inputs),'--out',str(out),'--timeout','0.01'])==1
    assert not (out/'slow/drawing.svg').exists()
    assert json.loads((out/'slow/delivery.json').read_text())['delivered_from']=='none'


def test_batch_reports_when_model_falls_back_to_baseline(tmp_path,monkeypatch):
    inputs=tmp_path/'in';inputs.mkdir();(inputs/'a.sp').write_text('test')
    def fake(command,**kw):
        assert '--no-optimize' not in command and '--optimize' not in command
        out=Path(command[4]);out.mkdir()
        (out/'delivery.json').write_text(json.dumps({
            'delivered_from':'baseline','ir_status':'pass','svg_status':'pass',
            'optimization_mode':'model','model_run':{'fallback_reason':'model unavailable'},
            'attempts':[{'origin':'baseline','report':'report.json'}]}))
        (out/'report.json').write_text(json.dumps({'ir_status':'pass','svg_status':'pass'}))
        for name in ('drawing.svg','layout.json','truth.json'): (out/name).write_text('present')
        return subprocess.CompletedProcess(command,0,stdout='',stderr='')
    monkeypatch.setattr(batch.subprocess,'run',fake)
    out=tmp_path/'out'
    assert batch.main([str(inputs),'--out',str(out)])==0
    with (out/'manifest.csv').open(newline='') as f: row=next(csv.DictReader(f))
    assert row['delivered_from']=='baseline' and row['optimization_mode']=='model'
    assert row['model_fallback_reason']=='model unavailable'


def test_local_symbol_flags_are_forwarded_and_recorded(tmp_path,monkeypatch):
    inputs=tmp_path/'in';inputs.mkdir()
    for name in ('a.sp','b.sp'): (inputs/name).write_text('test')
    seen=[]
    def fake(command,**kw):
        seen.append(command)
        name=Path(command[2]).stem;out=Path(command[4]);out.mkdir()
        data={'delivered_from':'final','ir_status':'pass','svg_status':'pass',
              'attempts':[{'origin':'final','report':'report.json'}],
              'local_ground':{'requested':True,'applied':name=='a','symbols':2 if name=='a' else 0},
              'local_supply':{'requested':True,'applied':True,'symbols':1}}
        (out/'delivery.json').write_text(json.dumps(data))
        (out/'report.json').write_text(json.dumps({'ir_status':'pass','svg_status':'pass'}))
        for f in ('drawing.svg','layout.json','truth.json'): (out/f).write_text('present')
        return subprocess.CompletedProcess(command,0,stdout='',stderr='')
    monkeypatch.setattr(batch.subprocess,'run',fake)
    out=tmp_path/'out'
    batch.main([str(inputs),'--out',str(out),'--optimize','--local-ground','--local-supply'])
    assert all('--local-ground' in c and '--local-supply' in c for c in seen)
    with (out/'manifest.csv').open(newline='') as f: rows=list(csv.DictReader(f))
    assert [(r['local_ground_symbols'],r['local_supply_symbols']) for r in rows]==[('2','1'),('0','1')]


def test_local_symbol_flags_are_off_by_default(tmp_path,monkeypatch):
    inputs=tmp_path/'in';inputs.mkdir();(inputs/'a.sp').write_text('test')
    seen=[]
    def fake(command,**kw):
        seen.append(command);out=Path(command[4]);out.mkdir()
        return subprocess.CompletedProcess(command,1,stdout='',stderr='x')
    monkeypatch.setattr(batch.subprocess,'run',fake)
    out=tmp_path/'out'
    batch.main([str(inputs),'--out',str(out),'--optimize'])
    assert '--local-ground' not in seen[0] and '--local-supply' not in seen[0]
    with (out/'manifest.csv').open(newline='') as f: row=next(csv.DictReader(f))
    assert row['local_ground_symbols']==row['local_supply_symbols']==''
