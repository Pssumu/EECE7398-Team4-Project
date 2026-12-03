"""Run one SPICE file and select a dual-verified Schemdraw SVG, if any."""
import argparse
import json
import shutil
from pathlib import Path
import sys
import time
import tempfile
import subprocess
from jsonschema.exceptions import ValidationError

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
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--optimize',action='store_true',help='One bounded rule-based L1/L2 round')
    mode.add_argument('--model',action='store_true',help='Use Claude model agents for L1 and L2')
    p.add_argument('--model-offline',action='store_true',help='Only replay cached Claude responses (requires --model)')
    p.add_argument('--model-name',default=None,help='Claude model identifier (requires --model)')
    p.add_argument('--recover-congestion',action='store_true',
                   help='Opt in to wider placement and net-label fallback after normal delivery fails')
    p.add_argument('--recovery-max-crossings',type=int,default=20,
                   help='Maximum crossings in experimental fallback (default: 20)')
    a=p.parse_args(argv)
    if (a.model_offline or a.model_name) and not a.model:
        p.error('--model-offline and --model-name require --model')
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        p.error('--out must be empty')
    if a.recovery_max_crossings<0: p.error('--recovery-max-crossings must be nonnegative')
    start=time.monotonic()
    options={}
    if a.optimize:
        options.update(l1_agent=RuleL1Agent(per_problem=1),l1_cfg=L1Config(max_iters=1,max_candidates=1),
                       l2=(RuleCritic(),RuleRefiner()),l2_cfg=LoopConfig(max_rounds=1,max_candidates=1,max_critiques=1))
    model_tmp=None
    llm=None
    try:
        env=SchemdrawEnv(formal_svg=True)
        if a.model:
            from agents.critic.vision_critic import VisionCritic
            from agents.l1.model_agent import ModelL1Agent
            from agents.llm.claude_cli import ClaudeCLI
            from agents.refiner.llm_refiner import LLMRefiner

            model_tmp=tempfile.TemporaryDirectory(prefix='schematic-model-')
            png=Path(model_tmp.name)/'current.png'
            render=lambda n, layout: env.render(n, layout, str(png))
            llm=ClaudeCLI(**({'model':a.model_name} if a.model_name else {}), offline=a.model_offline)
            options.update(l1_agent=ModelL1Agent(render=render,llm=llm),
                           l1_cfg=L1Config(max_iters=1,max_candidates=1),
                           l2=(VisionCritic(render=render,llm=llm),LLMRefiner(llm=llm)),
                           l2_cfg=LoopConfig(max_rounds=1,max_candidates=1,max_critiques=1),
                           l1_log=str(Path(model_tmp.name)/'l1.jsonl'),
                           l2_log=str(Path(model_tmp.name)/'l2.jsonl'))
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
        if a.model:
            l1,l2=result.pipeline.l1,result.pipeline.l2
            for log_name in ('l1.jsonl','l2.jsonl'):
                shutil.copyfile(Path(model_tmp.name)/log_name,a.out/log_name)
            manifest['model_run']={'l1_attempts':l1.attempts,'l1_accepted':len(l1.accepted),
                                   'l1_stop':l1.stop,'l2_attempts':l2.attempts,
                                   'l2_accepted':len(l2.accepted),'l2_stop':l2.stop,
                                   'calls':dict(llm.stats),'logs':['l1.jsonl','l2.jsonl']}
        if recovery is not None:
            manifest['congestion_recovery']=recovery
    except (OSError,ValueError,RuntimeError,ValidationError,subprocess.TimeoutExpired) as exc:
        a.out.mkdir(parents=True,exist_ok=True)
        manifest={'delivered_from':'none','drawing':None,'ir_status':'unverifiable',
                  'svg_status':'unverifiable','attempts':[],'failure':str(exc)}
        if a.model:
            manifest['model_run']={'calls':dict(llm.stats) if llm else {}}
    finally:
        if model_tmp is not None:
            model_tmp.cleanup()
    manifest.update(source=a.spice.name,optimized=a.optimize or a.model,
                    optimization_mode='model' if a.model else ('rule' if a.optimize else 'none'),
                    elapsed_seconds=round(time.monotonic()-start,3))
    (a.out/'delivery.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f"{a.spice.name}: delivered_from={manifest['delivered_from']}")
    return 0 if manifest['delivered_from']!='none' else 1


if __name__=='__main__':
    raise SystemExit(main())
