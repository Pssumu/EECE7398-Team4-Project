"""Build a small blinded, same-renderer L1-vs-L2 pilot. No model calls.

The key must be outside the image directory and the team repository. The
result uses tuned proto20 circuits, so it is an internal pilot, not a held-out
study. A visible MOS body is mandatory for every generated image.
"""
import argparse
import csv
import json
import secrets
from pathlib import Path
from agents.spice import read_spice
from agents.place import place
from agents.rubric.structure_lite import analyze
from agents.l1.loop import L1Config, run_l1
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig, run
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
from circuitviz.recommend import recommend

p=argparse.ArgumentParser()
p.add_argument('spice_dir',type=Path)
p.add_argument('--ids',nargs='+',default=['ag-142','ag-364'])
p.add_argument('--out',type=Path,required=True,help='New empty directory to share with raters')
p.add_argument('--key',type=Path,required=True,help='Private answer key outside output and repository')
a=p.parse_args(); out=a.out.resolve(); key=a.key.resolve()
repo=Path(__file__).resolve().parents[5]
if key==out or out in key.parents: p.error('answer key must be outside the rater directory')
if key==repo or repo in key.parents: p.error('answer key must be outside the team repository')
if key.exists(): p.error('answer key already exists; choose a new path')
if out.exists() and any(out.iterdir()): p.error('output directory must be empty')
out.mkdir(parents=True,exist_ok=True);key.parent.mkdir(parents=True,exist_ok=True)
ids=list(a.ids);secrets.SystemRandom().shuffle(ids);answers=[]
for index,ident in enumerate(ids,1):
    n=read_spice(a.spice_dir/(ident+'.sp'));s=analyze(n)
    env=SchemdrawEnv(require_mos_bodies=True)
    initial=env.route(n,prepare_mos_bodies(n,place(n,s)))
    if not env.verify(n,initial).exact: raise RuntimeError(f'{ident}: initial layout fails verifier')
    one=run_l1(n,initial,s,env,RuleL1Agent(per_problem=3),
               L1Config(max_iters=2,max_candidates=3),recommend_fn=recommend)
    two=run(n,one.layout,s,env,RuleCritic(),RuleRefiner(),
            LoopConfig(max_rounds=2,max_candidates=2,max_critiques=3))
    if not env.verify(n,one.layout).exact or not env.verify(n,two.layout).exact:
        raise RuntimeError(f'{ident}: L1 or L2 layout fails verifier')
    if not two.accepted: raise RuntimeError(f'{ident}: no L2 edit accepted; omit from pilot')
    images=[('L1',one.layout),('L2',two.layout)]
    secrets.SystemRandom().shuffle(images)
    case=f'case-{index:02d}'
    for suffix,(stage,layout) in zip(('A','B'),images):
        env.render(n,layout,out/f'{case}-{suffix}.png')
    answers.append({'case':case,'source_id':ident,'A':images[0][0],'B':images[1][0],
                    'l2_score_before':two.start_score,'l2_score_after':two.score,
                    'l2_edits':len(two.accepted)})
with (out/'ratings.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['case','rater','preferred_A_B_tie','readability_notes'])
    for x in answers:w.writerow([x['case'],'','',''])
(out/'README.md').write_text('''# Blind image pilot\n\nFor each case, compare image A with image B. In `ratings.csv`, enter A, B, or\ntie and a brief reason. Assess clarity and circuit-style presentation. The\nimages are an internal pilot, not a held-out statistical study. Do not infer\nelectrical correctness from appearance.\n''',encoding='utf-8')
key.write_text(json.dumps({'pilot':'proto20, not held-out','cases':answers},indent=2)+'\n',encoding='utf-8')
print(f'Created {len(answers)} blinded pairs in {out}. Keep the answer key private: {key}')
