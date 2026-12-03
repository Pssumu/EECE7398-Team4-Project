"""Small reproducible L1 A/B smoke test; runs no network/model calls."""
import argparse, csv, time
from pathlib import Path
from agents.spice import read_spice
from agents.pipeline import run_pipeline
from agents.l1.rule_agent import RuleL1Agent
from agents.l1.loop import L1Config
from agents.loop.mocks import MockEnv
from circuitviz.alessio import SchemdrawEnv
from circuitviz.quality import metrics

p=argparse.ArgumentParser()
p.add_argument('spice_dir',type=Path)
p.add_argument('--ids',nargs='+',default=['ag-142','ag-1006','ag-734','ag-983'])
p.add_argument('--iters',type=int,default=1)
p.add_argument('--candidates',type=int,default=3)
p.add_argument('--out',type=Path,default=Path('example-output/comparison/l1_smoke.csv'))
a=p.parse_args()
if a.iters < 1 or a.candidates < 1: p.error('iterations and candidates must be positive')
rows=[]
for ident in a.ids:
 n=read_spice(a.spice_dir/(ident+'.sp'))
 for name,env in [('original',MockEnv()),('optimized',SchemdrawEnv())]:
  t=time.perf_counter()
  r=run_pipeline(n,env,l1_agent=RuleL1Agent(per_problem=a.candidates),
                 l1_cfg=L1Config(max_iters=a.iters,max_candidates=a.candidates))
  elapsed=time.perf_counter()-t
  m=metrics(n,r.layout);v=MockEnv().verify(n,r.layout)
  row={'circuit':ident,'router':name,'seconds':round(elapsed,3),'exact':v.exact,'shorts':v.shorts,
       **{k:m[k] for k in ('crossings','net_contacts','text_clashes','wire_length','bends')},
       'l1_attempts':r.l1.attempts,'stop':r.l1.stop}
  rows.append(row);print(row,flush=True)
a.out.parent.mkdir(parents=True,exist_ok=True)
with a.out.open('w',newline='',encoding='utf-8') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print('CSV:',a.out)
