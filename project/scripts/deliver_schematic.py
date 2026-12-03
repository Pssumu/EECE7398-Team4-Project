"""Run one SPICE file and select a dual-verified Schemdraw SVG, if any."""
import argparse
import json
from pathlib import Path
import sys
import time

PROJECT=Path(__file__).resolve().parents[1]
REPO=PROJECT.parent
sys.path.insert(0,str(PROJECT))
sys.path.insert(1,str(REPO/'members/Yeyaohui11/routing-schemdraw'))

from acceptance.delivery import deliver_verified
from agents.l1.loop import L1Config
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from agents.pipeline import run_from_spice
from circuitviz.alessio import SchemdrawEnv


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spice',type=Path)
    p.add_argument('--out',type=Path,required=True,help='New or empty output directory')
    p.add_argument('--optimize',action='store_true',help='One bounded rule-based L1/L2 round')
    a=p.parse_args(argv)
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        p.error('--out must be empty')
    start=time.monotonic()
    options={}
    if a.optimize:
        options.update(l1_agent=RuleL1Agent(per_problem=1),l1_cfg=L1Config(max_iters=1,max_candidates=1),
                       l2=(RuleCritic(),RuleRefiner()),l2_cfg=LoopConfig(max_rounds=1,max_candidates=1,max_critiques=1))
    try:
        env=SchemdrawEnv(formal_svg=True)
        result=run_from_spice(a.spice,env,**options)
        candidates=[('final',result.pipeline.layout)]
        # Only expose L1 as last_ok if the existing pipeline actually accepted
        # it against its starting point; a rejected stage is not last_ok.
        checks=result.pipeline.verification or {}
        l1_accepted=(result.pipeline.l1 is not None and 'l1' in checks and 'placed' in checks
                     and result.pipeline.fallback.passes(checks['l1'],checks['placed']))
        if l1_accepted and result.pipeline.l1.layout != result.pipeline.layout:
            candidates.append(('last_ok',result.pipeline.l1.layout))
        if result.pipeline.placed not in [layout for _,layout in candidates]:
            candidates.append(('baseline',result.pipeline.placed))
        manifest=deliver_verified(result.truth,result.netlist,candidates,env,a.out)
    except (OSError,ValueError,RuntimeError) as exc:
        a.out.mkdir(parents=True,exist_ok=True)
        manifest={'delivered_from':'none','drawing':None,'ir_status':'unverifiable',
                  'svg_status':'unverifiable','attempts':[],'failure':str(exc)}
    manifest.update(source=a.spice.name,optimized=a.optimize,elapsed_seconds=round(time.monotonic()-start,3))
    (a.out/'delivery.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f"{a.spice.name}: delivered_from={manifest['delivered_from']}")
    return 0 if manifest['delivered_from']!='none' else 1


if __name__=='__main__':
    raise SystemExit(main())
