"""Geometry-based metrics and label placement for the Schemdraw adapter.

Names are sized conservatively using both Matplotlib and Schemdraw's SVG font
estimates; browser font substitution can still change the actual painted bounds.
"""
from __future__ import annotations
from collections import defaultdict
from html import escape
from itertools import combinations
from schemdraw.backends.svg import text_size as svg_text_size
from agents.ir import SYMBOLS, bbox
from agents.loop.mocks import _boxes, _on, _through, visible_pins
from agents.loop.text_place import (FONT, GAP, PORT_GAP, PORT_ORDER, NET_ORDER,
    Text, _around_point, _device_spots, _rail_spots, hits, obstacles, text_size, place_text)


def _text_size(text):
    mw, mh = text_size(text, italic=False)
    sw, sh, _ = svg_text_size(escape(text), font='sans-serif', size=FONT * 36)
    return max(mw, sw / 36), max(mh, sh / 36)


def labels(n, layout):
    """Place estimated actual drawn labels, extending the search when needed."""
    obs = obstacles(n, layout)
    # Alessio's original obstacle list omits T junctions involving rails or pins.
    from circuitviz.alessio import _junctions
    for x,y in _junctions(n, layout):
        obs['dot'].append((x-.15,y-.15,x+.15,y+.15))
    types = {d.id:d.type for d in n.devices}
    requests = []
    for r in sorted(layout.rails,key=lambda r:(r.y,r.x_min,r.net)):
        w,h = _text_size(r.net)
        requests.append(('rail', r.net, r.net, _rail_spots(r,w,h)))
    for p in sorted(layout.ports,key=lambda p:(p.net,p.x,p.y)):
        w,h = _text_size(p.net)
        spots=[b for extra in (0, .5, 1, 2, 3) for b in _around_point(p.x,p.y,w,h,PORT_GAP+extra,PORT_ORDER[p.side])]
        requests.append(('port',p.net,p.net,spots))
    for p in sorted(layout.placements,key=lambda p:p.device):
        if types.get(p.device) in SYMBOLS:
            w,h=_text_size(p.device); base=_device_spots(p,types[p.device],w,h)
            # Additional candidates move away from the centre of the device.
            spots=list(base)
            for delta in (.5,1,2,3):
                for x0,y0,x1,y1 in base:
                    cx,cy=(x0+x1)/2,(y0+y1)/2
                    dx=0 if abs(cx-p.x)<.01 else (delta if cx>p.x else -delta)
                    dy=0 if abs(cy-p.y)<.01 else (delta if cy>p.y else -delta)
                    spots.append((x0+dx,y0+dy,x1+dx,y1+dy))
            requests.append(('device',p.device,p.device,spots))
    for lb in sorted(layout.labels,key=lambda p:(p.net,p.x,p.y)):
        w,h=_text_size(lb.net)
        spots=[b for extra in (0,.5,1,2,3) for b in _around_point(lb.x,lb.y,w,h,GAP+extra,NET_ORDER)]
        requests.append(('net',lb.net,lb.net,spots))
    placed=[]
    for kind,owner,text,spots in requests:
        best=None
        for box in spots:
            count=len(hits(box,obs,placed))
            if best is None or count<best[0]:best=(count,box)
            if count==0:break
        placed.append(Text(kind,owner,text,best[1]))
    clashes=[]
    for i,t in enumerate(placed):
        findings=hits(t.box,obs,placed[:i]+placed[i+1:])
        if findings: clashes.append((t,findings))
    return placed,clashes


def legacy_text_clashes(n, layout):
    """Assess original placement positions with this renderer's font estimates."""
    obs=obstacles(n,layout)
    from circuitviz.alessio import _junctions
    for x,y in _junctions(n,layout): obs['dot'].append((x-.15,y-.15,x+.15,y+.15))
    texts=[]
    for old in place_text(n,layout):
        w,h=_text_size(old.text); x,y=old.centre
        texts.append(Text(old.kind,old.owner,old.text,(x-w/2,y-h/2,x+w/2,y+h/2)))
    return [(t, hits(t.box,obs,texts[:i]+texts[i+1:])) for i,t in enumerate(texts)
            if hits(t.box,obs,texts[:i]+texts[i+1:])]


def _merged(layout):
    """Merge same-net collinear wire/rail pieces; ignore duplicate retraces."""
    lines=defaultdict(list)
    pairs=[(w.net,a,b) for w in layout.wires for a,b in zip(w.points,w.points[1:]) if a!=b]
    pairs += [(r.net,(r.x_min,r.y),(r.x_max,r.y)) for r in layout.rails if r.x_min!=r.x_max]
    for net,a,b in pairs:
        if a[1]==b[1]: lines[(net,'h',a[1])].append(tuple(sorted((a[0],b[0]))))
        elif a[0]==b[0]: lines[(net,'v',a[0])].append(tuple(sorted((a[1],b[1]))))
        else: raise ValueError(f'diagonal wire on {net}: {a} -> {b}')
    out=[]
    for (net,axis,c),intervals in sorted(lines.items()):
        cur=None
        for lo,hi in sorted(intervals):
            if cur is None:cur=[lo,hi]
            elif lo<=cur[1]:cur[1]=max(cur[1],hi)
            else:
                out.append((net,(cur[0],c) if axis=='h' else (c,cur[0]),(cur[1],c) if axis=='h' else (c,cur[1])));cur=[lo,hi]
        if cur is not None:
            out.append((net,(cur[0],c) if axis=='h' else (c,cur[0]),(cur[1],c) if axis=='h' else (c,cur[1])))
    return out


def metrics(n,layout):
    """Level-1 counts independent of splitting collinear wire segments."""
    segs=_merged(layout); boxes=_boxes(n,layout); crossings=set(); contacts=set()
    for (na,a,b),(nb,c,d) in combinations(segs,2):
        if na==nb:continue
        pair=tuple(sorted((na,nb)))
        if a[1]==b[1] and c[0]==d[0]:h=(a,b);v=(c,d)
        elif c[1]==d[1] and a[0]==b[0]:h=(c,d);v=(a,b)
        else:
            if any(_on(p,c,d) for p in (a,b)) or any(_on(p,a,b) for p in (c,d)):
                contacts.add((pair,'overlap',tuple(sorted((a,b,c,d)))))
            continue
        x,y=v[0][0],h[0][1]
        if min(h[0][0],h[1][0])<=x<=max(h[0][0],h[1][0]) and min(v[0][1],v[1][1])<=y<=max(v[0][1],v[1][1]):
            item=(pair,(x,y))
            if min(h[0][0],h[1][0])<x<max(h[0][0],h[1][0]) and min(v[0][1],v[1][1])<y<max(v[0][1],v[1][1]):crossings.add(item)
            else:contacts.add(item)
    m={'crossings':float(len(crossings)), 'net_contacts':float(len(contacts)),
       'through_symbols':float(sum(_through(a,b,box) for _,a,b in segs for _,box in boxes)),
       'device_overlaps':float(sum(max(p[0],q[0])<min(p[2],q[2]) and max(p[1],q[1])<min(p[3],q[3]) for (_,p),(_,q) in combinations(boxes,2))),
       'wire_length':float(sum(abs(b[0]-a[0])+abs(b[1]-a[1]) for _,a,b in segs)), 'bends':0.0}
    tags=[(x.net,(x.x,x.y)) for x in [*layout.labels,*layout.ports]]
    pins=[(net,pos) for net,ps in visible_pins(n,layout).items() for _,_,pos in ps]
    m['label_clashes']=float(len({(tuple(sorted((net,o))),pos) for net,pos in tags for o,q in tags+pins if q==pos and o!=net}))
    for w in layout.wires:
        dirs=[]
        for a,b in zip(w.points,w.points[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            if dx or dy:dirs.append(((dx>0)-(dx<0),(dy>0)-(dy<0)))
        m['bends']+=sum(a!=b for a,b in zip(dirs,dirs[1:]))
    texts,clashes=labels(n,layout);m['text_clashes']=float(len(clashes))
    ext=[box for _,box in boxes]+[t.box for t in texts]+[(min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])) for _,a,b in segs]
    if ext:
        m['area']=float((max(b[2] for b in ext)-min(b[0] for b in ext))*(max(b[3] for b in ext)-min(b[1] for b in ext)))
    else:m['area']=0.0
    return m
