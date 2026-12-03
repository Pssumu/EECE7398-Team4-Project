"""Compare the original and optimized routers on fixed placed layouts.

Uses the same independent metrics and verifier on both; no L1/L2 optimization.
"""
import argparse
import csv
from pathlib import Path
from agents.spice import read_spice
from agents.rubric.structure_lite import analyze
from agents.place import place
from agents.loop.mocks import MockEnv
from circuitviz.alessio import SchemdrawEnv
from circuitviz.quality import metrics, legacy_text_clashes

p=argparse.ArgumentParser();p.add_argument('spice_dir',type=Path);p.add_argument('--out',type=Path,default=Path('benchmark-output'))
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
files=sorted(a.spice_dir.glob('*.sp'))
if not files:raise SystemExit('No .sp files in '+str(a.spice_dir))
base=MockEnv();new=SchemdrawEnv(); keys=('crossings','net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes','wire_length','bends','area'); rows=[]
for path in files:
 n=read_spice(path);fixed=place(n,analyze(n));old=base.route(n,fixed);cur=new.route(n,fixed)
 row={'circuit':path.stem, 'legacy_label_clashes':len(legacy_text_clashes(n,old))}
 for tag,layout in (('before',old),('after',cur)):
  m=metrics(n,layout);v=base.verify(n,layout)
  row.update({f'{tag}_{k}':m[k] for k in keys});row[f'{tag}_exact']=v.exact;row[f'{tag}_shorts']=v.shorts
 rows.append(row)
with (a.out/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
 writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
for k in keys:
 print(f'{k}: {sum(r["before_"+k] for r in rows):.2f} -> {sum(r["after_"+k] for r in rows):.2f}')
print('text clashes using original label positions:',sum(r['legacy_label_clashes'] for r in rows))
print('exact:',sum(bool(r['before_exact']) for r in rows),'->',sum(bool(r['after_exact']) for r in rows),'/',len(rows))
print('changed:',sum(any(r['before_'+k]!=r['after_'+k] for k in keys) for r in rows),'/',len(rows))
print('CSV:',a.out/'comparison.csv')
