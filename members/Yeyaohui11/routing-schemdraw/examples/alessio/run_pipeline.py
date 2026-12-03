"""Run Alessio's pipeline using the adapter (no external model calls)."""
import argparse
from pathlib import Path
from agents.examples import five_t_ota
from agents.l1.loop import L1Config
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from agents.pipeline import run_pipeline
from agents.spice import read_spice
from circuitviz.alessio import SchemdrawEnv
from circuitviz.recommend import recommend

p = argparse.ArgumentParser()
p.add_argument('--spice', type=Path, help='Use a SPICE file instead of the 5T OTA')
p.add_argument('--out', type=Path, default=Path('result/alessio_pipeline.svg'))
p.add_argument('--l1-iterations', type=int, default=1)
args = p.parse_args()
if args.l1_iterations < 0:
    p.error('--l1-iterations must be non-negative')
n = read_spice(args.spice) if args.spice else five_t_ota()[0]
args.out.parent.mkdir(parents=True, exist_ok=True)
env = SchemdrawEnv()
r = run_pipeline(n, env, l1_agent=RuleL1Agent(per_problem=3),
                 l2=(RuleCritic(), RuleRefiner()),
                 l1_cfg=L1Config(max_iters=args.l1_iterations, max_candidates=3),
                 l2_cfg=LoopConfig(max_rounds=1, max_candidates=1, max_critiques=1),
                 picture=str(args.out), l1_recommend=recommend)
v = env.verify(n, r.layout)
print(f'Wrote: {r.picture}')
print(f'Layout verify: ok={v.ok} shorts={v.shorts} exact={v.exact}')
print('Metrics:', env.metrics(n, r.layout))
