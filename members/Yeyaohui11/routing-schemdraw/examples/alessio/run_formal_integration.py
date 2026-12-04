"""Run a real circuit through the shared 0.2 truth and Schemdraw SVG acceptance.

Run with project/ and this prototype on PYTHONPATH; --out must be a directory
you can write. --optimize adds a bounded code-only L1/L2 smoke run.
"""
import argparse
import json
from pathlib import Path

from agents.ir import save_json
from agents.l1.loop import L1Config
from agents.l1.rule_agent import RuleL1Agent
from agents.loop.loop import LoopConfig
from agents.loop.rule_agents import RuleCritic, RuleRefiner
from agents.pipeline import run_from_spice
from circuitviz.alessio import SchemdrawEnv

repo = Path(__file__).resolve().parents[5]
parser = argparse.ArgumentParser()
parser.add_argument('--spice', type=Path, default=repo/'project/tests/data/netlist_ir/samples/ag-1605.spi')
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('--optimize', action='store_true', help='Run one bounded rule-based L1/L2 round')
args = parser.parse_args()
if args.out.exists() and any(args.out.iterdir()):
    parser.error('--out must be an empty directory to avoid overwriting previous results')
args.out.mkdir(parents=True, exist_ok=True)
options = {}
if args.optimize:
    options.update(l1_agent=RuleL1Agent(per_problem=1), l1_cfg=L1Config(max_iters=1,max_candidates=1),
                   l2=(RuleCritic(),RuleRefiner()), l2_cfg=LoopConfig(max_rounds=1,max_candidates=1,max_critiques=1))
try:
    result = run_from_spice(args.spice, SchemdrawEnv(formal_svg=True),
                            picture=str(args.out/'drawing.svg'), **options)
except (ValueError, RuntimeError) as exc:
    # Do not leave a prior image where it could be mistaken for this run.
    (args.out/'drawing.svg').unlink(missing_ok=True)
    (args.out/'failure.json').write_text(json.dumps({'source':args.spice.name,
        'status':'failed_before_final_acceptance','error':str(exc)},indent=2)+'\n',encoding='utf-8')
    raise SystemExit(f'Run failed before final acceptance: {exc}') from exc
(args.out/'truth.json').write_text(json.dumps(result.truth, indent=2)+'\n', encoding='utf-8')
save_json(result.netlist,args.out/'netlist.json')
save_json(result.exported,args.out/'layout.json')
(args.out/'acceptance.json').write_text(json.dumps(result.acceptance, indent=2)+'\n',encoding='utf-8')
stats={'source':args.spice.name,'optimized':args.optimize,'overlaps_merged':result.overlaps_merged,
       'l1_edits':len(result.pipeline.l1.accepted) if result.pipeline.l1 else None,
       'l2_edits':len(result.pipeline.l2.accepted) if result.pipeline.l2 else None}
(args.out/'run.json').write_text(json.dumps(stats,indent=2)+'\n',encoding='utf-8')
print(result.acceptance['summary'])
print('Artifacts:',args.out)
if (result.acceptance['ir_status'],result.acceptance['svg_status']) != ('pass','pass'):
    raise SystemExit(1)
