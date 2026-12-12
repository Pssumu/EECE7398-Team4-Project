"""Run one SPICE file and select a dual-verified Schemdraw SVG, if any."""
import argparse
import copy
import json
import shutil
from pathlib import Path
import sys
import time
import tempfile
import subprocess
from jsonschema.exceptions import ValidationError

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT))

from acceptance.delivery import deliver_verified
from agents.l1.loop import L1Config
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from agents.pipeline import run_from_spice
from agents.formal_support import DeliveryJudge, RetryingModel, formal_report, model_image
from agents.ye_render import SchemdrawEnv  # Yaohui's SchemdrawEnv + the I-01 port-text fix


SHARED_OPTIONS = ('l2_judge',)   # its comparison budget is per delivery, not per attempt


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spice',type=Path)
    p.add_argument('--out',type=Path,required=True,help='New or empty output directory')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--optimize',action='store_true',help='Use rule-based L1 and L2 agents')
    mode.add_argument('--model',action='store_true',help='Use Claude L1 and L2 (the default)')
    mode.add_argument('--no-optimize',action='store_true',help='Skip L1 and L2')
    p.add_argument('--model-offline',action='store_true',help='Only replay cached Claude responses')
    p.add_argument('--model-name',default=None,help='Claude model identifier')
    p.add_argument('--model-attempts',type=int,default=3,help='Model request attempts before baseline fallback')
    p.add_argument('--model-timeout',type=int,default=45,help='Timeout in seconds per live model request')
    p.add_argument('--l1-iters',type=int,default=3,help='Maximum L1 iterations')
    p.add_argument('--l2-rounds',type=int,default=2,help='Maximum L2 rounds')
    p.add_argument('--no-l2',action='store_true',
                   help='Run L1 only and deliver its output (the L1 baseline of the learned-rule loop, docs/L2_AUTO_RULES.md)')
    p.add_argument('--judge',action='store_true',
                   help='Model mode only: the pairwise vision judge breaks L2 ties (no rubric gain, nothing lost)')
    p.add_argument('--judge-max',type=int,default=10,
                   help='Most judge comparisons per circuit, two model calls each (1-10, default 10)')
    p.add_argument('--judge-keep',type=Path,default=None,
                   help='Save the judge\'s pictures (NN_a.png candidate, NN_b.png current) and verdicts here')
    p.add_argument('--recover-congestion',action='store_true',
                   help='Opt in to wider placement and net-label fallback after normal delivery fails')
    p.add_argument('--local-ground',action=argparse.BooleanOptionalAction,default=True,
                   help='Draw textbook ground symbols (unnamed when the netlist has one ground net) in place '
                        'of the ground rail where they fit; keep the rail if checks fail (default: on)')
    p.add_argument('--short-rails',action=argparse.BooleanOptionalAction,default=True,
                   help='Cut each rail to its contacts (kept full width if the short one fails acceptance)')
    p.add_argument('--compact',action=argparse.BooleanOptionalAction,default=True,
                   help='Place with smaller gaps first (agents/place/initial.COMPACT) and keep it if ordinary '
                        'delivery passes; else place with the normal gaps (default: on)')
    p.add_argument('--local-supply',action='store_true',
                   help='Try clear, named local supply symbols; retain the rail if checks fail')
    p.add_argument('--recovery-max-crossings',type=int,default=20,
                   help='Maximum crossings in experimental fallback (default: 20)')
    a=p.parse_args(argv)
    a.spice,a.out=a.spice.resolve(),a.out.resolve()   # ISSUES_CN I-06: relative paths work from any directory
    use_model=not (a.optimize or a.no_optimize)
    if (a.model_offline or a.model_name) and not use_model:
        p.error('--model-offline and --model-name require model mode')
    if (a.judge or a.judge_keep) and not use_model:
        p.error('--judge requires model mode')
    if a.no_l2 and (a.no_optimize or a.judge):
        p.error('--no-l2 needs --optimize or --model, without --judge')
    if a.judge_keep and not a.judge:
        p.error('--judge-keep requires --judge')
    if a.judge_max>10:
        p.error('--judge-max is at most 10 (20 model requests per circuit, decision D4)')
    if a.judge_keep:
        keep,out=a.judge_keep.resolve(),a.out.resolve()
        if keep==out or out in keep.parents or keep in out.parents:
            p.error('--judge-keep must not overlap --out (the delivery directory must stay empty)')
    if min(a.model_attempts,a.model_timeout,a.l1_iters,a.l2_rounds,a.judge_max)<1:
        p.error('--model-attempts, --model-timeout, --l1-iters, --l2-rounds and --judge-max must be positive')
    if a.out.exists() and (not a.out.is_dir() or any(a.out.iterdir())):
        p.error('--out must be empty')
    if a.recovery_max_crossings<0: p.error('--recovery-max-crossings must be nonnegative')
    start=time.monotonic()
    options={}
    if a.optimize:
        options.update(l1_agent=RuleL1Agent(per_problem=1),l2=(RuleCritic(),RuleRefiner()))
    if not a.no_optimize:
        options.update(l1_cfg=L1Config(max_iters=a.l1_iters,patience=2,max_candidates=3),
                       l2_cfg=LoopConfig(max_rounds=a.l2_rounds,max_candidates=3,max_critiques=3))
    run_tmp=tempfile.TemporaryDirectory(prefix='schematic-run-')
    work=Path(run_tmp.name)
    llm=None
    retry=None
    judge=None
    result=None
    shared=[]                                # objects every placement attempt uses as they are
    try:
        env=SchemdrawEnv(formal_svg=True)
        if use_model:
            from agents.critic.vision_critic import VisionCritic
            from agents.l1.model_agent import ModelL1Agent
            from agents.llm.claude_cli import ClaudeCLI
            from agents.refiner.llm_refiner import LLMRefiner

            render=lambda n, layout: model_image(env,n,layout,work)
            llm=ClaudeCLI(**({'model':a.model_name} if a.model_name else {}), offline=a.model_offline,
                          timeout_s=a.model_timeout)
            retry=RetryingModel(llm,attempts=a.model_attempts)
            shared+=[llm,retry]
            options.update(l1_agent=ModelL1Agent(render=render,llm=retry),
                           l2=(VisionCritic(render=render,llm=retry),LLMRefiner(llm=retry)),
                           fallback_on_model_error=True)
            if a.judge:
                from agents.judge.pairwise import PairwiseJudge
                # each picture under its own name in the run folder (not current.png)
                def draw(n, layout, path):
                    png=model_image(env,n,layout,work,Path(path).stem)
                    if a.judge_keep:
                        a.judge_keep.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(png,a.judge_keep/f'{judge.comparisons:02d}_{Path(path).stem}.png')
                    return png
                # no retries for the judge: at most two requests per comparison (decision D4)
                judge=DeliveryJudge(PairwiseJudge(llm=RetryingModel(llm,attempts=1),render=draw),
                                    max_comparisons=a.judge_max)
                options.update(l2_judge=judge)
        if not a.no_optimize:
            options.update(l1_log=str(work/'l1.jsonl'),l2_log=str(work/'l2.jsonl'))
        if a.no_l2:
            options.pop('l2',None); options.pop('l2_judge',None)
        def ordinary_candidates(result):
            candidates=[('baseline' if result.pipeline.agent_failure else 'final',result.pipeline.layout)]
            # Only expose L1 as last_ok if the existing pipeline actually accepted
            # it against its starting point; a rejected stage is not last_ok.
            checks=result.pipeline.verification or {}
            l1_accepted=(result.pipeline.l1 is not None and 'l1' in checks and 'placed' in checks
                         and result.pipeline.fallback.passes(checks['l1'],checks['placed']))
            if l1_accepted and result.pipeline.l1.layout != result.pipeline.layout:
                stage_report=formal_report(env,result.truth,result.netlist,result.pipeline.l1.layout)
                l1_accepted=(stage_report['ir_status']==stage_report['svg_status']=='pass')
            if not result.pipeline.agent_failure and l1_accepted and result.pipeline.l1.layout != result.pipeline.layout:
                candidates.append(('last_ok',result.pipeline.l1.layout))
            if result.pipeline.placed not in [layout for _,layout in candidates]:
                candidates.append(('baseline',result.pipeline.placed))
            return candidates

        def attempt(root):
            # fresh agents for each attempt: they keep state (tried critiques, history), and the
            # fallback run must be the run that would have happened without the compact try
            # (the model client and its retry log are shared: one request history per delivery)
            opts={k:(v if k in SHARED_OPTIONS else copy.deepcopy(v,{id(o):o for o in shared})) for k,v in options.items()}
            if 'l1_log' in opts:
                opts.update(l1_log=str(root/'l1.jsonl'),l2_log=str(root/'l2.jsonl'))
            r=run_from_spice(a.spice,env,trace_dir=root/'stages',strict_intermediate=True,**opts)
            return r,ordinary_candidates(r)
        spacing_used='normal'
        result=None
        if a.compact:
            # Compact placement first; kept only if it passes ordinary delivery, else the normal
            # spacing runs (and label recovery after it), so delivery never gets worse.
            from agents.place.initial import COMPACT, spacing
            (work/'compact').mkdir()
            with spacing(**COMPACT):
                result,candidates=attempt(work/'compact')
            with tempfile.TemporaryDirectory(prefix='compact-delivery-') as td:
                got=deliver_verified(result.truth,result.netlist,candidates,env,Path(td)/'check')['delivered_from']
            # an unoptimised compact baseline must not replace an optimised normal-spacing drawing
            ok=got in ('final','last_ok') or (got=='baseline' and bool(a.no_optimize))
            # a model failure would fail again (and spend the calls again): keep this attempt, unless
            # it delivers nothing (the failure can be the compact layout's own, e.g. a render error)
            ok=ok or (bool(result.pipeline.agent_failure) and got!='none')
            if ok:
                spacing_used='compact'
                for name in ('stages','l1.jsonl','l2.jsonl'):
                    if (work/'compact'/name).exists():
                        (work/'compact'/name).rename(work/name)
            else:
                spacing_used='normal (compact failed ordinary delivery)'
                result=None
        if result is None:
            result,candidates=attempt(work)
        states={}
        for stage in ('structure','placement','baseline','l1','l2','final'):
            present=(work/'stages'/f'{stage}.json').exists()
            states[stage]={'status':'completed' if present else
                           ('failed' if result.pipeline.failed_stage==stage.upper() else
                            'blocked' if result.pipeline.blocked_stage==stage.upper() else 'skipped'),
                           'file':f'{stage}.json' if present else None}
        (work/'stages'/'index.json').write_text(json.dumps(states,indent=2)+'\n',encoding='utf-8')
        recovery=None
        if a.recover_congestion:
            # Only change placement / add net labels after the ordinary final,
            # last_ok and baseline candidates have all failed dual acceptance.
            with tempfile.TemporaryDirectory(prefix='normal-delivery-') as td:
                ordinary=deliver_verified(result.truth,result.netlist,candidates,env,Path(td)/'check')
            if ordinary['delivered_from']=='none':
                from circuitviz.congestion_recovery import RecoveryUnavailable, recover_congestion
                # recover from the most finished layout first, so the L1 and L2 edits are kept
                # (docs/L2_RULES_DISCUSSION_CN.md 10.9, D7): the final layout, then L1's, then the baseline
                bases=[]
                for origin,layout in (('final',result.pipeline.layout),
                                      ('last_ok',result.pipeline.l1.layout if result.pipeline.l1 else None),
                                      ('baseline',result.pipeline.placed)):
                    if layout is not None and all(layout!=other for _,other in bases):
                        bases.append((origin,layout))
                reasons={}
                for origin,layout in bases:
                    try:
                        recovered,recovery=recover_congestion(result.truth,result.netlist,layout,env,
                                                              structure=result.pipeline.structure,
                                                              max_crossings=a.recovery_max_crossings)
                    except RecoveryUnavailable as exc:
                        reasons[origin]=str(exc)
                        continue
                    candidates.append(('label_recovery',recovered))
                    recovery.update(status='candidate_verified',recovered_from=origin,
                                    unavailable_from=reasons)
                    break
                else:
                    recovery={'status':'unavailable','reason':'; '.join(f'{k}: {v}' for k,v in reasons.items()),
                              'unavailable_from':reasons}
            else:
                recovery={'status':'not_needed'}
        if a.local_ground or a.local_supply:
            from circuitviz.local_ground import GroundStyleEnv, local_ground_candidate
            from circuitviz.local_supply import local_supply_candidate
            styled_env=GroundStyleEnv(env)
            expanded=[]
            for origin, layout in candidates:
                variants=[]
                ground, ground_points=None, frozenset()
                if a.local_ground:
                    try:
                        ground, ground_points=local_ground_candidate(result.netlist,layout)
                    except (ValueError, RuntimeError):
                        pass
                # Prefer both styles; if combined acceptance fails, try each
                # independently before falling back to the original layout.
                if a.local_supply:
                    for base, gp in ([(ground,ground_points)] if ground is not None else []) + [(layout,frozenset())]:
                        try:
                            styled, supply_points=local_supply_candidate(result.netlist,base,gp)
                        except (ValueError, RuntimeError):
                            styled, supply_points=None, frozenset()
                        if styled is not None:
                            variants.append((styled,gp,supply_points))
                if ground is not None:
                    variants.append((ground,ground_points,frozenset()))
                for styled, gp, sp in variants:
                    styled_env.register(styled,gp,sp)
                    expanded.append((origin,styled))
                expanded.append((origin,layout))
            candidates=expanded
            env=styled_env
        if a.short_rails:
            # each rail only as long as its contacts need, tried before the full-width rail
            from circuitviz.rail_trim import trim_rails
            trimmed=[]
            for origin, layout in candidates:
                short=trim_rails(result.netlist,layout)
                if short is not layout:
                    trimmed.append((origin,short))
                trimmed.append((origin,layout))
            candidates=trimmed
        manifest=deliver_verified(result.truth,result.netlist,candidates,env,a.out)
        if a.local_ground or a.local_supply:
            if manifest.get('drawing'):
                from agents.ir import Layout, load_json
                delivered=load_json(Layout,a.out/'layout.json')
                ground_points=styled_env.points_for(delivered)
                supply_points=styled_env.supply_points_for(delivered)
            else:
                ground_points=supply_points=frozenset()
            if a.local_ground:
                manifest['local_ground']={'requested':True,'applied':bool(ground_points),
                                          'symbols':len(ground_points)}
            if a.local_supply:
                manifest['local_supply']={'requested':True,'applied':bool(supply_points),
                                          'symbols':len(supply_points)}
        manifest['spacing']=spacing_used
        manifest['pipeline']={'blocked_stage':result.pipeline.blocked_stage,
                              'notes':list(result.pipeline.fallback.log)}
        if use_model:
            l1,l2=result.pipeline.l1,result.pipeline.l2
            manifest['model_run']={'l1_attempts':l1.attempts if l1 else None,
                                   'l1_accepted':len(l1.accepted) if l1 else None,
                                   'l1_stop':l1.stop if l1 else None,
                                   'l2_attempts':l2.attempts if l2 else None,
                                   'l2_accepted':len(l2.accepted) if l2 else None,
                                   'l2_stop':l2.stop if l2 else None,
                                   'calls':dict(llm.stats),'request_failures':retry.failures,
                                   'judge':judge.stats() if judge else None,
                                   'judge_verdicts':judge.verdicts if judge else None,
                                   'failed_stage':result.pipeline.failed_stage,
                                   'blocked_stage':result.pipeline.blocked_stage,
                                   'fallback_reason':result.pipeline.agent_failure}
        if recovery is not None:
            manifest['congestion_recovery']=recovery
    except (OSError,ValueError,RuntimeError,ValidationError,subprocess.TimeoutExpired) as exc:
        a.out.mkdir(parents=True,exist_ok=True)
        manifest={'delivered_from':'none','drawing':None,'ir_status':'unverifiable',
                  'svg_status':'unverifiable','attempts':[],'failure':str(exc)}
        if use_model:
            manifest['model_run']={'calls':dict(llm.stats) if llm else {}}
    finally:
        if (work/'stages').exists():
            a.out.mkdir(parents=True,exist_ok=True)
            shutil.copytree(work/'stages',a.out/'stages')
        for log_name in ('l1.jsonl','l2.jsonl'):
            if (work/log_name).exists():
                a.out.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(work/log_name,a.out/log_name)
        run_tmp.cleanup()
    selected=manifest.get('delivered_from')
    chosen=(result.pipeline.l1.layout if result and selected=='last_ok' and result.pipeline.l1
            else result.pipeline.layout if result and selected=='final' else None)
    improved=bool(result and chosen is not None and chosen != result.pipeline.placed)
    manifest.update(source=a.spice.name,optimized=improved,optimization_attempted=not a.no_optimize,
                    optimization_mode='model' if use_model else ('rule' if a.optimize else 'none'),
                    elapsed_seconds=round(time.monotonic()-start,3))
    (a.out/'delivery.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(f"{a.spice.name}: delivered_from={manifest['delivered_from']}")
    return 0 if manifest['delivered_from']!='none' else 1


if __name__=='__main__':
    raise SystemExit(main())
