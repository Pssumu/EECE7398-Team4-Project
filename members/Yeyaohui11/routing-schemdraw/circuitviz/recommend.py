"""L1 recommendations generated from the exact same findings as Env.metrics.

Use explicitly as pipeline's l1_recommend until the team agrees on metric
semantics. Structural heuristics remain Alessio's implementation.
"""
from agents.loop.interfaces import Critique
from agents.loop.evaluate import heuristics
from agents.rubric.structural import sym_matched
from circuitviz.quality import measure
from circuitviz.metric_config import ISSUE_CONFIG

WEIGHTS = {kind: weight for kind, weight in ISSUE_CONFIG.values()}


def recommend(n, layout, structure=None):
    from agents.l1.loop import HARD_WEIGHT
    if any(HARD_WEIGHT.get(metric) != weight for metric, (_, weight) in ISSUE_CONFIG.items()):
        raise ValueError('L1 gate weights differ from proposed issue configuration')
    _, findings=measure(n,layout,include_findings=True)
    grouped={}
    for f in findings:
        key=(f['kind'],tuple(f['targets']))
        grouped.setdefault(key,[]).append(f['where'])
    out=[]
    for (kind, targets), locations in grouped.items():
        summary='; '.join(str(x) for x in locations[:4])
        if len(locations)>4: summary+=f'; and {len(locations)-4} more'
        out.append(Critique('L1.'+kind,list(targets),f'{kind} at {summary}',WEIGHTS[kind]*len(locations)))
    _,hints=heuristics(n,layout,structure)
    return sorted(out+hints,key=lambda c:(-c.severity,c.rule,c.targets))


def symmetry_score(n,layout,structure=None):
    """Use the same SYM check as the team's gate; None means no items."""
    return sym_matched(n,layout,structure).score
