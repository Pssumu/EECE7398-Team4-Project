"""Isolated local batch: one process per circuit, manifest and explicit failures."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import time


def symbols(data,key,requested,status):
    """Symbols used in the delivered drawing: '' when not requested or not delivered, 0 when the rail was kept."""
    if not requested or status!='delivered': return ''
    info=data.get(key)
    return info.get('symbols',0) if isinstance(info,dict) and info.get('applied') else 0


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path,help='Directory of .sp, .spi or .cir files')
    p.add_argument('--out',type=Path,required=True,help='New or empty output directory')
    p.add_argument('--timeout',type=float,default=240,help='Hard per-circuit time limit in seconds')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--optimize',action='store_true',help='Use rule-based L1/L2')
    mode.add_argument('--no-optimize',action='store_true',help='Skip L1/L2')
    mode.add_argument('--model',action='store_true',help='Use model L1/L2 (default)')
    p.add_argument('--model-offline',action='store_true',help='Only use cached model responses')
    p.add_argument('--model-attempts',type=int,default=3)
    p.add_argument('--model-timeout',type=int,default=45)
    p.add_argument('--recover-congestion',action='store_true',help='Opt in to experimental label-based recovery')
    p.add_argument('--recovery-max-crossings',type=int,default=20)
    p.add_argument('--local-ground',action='store_true',
                   help='Passed to each case: try named local ground symbols; keep the rail if checks fail')
    p.add_argument('--local-supply',action='store_true',
                   help='Passed to each case: try named local supply symbols; keep the rail if checks fail')
    a=p.parse_args(argv)
    if not a.inputs.is_dir(): p.error('inputs must be a directory')
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())): p.error('--out must be empty')
    if a.timeout<=0: p.error('--timeout must be positive')
    if min(a.model_attempts,a.model_timeout)<1: p.error('model attempts and timeout must be positive')
    if a.model_offline and (a.optimize or a.no_optimize): p.error('--model-offline requires model mode')
    if a.recovery_max_crossings<0: p.error('--recovery-max-crossings must be nonnegative')
    files=sorted(x for x in a.inputs.iterdir() if x.is_file() and x.suffix.lower() in ('.sp','.spi','.cir'))
    if not files: p.error('no .sp, .spi or .cir files found')
    if len({x.stem.casefold() for x in files})!=len(files): p.error('input stems must be unique')
    a.out.mkdir(parents=True,exist_ok=True)
    runner=Path(__file__).with_name('deliver_schematic.py')
    rows=[]
    for source in files:
        case=a.out/source.stem
        command=[sys.executable,str(runner),str(source),'--out',str(case)]
        if a.optimize: command.append('--optimize')
        if a.no_optimize: command.append('--no-optimize')
        if a.model_offline: command.append('--model-offline')
        if not (a.optimize or a.no_optimize):
            command.extend(['--model-attempts',str(a.model_attempts),'--model-timeout',str(a.model_timeout)])
        if a.recover_congestion:
            command.extend(['--recover-congestion','--recovery-max-crossings',str(a.recovery_max_crossings)])
        if a.local_ground: command.append('--local-ground')
        if a.local_supply: command.append('--local-supply')
        start=time.monotonic()
        try:
            result=subprocess.run(command,capture_output=True,text=True,timeout=a.timeout)
            try:
                data=json.loads((case/'delivery.json').read_text(encoding='utf-8'))
                if not isinstance(data,dict): data={}
            except (OSError,ValueError):
                data={}
            report={}
            attempts=data.get('attempts',[])
            if isinstance(attempts,list) and attempts and isinstance(attempts[-1],dict):
                name=attempts[-1].get('report','')
                if isinstance(name,str) and name and Path(name).name==name:
                    try:
                        report=json.loads((case/name).read_text(encoding='utf-8'))
                        if not isinstance(report,dict): report={}
                    except (OSError,ValueError):
                        report={}
            accepted=(result.returncode==0 and data.get('delivered_from') in ('final','last_ok','baseline','label_recovery')
                      and data.get('ir_status')=='pass' and data.get('svg_status')=='pass'
                      and isinstance(attempts,list) and attempts and isinstance(attempts[-1],dict)
                      and attempts[-1].get('origin')==data.get('delivered_from')
                      and report.get('ir_status')=='pass' and report.get('svg_status')=='pass'
                      and all((case/f).is_file() for f in ('drawing.svg','layout.json','truth.json')))
            status='delivered' if accepted else 'failed'
            if not accepted:
                (case/'drawing.svg').unlink(missing_ok=True)
            reason=data.get('failure') or (result.stderr.strip() if not data else '')
            if not reason and status=='failed':
                reason='; '.join(str(x.get('reason') or f"IR={x.get('ir_status','?')} SVG={x.get('svg_status','?')}")
                                 for x in attempts if isinstance(x,dict)) if isinstance(attempts,list) else ''
            if not reason and status=='failed': reason='missing or invalid delivery output'
            if not accepted and data.get('delivered_from') not in (None,'none'):
                data.update(delivered_from='none',drawing=None,ir_status='unverifiable',
                            svg_status='unverifiable',failure=reason)
                (case/'delivery.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
        except subprocess.TimeoutExpired:
            # A killed process may leave a temporary or even partially written
            # output. Do not list or retain it as a delivered drawing.
            for f in [case/'drawing.svg',*case.glob('.candidate-*.svg')]: f.unlink(missing_ok=True)
            data={}; status='timeout'; reason=f'exceeded {a.timeout:g}s'
            case.mkdir(parents=True,exist_ok=True)
            (case/'delivery.json').write_text(json.dumps({'delivered_from':'none','drawing':None,
                'ir_status':'unverifiable','svg_status':'unverifiable','failure':reason},indent=2)+'\n',encoding='utf-8')
        row={'source':source.name,'status':status,'delivered_from':data.get('delivered_from','none') if status=='delivered' else 'none',
             'ir_status':data.get('ir_status','unverifiable') if status=='delivered' else 'unverifiable',
             'svg_status':data.get('svg_status','unverifiable') if status=='delivered' else 'unverifiable',
             'nets_matched':(report.get('metrics',{}).get('ir') or {}).get('nets_matched','') if status=='delivered' else '',
             'nets_total':(report.get('metrics',{}).get('ir') or {}).get('nets_total','') if status=='delivered' else '',
             'warning_count':sum(d.get('severity')=='warning' for d in report.get('diffs',[])) if status=='delivered' else '',
             'optimization_mode':data.get('optimization_mode','unknown'),
             'model_fallback_reason':(data.get('model_run') or {}).get('fallback_reason') or '',
             'local_ground_symbols':symbols(data,'local_ground',a.local_ground,status),
             'local_supply_symbols':symbols(data,'local_supply',a.local_supply,status),
             'drawing':f'{source.stem}/drawing.svg' if status=='delivered' else '',
             'elapsed_seconds':round(time.monotonic()-start,3),'failure_reason':reason}
        rows.append(row)
        print(f"{source.name}: {status} ({row['delivered_from']})",flush=True)
    with (a.out/'manifest.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    passed=sum(r['status']=='delivered' for r in rows)
    summary={'total':len(rows),'delivered':passed,'delivery_rate':passed/len(rows),
             'dual_acceptance_rate':passed/len(rows),'failed_or_timed_out':len(rows)-passed,
             'scope':'development batch; no independent-test or human-rating claim'}
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(f"Delivered {passed}/{len(rows)}; see {a.out/'manifest.csv'}")
    return 0 if passed==len(rows) else 1


if __name__=='__main__':
    raise SystemExit(main())
