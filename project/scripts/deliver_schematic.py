"""Run one SPICE file and select a dual-verified Schemdraw SVG, if any."""
import argparse
import json
from pathlib import Path
import sys
import time
import tempfile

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
    p.add_argument('--recover-congestion',action='store_true',
                   help='Opt in to wider placement and net-label fallback after normal delivery fails')
    p.add_argument('--recovery-max-crossings',type=int,default=20,
                   help='Maximum crossings in experimental fallback (default: 20)')
    a=p.parse_args(argv)
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        p.error('--out must be empty')
    if a.recovery_max_crossings<0: p.error('--recovery-max-crossings must be nonnegative')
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
        recovery=None
        if a.recover_congestion:
            # Only change placement / add net labels after the ordinary final,
            # last_ok and baseline candidates have all failed dual acceptance.
            with tempfile.TemporaryDirectory(prefix='normal-delivery-') as td:
                ordinary=deliver_verified(result.truth,result.netlist,candidates,env,Path(td)/'check')
            if ordinary['delivered_from']=='none':
                from circuitviz.congestion_recovery import RecoveryUnavailable, recover_congestion
                try:
                    recovered,recovery=recover_congestion(result.truth,result.netlist,result.pipeline.placed,env,
                                                          structure=result.pipeline.structure,
                                                          max_crossings=a.recovery_max_crossings)
                    candidates.append(('label_recovery',recovered))
                    recovery['status']='candidate_verified'
                except RecoveryUnavailable as exc:
                    recovery={'status':'unavailable','reason':str(exc)}
            else:
                recovery={'status':'not_needed'}
        manifest=deliver_verified(result.truth,result.netlist,candidates,env,a.out)
        if recovery is not None:
            manifest['congestion_recovery']=recovery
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
