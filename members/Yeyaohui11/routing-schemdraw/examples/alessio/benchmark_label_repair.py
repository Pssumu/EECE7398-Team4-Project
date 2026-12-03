"""Evaluate optional label-based short repair on fixed proto20 placements."""
import argparse
import csv
import time
import warnings
from pathlib import Path
from agents.spice import read_spice
from agents.rubric.structure_lite import analyze
from agents.place import place
from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
from circuitviz.label_repair import repair_shorts_with_labels

p=argparse.ArgumentParser()
p.add_argument('spice_dir',type=Path)
p.add_argument('--out',type=Path,default=Path('result/label-benchmark'))
p.add_argument('--render',action='store_true',help='Also render each repaired layout to SVG')
p.add_argument('--four-terminal',action='store_true',help='Show all MOS body terminals before routing')
a=p.parse_args();files=sorted(a.spice_dir.glob('*.sp'))
if not files: raise SystemExit(f'No .sp files in {a.spice_dir}')
a.out.mkdir(parents=True,exist_ok=True)
env=SchemdrawEnv(require_mos_bodies=a.four_terminal);rows=[];start=time.perf_counter()
for path in files:
    n=read_spice(path); initial=place(n,analyze(n))
    if a.four_terminal: initial=prepare_mos_bodies(n,initial)
    original=env.route(n,initial)
    fixed,changes=repair_shorts_with_labels(n,original)
    before,after=env.verify(n,original),env.verify(n,fixed)
    bm,am=env.metrics(n,original),env.metrics(n,fixed)
    row={'circuit':path.stem,'four_terminal':a.four_terminal,'before_exact':before.exact,'after_exact':after.exact,
         'before_shorts':before.shorts,'after_shorts':after.shorts,
         'before_crossings':bm['crossings'],'after_crossings':am['crossings'],
         'before_contacts':bm['net_contacts'],'after_contacts':am['net_contacts'],
         'before_text_clashes':bm['text_clashes'],'after_text_clashes':am['text_clashes'],
         'replacements':len(changes),'labels_added':len(fixed.labels)-len(original.labels)}
    if a.render:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning)
                env.render(n,fixed,a.out/(path.stem+'.svg'))
            row['render']='ok'
        except ValueError as exc:
            row['render']='failed: '+str(exc)
    rows.append(row)
with (a.out/'label_repair.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
print('cases:',len(rows),'exact:',sum(r['before_exact'] for r in rows),'->',sum(r['after_exact'] for r in rows))
print('shorts:',sum(r['before_shorts'] for r in rows),'->',sum(r['after_shorts'] for r in rows))
print('crossings:',sum(r['before_crossings'] for r in rows),'->',sum(r['after_crossings'] for r in rows))
print('contacts:',sum(r['before_contacts'] for r in rows),'->',sum(r['after_contacts'] for r in rows))
print('text clashes:',sum(r['before_text_clashes'] for r in rows),'->',sum(r['after_text_clashes'] for r in rows))
print('labels added:',sum(r['labels_added'] for r in rows),'changed:',[r['circuit'] for r in rows if r['replacements']])
if a.render:print('render errors:',[(r['circuit'],r['render']) for r in rows if r['render']!='ok'])
print('total seconds:',round(time.perf_counter()-start,2),'output:',a.out)
