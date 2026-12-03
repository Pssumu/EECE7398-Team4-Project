"""Per-case isolation must never list an absent or timed-out image as delivered."""
import csv
import importlib.util
import json
from pathlib import Path
import subprocess


SCRIPT=Path(__file__).resolve().parents[1]/'scripts/batch_schematics.py'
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
