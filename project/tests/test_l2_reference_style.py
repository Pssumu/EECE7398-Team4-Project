"""A reference-inspired branch chooses a compact, dual-verified L2 candidate."""
import sys
from pathlib import Path

import pytest

pytest.importorskip('schemdraw')
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT.parent/'members/Yeyaohui11/routing-schemdraw'))

from agents.formal_support import StrictFormalEnv, formal_report
from agents.loop.interfaces import Critique
from agents.loop.loop import LoopConfig, run
from agents.loop.rule_agents import RuleRefiner
from agents.place import place
from agents.rubric.structure_lite import analyze
from circuitviz.alessio import SchemdrawEnv
from netlist_ir import parse_file
from netlist_ir.adapter import to_netlist


def test_best_branch_alignment_shortens_wiring_and_preserves_actual_svg():
    truth=parse_file(ROOT/'tests/data/netlist_ir/l2_reference_style.sp')
    n=to_netlist(truth)
    structure=analyze(n)
    raw=SchemdrawEnv(formal_svg=True)
    env=StrictFormalEnv(raw,truth)
    initial=env.route(n,place(n,structure))
    class BranchCritic:
        def critique(self,n,layout,s):
            return [Critique('R6',['M3','I1'],'series branch')]
    args=(n,initial,structure,env,BranchCritic(),RuleRefiner())
    first=run(*args,LoopConfig(max_rounds=1,max_candidates=3,pick='first'))
    best=run(*args,LoopConfig(max_rounds=1,max_candidates=3,pick='best'))
    assert first.accepted and best.accepted
    assert best.score>first.score and best.metrics['wire_length']<first.metrics['wire_length']
    assert best.metrics['crossings']<=first.metrics['crossings']
    for result in (first,best):
        report=formal_report(raw,truth,n,result.layout)
        assert report['ir_status']==report['svg_status']=='pass'
        assert report['metrics']['ir']['net_match_rate']==1.0
