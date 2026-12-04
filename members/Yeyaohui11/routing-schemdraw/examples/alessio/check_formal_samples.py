"""Development smoke run with per-circuit isolation; not the formal team batch."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

repo=Path(__file__).resolve().parents[5]
p=argparse.ArgumentParser()
p.add_argument('--samples',type=Path,default=repo/'project/tests/data/netlist_ir/samples')
p.add_argument('--out',type=Path,required=True)
p.add_argument('--timeout',type=float,default=45)
a=p.parse_args()
if not a.samples.is_dir(): p.error('sample directory does not exist')
if a.timeout<=0: p.error('timeout must be positive')
if a.out.exists() and any(a.out.iterdir()): p.error('--out must be empty')
samples=sorted(a.samples.glob('*.spi'))
if not samples: p.error('no .spi samples found')
a.out.mkdir(parents=True,exist_ok=True)
runner=Path(__file__).with_name('run_formal_integration.py')
records=[]
for source in samples:
    target=a.out/source.stem
    try:
        result=subprocess.run([sys.executable,str(runner),'--spice',str(source),'--out',str(target)],
                              capture_output=True,text=True,timeout=a.timeout)
        report=target/'acceptance.json'; failure=target/'failure.json'
        if report.exists():
            rep=json.loads(report.read_text(encoding='utf-8'))
            record={'source':source.name,'ir_status':rep['ir_status'],'svg_status':rep['svg_status'],
                    'ir_metrics':rep['metrics'].get('ir'),'svg_metrics':rep['metrics'].get('svg'),
                    'error_count':sum(d['severity']=='error' for d in rep['diffs']),
                    'warning_count':sum(d['severity']=='warning' for d in rep['diffs'])}
            record['status']='pass' if result.returncode==0 else 'failed_acceptance'
        else:
            (target/'drawing.svg').unlink(missing_ok=True)
            reason=json.loads(failure.read_text(encoding='utf-8'))['error'] if failure.exists() else result.stderr.strip()
            record={'source':source.name,'status':'failed_before_acceptance','error':reason}
    except subprocess.TimeoutExpired:
        (target/'drawing.svg').unlink(missing_ok=True)
        record={'source':source.name,'status':'timeout','timeout_seconds':a.timeout}
    records.append(record)
    print(f"{source.name}: {record['status']}",flush=True)
summary={'scope':'development sample smoke run; no L1/L2 and not held out',
         'total':len(records),'passed':sum(r['status']=='pass' for r in records),'cases':records}
(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
print(f"Passed {summary['passed']}/{summary['total']}; see {a.out/'summary.json'}")
