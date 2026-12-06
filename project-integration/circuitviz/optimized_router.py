"""Conservative multi-order routing based on Alessio's `MockEnv.route`.

The branch-building loop is adapted from his implementation. Alternatives are
accepted only if verification has no new mismatches, every hard readability
metric is no worse, and the quality tuple improves. The original remains the
fallback. No placement, netlist, port, rail or label is edited.
"""
from __future__ import annotations
import copy
import hashlib
from itertools import combinations
from agents.ir import Wire
from agents.loop.mocks import MockEnv, _boxes, visible_pins
from circuitviz.quality import metrics

HARD=('net_contacts','through_symbols','device_overlaps','label_clashes','text_clashes','crossings')


def _signature(v):
    return {(m.kind,tuple(sorted(m.nets)),tuple(sorted(m.pins))) for m in v.mismatches}


def _rank(m,v):
    return (len(v.mismatches),v.shorts,
            sum(m[k] for k in ('net_contacts','through_symbols','device_overlaps','label_clashes')),
            m['crossings'],m['text_clashes'],m['bends'],m['wire_length'],m['area'])


class CandidateRouter(MockEnv):
    def _maze(self,a,b,net,boxes,routed,marks,grid):
        original=super()._maze(a,b,net,boxes,routed,marks,grid)
        hard,cross=self._path_parts(original,net,boxes,routed,marks)
        if not hard and not cross:
            return original
        # MockEnv has already run the maze search when neither L path was
        # obstacle-free. Searching the same grid again gives the same answer.
        # Only explore an alternative when its fast path returned a clean L
        # that still crosses another net.
        l_paths = [self._clean([a, corner, b]) for corner in ((b[0], a[1]), (a[0], b[1]))]
        if hard or original not in l_paths:
            return original
        alt=grid.search(net,a,[b])
        if not alt:return original
        def rank(path):
            hard,cross=self._path_parts(path,net,boxes,routed,marks)
            length=sum(abs(b[0]-a[0])+abs(b[1]-a[1]) for a,b in zip(path,path[1:]))
            return hard,cross,max(0,len(path)-2),length
        return min((original,alt),key=rank)

    def route_ordered(self,n,layout,mode):
        out=copy.deepcopy(layout);out.wires=[]
        boxes=_boxes(n,out);pins=visible_pins(n,out);routed=[]
        marks=[(net,pos) for net,ps in pins.items() for _,_,pos in ps]+[(x.net,(x.x,x.y)) for x in [*out.labels,*out.ports]]
        grid=self._grid(n,out,boxes,pins)
        def priority(net):
            ps=pins[net]
            points=[pos for _,_,pos in ps]+[(x.x,x.y) for x in [*out.labels,*out.ports] if x.net==net]
            span=(max(p[0] for p in points)-min(p[0] for p in points)+max(p[1] for p in points)-min(p[1] for p in points)) if points else 0
            return -len(points),-span,net
        if mode == 'complex': order=sorted(pins,key=priority)
        elif mode == 'few': order=sorted(pins,key=lambda net:(-priority(net)[0],priority(net)[1],net))
        elif mode == 'long': order=sorted(pins,key=lambda net:(priority(net)[1],priority(net)[0],net))
        elif mode.startswith('seed'):
            order=sorted(pins,key=lambda net: hashlib.sha256((mode+'|'+net).encode()).digest())
        else: order=sorted(pins,reverse=mode=='reverse')
        for net in order:
            named=[(x.x,x.y) for x in out.labels if x.net==net]+[(p.x,p.y) for p in out.ports if p.net==net]
            rails=[r for r in out.rails if r.net==net]
            points=sorted({p for _,_,p in pins[net]}|set(named))
            if len(points)+len(rails)<2:continue
            comp={p:(0 if p in named else i+1) for i,p in enumerate(points)};rail_comp=0
            edges=[(abs(a[0]-b[0])+abs(a[1]-b[1]),a,b) for a,b in combinations(points,2)]
            for r in rails:
                for p in points:
                    edges.append((abs(p[1]-r.y)+max(0,r.x_min-p[0],p[0]-r.x_max),p,r))
            for _,a,b in sorted(edges,key=lambda e:e[0]):
                ca=comp[a];cb=rail_comp if not isinstance(b,tuple) else comp[b]
                if ca==cb:continue
                if not isinstance(b,tuple):
                    path=self._rail_drop(a,b)
                    if self._path_cost(path,net,boxes,routed,marks)>0:
                        path=grid.search(net,a,[(x,b.y) for x in range(b.x_min,b.x_max+1)]) or path
                else:path=self._maze(a,b,net,boxes,routed,marks,grid)
                grid.add_path(net,path);out.wires.append(Wire(net,path))
                routed += [(net,s,t) for s,t in zip(path,path[1:]) if s!=t]
                for p,c in comp.items():
                    if c==cb:comp[p]=ca
                if cb==rail_comp:rail_comp=ca
        return out


def route_best(n,layout,backend=None,diagnostics=None):
    backend=backend or MockEnv()
    original=backend.route(n,layout);base_v=backend.verify(n,original);base_m=metrics(n,original)
    best,best_v,best_m=original,base_v,base_m
    if diagnostics is not None:
        diagnostics.update({'selected':'baseline','candidates':[], 'baseline_exact':base_v.exact})
    if not any(base_m[k] for k in HARD) and base_v.exact:
        return best
    router=CandidateRouter(text='placed',router='maze')
    for mode in ('complex','reverse','few','long','seed1','seed2','seed3'):
        try:
            cand=router.route_ordered(n,layout,mode);cv=backend.verify(n,cand)
            if (base_v.ok and not cv.ok) or not set(cv.differences).issubset(set(base_v.differences)):
                if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'new_verification_issue'})
                continue
            if len(cv.mismatches)>len(base_v.mismatches) or cv.shorts>base_v.shorts:
                if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'rejected_verification'})
                continue
            if not _signature(cv).issubset(_signature(base_v)):
                if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'new_mismatch'})
                continue
            if base_v.exact and not cv.exact:
                if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'lost_exact_match'})
                continue
            cm=metrics(n,cand)
            worsened=[k for k in HARD if cm[k]>base_m[k]]
            if worsened:
                if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'worse_hard_metrics','metrics':worsened})
                continue
            improved=_rank(cm,cv)<_rank(best_m,best_v)
            if improved:
                best,best_v,best_m=cand,cv,cm
                if diagnostics is not None: diagnostics['selected']=mode
            if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'selected' if improved else 'no_improvement'})
        except (ValueError, KeyError, IndexError) as exc:
            if diagnostics is not None: diagnostics['candidates'].append({'mode':mode,'status':'failed','error':str(exc)})
            continue
    return best
