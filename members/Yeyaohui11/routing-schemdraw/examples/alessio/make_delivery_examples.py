"""Reproducible illustrative successes and a clearly marked failure; not test set evaluation."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from agents.examples import five_t_ota
from agents.place import place
from agents.rubric.structure_lite import analyze
from agents.spice import read_spice
from agents.l1.loop import L1Config, run_l1
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig, run
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
from circuitviz.label_repair import repair_shorts_with_labels
from circuitviz.recommend import recommend

p=argparse.ArgumentParser();p.add_argument('spice_dir',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True);env=SchemdrawEnv(require_mos_bodies=True);records=[]
def emit(name,n,l,stage,**extra):
    verdict=env.verify(n,l); svg=a.out/(name+'.svg');env.render(n,l,svg)
    if not verdict.exact:
        ns='http://www.w3.org/2000/svg';ET.register_namespace('',ns)
        doc=ET.parse(svg);root=doc.getroot();x,y,w,h=map(float,root.get('viewBox').split());pad=35
        root.set('viewBox',f'{x} {y-pad} {w} {h+pad}')
        oldh=root.get('height','');root.set('height',f'{h+pad}pt' if oldh.endswith('pt') else str(h+pad))
        text=ET.SubElement(root,f'{{{ns}}}text',{'id':'cv-failure-banner','x':str(x+5),'y':str(y-10),
          'font-family':'sans-serif','font-size':'16','fill':'red'})
        text.text='NOT ACCEPTED: layout verification failed; see report'
        doc.write(svg,encoding='unicode')
    else:env.render(n,l,a.out/(name+'.png'))
    records.append({'case':name,'source':n.name,'stage':stage,'devices':len(n.devices),
                    'visible_mos_bodies':all(p.show_body for p in l.placements if n.device(p.device).type.value in ('nmos','pmos')),
                    'layout_exact':verdict.exact,'shorts':verdict.shorts,'svg_status':'unverifiable',
                    'differences':verdict.differences,'metrics':env.metrics(n,l),**extra})
    return verdict
n,_,layout=five_t_ota();layout=env.route(n,prepare_mos_bodies(n,layout));emit('ota-success',n,layout,'initial')
n=read_spice(a.spice_dir/'ag-1006.sp');s=analyze(n);initial=env.route(n,prepare_mos_bodies(n,place(n,s)))
fixed,changes=repair_shorts_with_labels(n,initial);v=emit('ag1006-not-accepted',n,fixed,'after optional label repair',label_repairs=changes)
if v.exact:raise RuntimeError('ag-1006 failure example no longer fails; update the manifest')
n=read_spice(a.spice_dir/'ag-749.sp');s=analyze(n);initial=env.route(n,prepare_mos_bodies(n,place(n,s)))
if not env.verify(n,initial).exact:raise RuntimeError('ag-749 initial layout not exact')
l1=run_l1(n,initial,s,env,RuleL1Agent(per_problem=3),L1Config(max_iters=1,max_candidates=3),recommend_fn=recommend)
l2=run(n,l1.layout,s,env,RuleCritic(),RuleRefiner(),LoopConfig(max_rounds=1,max_candidates=2,max_critiques=3))
if not l2.accepted or not env.verify(n,l2.layout).exact:raise RuntimeError('ag-749 L2 did not produce an exact accepted edit')
emit('ag749-l1',n,l1.layout,'L1',rubric_score=l2.start_score)
emit('ag749-l2',n,l2.layout,'L2',rubric_score=l2.score,accepted_edits=l2.accepted)
(a.out/'manifest.json').write_text(json.dumps({'purpose':'illustrations, not held-out evaluation','cases':records},indent=2)+'\n')
print('Generated',len(records),'examples in',a.out)
