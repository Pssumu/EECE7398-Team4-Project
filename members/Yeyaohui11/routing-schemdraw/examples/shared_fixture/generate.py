"""Generate a proposed, hand-authored cross-team connectivity/SVG fixture.

The .sp and netlist IR are hand-authored; Zhaoting's parser does not currently
parse MOS. The 0.1-draft geometry is provisional until both owners agree.
"""
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from agents.ir import (Device, DeviceType, Layout, Netlist, Placement, PortPlacement,
                       Rail, Side, Wire, pin_position, save_json)
from circuitviz.alessio import SchemdrawEnv, _junctions

OUT = Path(__file__).resolve().parent
SPICE = '''Four-terminal MOS fixture\nR1 VDD OUT 1k\nM1 OUT IN 0 0 nmos\n.end\n'''
(OUT/'fixture.sp').write_text(SPICE,encoding='utf-8')
n=Netlist('shared_fixture',[
    Device('R1',DeviceType.RESISTOR,{'P':'VDD','N':'OUT'}),
    Device('M1',DeviceType.NMOS,{'D':'OUT','G':'IN','S':'0','B':'0'},model='nmos'),
],ports=['IN','OUT'],supply_nets=['VDD'],ground_nets=['0'])
l=Layout('shared_fixture',[
    Placement('R1',1,-2),Placement('M1',0,4,show_body=True),
],ports=[PortPlacement('IN',-6,4,Side.LEFT),PortPlacement('OUT',5,1,Side.RIGHT)],
rails=[Rail('VDD',-8,-4,8),Rail('0',12,-4,8)],wires=[
    Wire('VDD',[(1,-8),(1,-4)]),
    Wire('OUT',[(1,0),(1,2)]),Wire('OUT',[(1,1),(5,1)]),
    Wire('IN',[(-6,4),(-2,4)]),
    Wire('0',[(1,6),(1,12)]),Wire('0',[(2,4),(6,4),(6,12)])])

ir={
 'ir_version':'0.2','source':{'file':'fixture.sp','sha256':sha256(SPICE.encode()).hexdigest()},
 'title':'Four-terminal MOS fixture','dialect':{'name':'spice','gnd_is_0':False},
 'top':None,'ports':[],'globals':['0'],
 'devices':[{'id':'R1','type':'resistor','pins':{'p':'VDD','n':'OUT'},'value':{'raw':'1k','number':1000.0},'line':2,'subckt':None},
            {'id':'M1','type':'mosfet','polarity':'n','model':'nmos','pins':{'d':'OUT','g':'IN','s':'0','b':'0'},'line':3,'subckt':None}],
 'nets':{'0':{'pins':[['M1','b'],['M1','s']]},'IN':{'pins':[['M1','g']]},
         'OUT':{'pins':[['M1','d'],['R1','n']]},'VDD':{'pins':[['R1','p']]}},'warnings':[]}
(OUT/'truth.ir-v0.2.json').write_text(json.dumps(ir,indent=2)+'\n',encoding='utf-8')
save_json(n,OUT/'team-netlist.json');save_json(l,OUT/'team-layout.json')
devs=[{'id':d.id,'type':('mosfet' if d.type==DeviceType.NMOS else 'resistor'),
       'pins':{pin.lower():list(pin_position(l.placement(d.id),d.type,pin)) for pin in d.pins}} for d in n.devices]
wires=[]
for i,w in enumerate(l.wires):
 for j,(a,b) in enumerate(zip(w.points,w.points[1:])):
  wires.append({'id':f'w{i}-{j}','from':list(a),'to':list(b)})
for i,r in enumerate(l.rails): wires.append({'id':f'rail{i}','from':[r.x_min,r.y],'to':[r.x_max,r.y]})
geom={'layout_version':'0.1-draft','devices':devs,'wires':wires,
      'junctions':[list(p) for p in _junctions(n,l)],
      'labels':[{'text':p.net,'at':[p.x,p.y]} for p in l.ports]+[{'text':r.net,'at':[r.x_min,r.y]} for r in l.rails]}
(OUT/'geometry.0.1-draft.json').write_text(json.dumps(geom,indent=2)+'\n',encoding='utf-8')
no_dot=dict(geom);no_dot['junctions']=[p for p in geom['junctions'] if p != [1,1]]
(OUT/'fault-missing-dot.geometry.json').write_text(json.dumps(no_dot,indent=2)+'\n',encoding='utf-8')
env=SchemdrawEnv(require_mos_bodies=True)
print('team layout',env.verify(n,l));env.render(n,l,OUT/'fixture.svg')
ns={'s':'http://www.w3.org/2000/svg'};ET.register_namespace('',ns['s'])
svg=ET.parse(OUT/'fixture.svg');root=svg.getroot();target=None
for element in root.iter():
 if element.tag.endswith('circle') and abs(float(element.get('cx','nan'))-36)<1e-6 and abs(float(element.get('cy','nan'))-36)<1e-6:
  target=element;break
if target is None:raise RuntimeError('expected T-junction was not drawn')
root.remove(target);svg.write(OUT/'fault-missing-dot.svg',encoding='unicode')
svg=ET.parse(OUT/'fixture.svg');svg.getroot().set('viewBox','0 0 1 1');svg.write(OUT/'fault-cropped-viewbox.svg',encoding='unicode')
print('junction ids and location',target.get('id'),geom['junctions'])
