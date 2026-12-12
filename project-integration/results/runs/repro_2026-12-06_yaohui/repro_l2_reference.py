"""Reproduce Yaohui's L2 reference-style numbers (docs/L2_REFERENCE_STYLE.md): pick='first' vs pick='best'
on tests/data/netlist_ir/l2_reference_style.sp with the rule refiner and the formal Schemdraw env.
Usage: python repro_l2_reference.py <project-integration code root> <out.json>"""
import json, sys, warnings
from pathlib import Path
CODE = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(CODE))
from agents.formal_support import StrictFormalEnv, formal_report
from agents.loop.interfaces import Critique
from agents.loop.loop import LoopConfig, run
from agents.loop.rule_agents import RuleRefiner
from agents.place import place
from agents.rubric.structure_lite import analyze
from circuitviz.alessio import SchemdrawEnv
from netlist_ir import parse_file
from netlist_ir.adapter import to_netlist

truth = parse_file(CODE / 'tests/data/netlist_ir/l2_reference_style.sp')
n = to_netlist(truth); s = analyze(n)
raw = SchemdrawEnv(formal_svg=True); env = StrictFormalEnv(raw, truth)
initial = env.route(n, place(n, s))
class BranchCritic:
    def critique(self, n, layout, s): return [Critique('R6', ['M3', 'I1'], 'series branch')]
out = {}
for pick in ('first', 'best'):
    r = run(n, initial, s, env, BranchCritic(), RuleRefiner(), LoopConfig(max_rounds=1, max_candidates=3, pick=pick))
    with warnings.catch_warnings(record=True):
        rep = formal_report(raw, truth, n, r.layout)
        raw.render(n, r.layout, str(Path(sys.argv[2]).with_name(f'l2ref_{pick}.svg')))
    out[pick] = {'accepted_edits': len(r.accepted), 'score': round(r.score, 4),
                 **{k: r.metrics.get(k) for k in ('wire_length', 'crossings', 'bends', 'area')},
                 'ir_status': rep['ir_status'], 'svg_status': rep['svg_status'],
                 'ir_net_match': rep['metrics']['ir'].get('net_match_rate'),
                 'svg_net_match': rep['metrics'].get('svg', {}).get('net_match_rate'),
                 'summary': rep['summary'],
                 'warnings': sorted(f"{d['layer']}:{d['kind']}:{','.join(d.get('wires', []))}" for d in rep['diffs'] if d.get('severity') == 'warning')}
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
