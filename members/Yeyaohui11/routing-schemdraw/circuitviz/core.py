"""Deterministic grid router for an explicitly placed, flat circuit IR."""
from collections import defaultdict, deque
from itertools import combinations


def normalize(data):
    if not isinstance(data.get('devices'), list) or not data['devices']:
        raise ValueError('devices must be a non-empty list')
    devices, endpoints, occupied = [], defaultdict(list), {}
    for raw in data['devices']:
        name = raw['id']
        if any(d['id'] == name for d in devices):
            raise ValueError(f'duplicate device id: {name}')
        x, y = raw['position']
        if type(x) is not int or type(y) is not int:
            raise ValueError(f'{name}: position must use integer grid coordinates')
        rotation = raw.get('rotation', 0)
        if rotation not in (0, 90, 180, 270):
            raise ValueError(f'{name}: rotation must be 0, 90, 180, or 270')
        pins = []
        if not raw.get('pins'):
            raise ValueError(f'{name}: at least one pin is required')
        seen = set()
        for pin in raw['pins']:
            pname, net = pin['name'], pin['net']
            if not isinstance(pname, str) or not pname or pname in seen or not isinstance(net, str) or not net:
                raise ValueError(f'{name}: invalid or duplicate pin name, or empty net')
            seen.add(pname)
            dx, dy = pin['offset']
            if type(dx) is not int or type(dy) is not int or (abs(dx), abs(dy)) not in ((2, 0), (0, 2)):
                raise ValueError(f'{name}.{pname}: pin offset must be one of [±2,0], [0,±2]')
            for _ in range(rotation // 90): dx, dy = -dy, dx
            point = (x + dx, y + dy)
            if point in occupied:
                raise ValueError(f'{name}.{pname}: pin coincides with {occupied[point]}')
            occupied[point] = f'{name}.{pname}'
            p = {'name': pname, 'net': net, 'point': point, 'device': name}
            pins.append(p); endpoints[net].append(point)
        devices.append({'id': name, 'type': str(raw.get('type', 'device')), 'position': (x, y), 'pins': pins})
    for a, b in combinations(devices, 2):
        if abs(a['position'][0] - b['position'][0]) <= 2 and abs(a['position'][1] - b['position'][1]) <= 2:
            raise ValueError(f"device bodies overlap: {a['id']} and {b['id']}")
    for d in devices:
        x,y=d['position']
        for point, owner in occupied.items():
            if abs(point[0]-x)<=1 and abs(point[1]-y)<=1:
                raise ValueError(f"pin {owner} lies inside device {d['id']}")
    label_nets = data.get('label_nets', [])
    if not isinstance(label_nets, list) or any(not isinstance(n, str) for n in label_nets):
        raise ValueError('label_nets must be a list of net names')
    if set(label_nets) - set(endpoints):
        raise ValueError(f'unknown label_nets: {sorted(set(label_nets)-set(endpoints))}')
    return devices, dict(endpoints), set(label_nets)


def route(data):
    devices, endpoints, label_nets = normalize(data)
    bodies = {(x+dx,y+dy) for d in devices for x,y in [d['position']] for dx in range(-1,2) for dy in range(-1,2)}
    all_pins = {p for ps in endpoints.values() for p in ps}
    coords = bodies | all_pins
    margin = data.get('routing_margin', 8)
    if type(margin) is not int or not 2 <= margin <= 100:
        raise ValueError('routing_margin must be an integer between 2 and 100')
    xmin,xmax=min(p[0] for p in coords)-margin,max(p[0] for p in coords)+margin
    ymin,ymax=min(p[1] for p in coords)-margin,max(p[1] for p in coords)+margin
    if (xmax-xmin+1)*(ymax-ymin+1)>250000:
        raise ValueError('routing grid is too large; reduce coordinate range or margin')
    used=set(); nets={}; total_bends=0
    for net in sorted(endpoints):
        pins=endpoints[net]
        if net in label_nets:
            nets[net]={'kind':'label', 'pins':[list(p) for p in pins], 'segments':[]}
            continue
        tree={pins[0]}; edges=set(); bends=0
        for start in pins[1:]:
            forbidden=bodies | used | (all_pins-set(pins)) | (set(pins)-tree-{start})
            todo=deque([start]); prev={start:None}; found=None
            while todo:
                p=todo.popleft()
                if p in tree: found=p; break
                for dx,dy in ((1,0),(0,1),(-1,0),(0,-1)):
                    q=(p[0]+dx,p[1]+dy)
                    if xmin<=q[0]<=xmax and ymin<=q[1]<=ymax and q not in forbidden and q not in prev:
                        prev[q]=p; todo.append(q)
            if found is None:
                raise ValueError(f'cannot route net {net!r}; try more spacing or routing_margin')
            path=[]; p=found
            while p is not None: path.append(p); p=prev[p]
            dirs=[]
            for a,b in zip(path,path[1:]):
                edges.add(tuple(sorted((a,b)))); dirs.append((b[0]-a[0],b[1]-a[1]))
            bends += sum(a!=b for a,b in zip(dirs,dirs[1:]))
            tree.update(path)
        used.update(tree); total_bends += bends
        nets[net]={'kind':'wire','pins':[list(p) for p in pins], 'segments':[[list(a),list(b)] for a,b in sorted(edges)]}
    metrics={'wire_length_grid_units':sum(len(n['segments']) for n in nets.values()),
             'route_bends_per_branch':total_bends,
             'wire_crossings_between_nets':0, 'device_body_overlaps':0,
             'wire_through_device_body':0,
             'label_overlaps':None,
             'note':'Zero collision counts follow from router constraints on successfully routed inputs; label overlap is not measured. Bends count per routed branch, not a minimized net topology.'}
    return {'format':'circuitviz-routes-v1','devices':devices,'nets':nets,'metrics':metrics}
