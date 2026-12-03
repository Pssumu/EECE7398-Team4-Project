import json
import unittest
from collections import deque
from pathlib import Path
from circuitviz.core import route
from circuitviz.render import render

EXAMPLE=Path(__file__).resolve().parents[1]/'examples'/'differential_pair.json'

class RoutingTests(unittest.TestCase):
    def setUp(self): self.data=json.loads(EXAMPLE.read_text())
    def test_connected_terminals_and_disjoint_wires(self):
        result=route(self.data); occupied={}
        for name, net in result['nets'].items():
            if net['kind']=='label': continue
            graph={}
            for a,b in net['segments']:
                a,b=tuple(a),tuple(b)
                self.assertEqual(abs(a[0]-b[0])+abs(a[1]-b[1]),1)
                graph.setdefault(a,set()).add(b); graph.setdefault(b,set()).add(a)
                for p in (a,b):
                    if p in occupied: self.assertEqual(occupied[p],name)
                    occupied[p]=name
            seen={tuple(net['pins'][0])}; todo=deque(seen)
            while todo:
                for n in graph.get(todo.popleft(),()):
                    if n not in seen: seen.add(n); todo.append(n)
            self.assertTrue(all(tuple(pin) in seen for pin in net['pins']),name)
        self.assertGreater(result['metrics']['wire_length_grid_units'],0)
        self.assertIn('<svg',render(result))
    def test_net_labels_are_not_wired(self):
        net=route(self.data)['nets']['VSS']
        self.assertEqual(net['kind'],'label'); self.assertEqual(net['segments'],[])
        self.assertEqual(len(net['pins']),4)
    def test_rotation(self):
        self.data['devices'][0]['rotation']=90
        self.assertEqual(route(self.data)['devices'][0]['pins'][0]['point'],(6,2))
    def test_reject_duplicate_pin_and_invalid_label(self):
        self.data['devices'][0]['pins'][1]['name']='1'
        with self.assertRaisesRegex(ValueError,'duplicate'): route(self.data)
        self.data=json.loads(EXAMPLE.read_text()); self.data['label_nets'].append('UNKNOWN')
        with self.assertRaisesRegex(ValueError,'unknown label_nets'): route(self.data)
    def test_mos_rotations_and_incompatible_pin_layout(self):
        for angle in (0, 90, 180, 270):
            circuit=json.loads(EXAMPLE.read_text())
            circuit['devices'][2]['rotation']=angle
            self.assertIn('<svg', render(route(circuit)))
        circuit=json.loads(EXAMPLE.read_text())
        circuit['devices'][2]['pins'][0]['offset']=[2,0]
        circuit['devices'][2]['pins'][3]['offset']=[0,-2]
        with self.assertRaisesRegex(ValueError, 'incompatible MOS pin layout'):
            render(route(circuit))
    def test_pmos_and_unsupported_device(self):
        circuit=json.loads(EXAMPLE.read_text())
        mos=circuit['devices'][2]
        mos['type']='PMOS'
        mos['pins'][0]['offset'],mos['pins'][2]['offset']=mos['pins'][2]['offset'],mos['pins'][0]['offset']
        self.assertIn('<svg',render(route(circuit)))
        circuit['devices'][0]['type']='unknown'
        with self.assertRaisesRegex(ValueError,'unsupported device type'):
            render(route(circuit))

    def test_xml_escaping(self):
        self.data['devices'][0]['id']='R<&'
        self.assertIn('R&lt;&amp;',render(route(self.data)))

if __name__=='__main__': unittest.main()
