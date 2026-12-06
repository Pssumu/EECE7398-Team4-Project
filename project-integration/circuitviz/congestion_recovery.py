"""Opt-in, verifier-gated recovery for a congested initial layout.

This presentation edit widens placement and uses same-name net labels where
the existing router cannot draw safe wires. It never edits the input objects.
It requires the shared project's truth, Layout and SVG acceptance checks.
"""
from __future__ import annotations

from collections import defaultdict
import copy
from pathlib import Path
import tempfile

from acceptance.convert import verify_layout
from agents.export import merge_overlaps
from agents.ir import NetLabel, Wire
from agents.loop.mocks import _boxes, _contact, _cross, _through, visible_pins
from agents.rubric.structural import faults as structural_faults
from agents.rubric.structure_lite import analyze
from circuitviz.quality import metrics


class RecoveryUnavailable(ValueError):
    """Recovery could not establish a safe candidate within its limits."""


def _scale(layout, factor):
    out=copy.deepcopy(layout)
    out.wires=[]
    for p in out.placements: p.x*=factor; p.y*=factor
    for p in out.ports: p.x*=factor; p.y*=factor
    for r in out.rails: r.x_min*=factor; r.x_max*=factor; r.y*=factor
    out.produced_by='experimental_label_recovery'
    return out


def _label_seed(n, layout):
    """Create labelled pin attachments and safe one-grid stubs for ports."""
    out=copy.deepcopy(layout)
    out.wires=[]
    pins=visible_pins(n,out)
    marks=defaultdict(set)
    for net,items in pins.items():
        for _,_,point in items: marks[tuple(point)].add(net)
    for port in out.ports: marks[(port.x,port.y)].add(port.net)
    if any(len(nets)>1 for nets in marks.values()):
        raise RecoveryUnavailable('different-net pins or ports share an anchor')
    tags={(net,x,y) for net,items in pins.items() for _,_,(x,y) in items}
    boxes=_boxes(n,out)
    stubs=[]
    for port in out.ports:
        point=(port.x,port.y)
        if any(pos==point for _,_,pos in pins.get(port.net,[])):
            continue
        if any(r.net==port.net and r.y==point[1] and r.x_min<=point[0]<=r.x_max for r in out.rails):
            continue
        options=[]
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            end=(point[0]+dx,point[1]+dy)
            if marks[end]-{port.net}: continue
            if any(_through(point,end,box) for _,box in boxes): continue
            # Do not stop on a symbol outline or interior unless this is a
            # visible pin of the port's own net.
            if any(box[0]<=end[0]<=box[2] and box[1]<=end[1]<=box[3] for _,box in boxes) \
                    and not any(pos==end for _,_,pos in pins.get(port.net,[])):
                continue
            if any(net!=port.net and (_contact((point,end),(a,b)) or _cross((point,end),(a,b)))
                   for net,a,b in stubs): continue
            if any(r.net!=port.net and (_contact((point,end),((r.x_min,r.y),(r.x_max,r.y))) or
                                        _cross((point,end),((r.x_min,r.y),(r.x_max,r.y)))) for r in out.rails):
                continue
            options.append(end)
        if not options:
            raise RecoveryUnavailable(f'no safe one-grid stub for port {port.net!r} at {point}')
        end=options[0]
        out.wires.append(Wire(port.net,[point,end])); stubs.append((port.net,point,end))
        tags.add((port.net,*end)); marks[end].add(port.net)
    out.labels=[NetLabel(net,x,y) for net,x,y in sorted(tags)]
    return out


def recover_congestion(truth,n,layout,env, *, structure=None, scale=2, max_crossings=20, max_pins=160, max_nets=40):
    """Return (verified Layout, diagnostics), or raise RecoveryUnavailable.

    Use only as an opt-in fallback after ordinary candidates fail. User-supplied
    labels are not silently discarded. The 2x placement increases area; named
    nets can reduce line clutter but the result still needs human inspection.
    """
    if (type(scale) is not int or scale<1 or type(max_crossings) is not int or max_crossings<0
            or type(max_pins) is not int or max_pins<1 or type(max_nets) is not int or max_nets<1):
        raise ValueError('scale and size limits must be positive integers; max_crossings must be a nonnegative integer')
    if layout.labels:
        raise RecoveryUnavailable('existing net labels require manual review before recovery')
    scaled=_scale(layout,scale)
    structure=structure if structure is not None else analyze(n)
    before_faults=structural_faults(n,layout,structure)
    after_faults=structural_faults(n,scaled,structure)
    if any(after_faults[k]>before_faults[k] for k in before_faults):
        raise RecoveryUnavailable(f'scaling worsens structural constraints: {before_faults} -> {after_faults}')
    pins=visible_pins(n,scaled)
    nets=set(pins) | {p.net for p in scaled.ports} | {r.net for r in scaled.rails}
    if sum(len(v) for v in pins.values())>max_pins or len(scaled.ports)>max_pins or len(nets)>max_nets:
        raise RecoveryUnavailable('circuit exceeds the bounded recovery size')
    current=_label_seed(n,scaled)
    route=env.route(n,copy.deepcopy(scaled))
    original_metrics=metrics(n,current)
    hard=('net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes')
    if any(original_metrics[k]>0 for k in hard) or original_metrics['crossings']>max_crossings:
        raise RecoveryUnavailable('label-only candidate has a hard readability conflict')
    attempts=[]
    with tempfile.TemporaryDirectory(prefix='schematic-recovery-') as td:
        image=Path(td)/'candidate.svg'
        def check(candidate):
            rep=verify_layout(truth,candidate,n=n)
            if rep['ir_status']!='pass': return False
            try:
                env.render(n,candidate,str(image))
                rep=verify_layout(truth,candidate,svg=image.read_text(encoding='utf-8'),n=n)
            except (OSError,ValueError,RuntimeError):
                return False
            return rep['ir_status']=='pass' and rep['svg_status']=='pass'
        if not check(current):
            raise RecoveryUnavailable('label-only candidate did not pass both verification layers')
        for net in sorted({w.net for w in route.wires}):
            cand=copy.deepcopy(current)
            cand.wires=[w for w in cand.wires if w.net!=net]+[copy.deepcopy(w) for w in route.wires if w.net==net]
            cand.labels=[label for label in cand.labels if label.net!=net]
            cand,_=merge_overlaps(cand)
            if len(cand.labels)>=len(current.labels):
                continue
            cm=metrics(n,cand)
            if any(cm[k]>original_metrics[k] for k in hard) or cm['crossings']>max_crossings:
                attempts.append({'net':net,'status':'readability_rejected'})
                continue
            if check(cand):
                current=cand
                attempts.append({'net':net,'status':'wire_restored'})
            else:
                attempts.append({'net':net,'status':'verification_rejected'})
    return current, {'method':'label_recovery','scale':scale,'crossing_limit':max_crossings,
                     'labels':len(current.labels),'wires':len(current.wires),
                     'metrics':metrics(n,current),'structural_before':before_faults,
                     'structural_after':structural_faults(n,current,structure),'nets':attempts}
