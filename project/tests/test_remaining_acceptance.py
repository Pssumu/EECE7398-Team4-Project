"""Regression cases for the two documented remaining acceptance defects."""
import xml.etree.ElementTree as ET

from acceptance import verify
from acceptance.compare import compare
from netlist_ir.parser import parse_text
from test_codex_review_fixes import _ota


def _group(*pins, labels=()):
    return {'pins': set(pins), 'labels': set(labels), 'wires': set()}


def test_series_of_reversed_passive_devices_matches_globally():
    truth=parse_text('series\nR1 a b 1k\nR2 b c 1k\nR3 c d 1k\n')
    groups=[_group(('R1','n'),labels=('a',)), _group(('R1','p'),('R2','n')),
            _group(('R2','p'),('R3','n')), _group(('R3','p'),labels=('d',))]
    errors,stats=compare(truth,groups)
    assert not errors, errors
    assert stats['nets_matched']==stats['nets_total']==4


def test_reversed_resistor_chain_passes_both_real_geometry_layers():
    truth=parse_text('series\nR1 a b 1k\nR2 b c 1k\nR3 c d 1k\n')
    devices=[{'id':f'R{i+1}','type':'resistor','pins':{'p':[x,2],'n':[x,-2]}}
             for i,x in enumerate((0,20,40))]
    segments=[((0,2),(10,2)),((10,2),(10,-2)),((10,-2),(20,-2)),
              ((20,2),(30,2)),((30,2),(30,-2)),((30,-2),(40,-2))]
    geometry={'layout_version':'0.1-draft','devices':devices,
              'wires':[{'id':f'w{i}','from':list(a),'to':list(b)} for i,(a,b) in enumerate(segments)],
              'junctions':[],'labels':[{'text':'a','at':[0,-2]},{'text':'d','at':[40,2]}]}
    svg=['<svg xmlns="http://www.w3.org/2000/svg" data-grid="10" viewBox="-50 -60 500 120">']
    for d in devices:
        ident=d['id'];x=d['pins']['p'][0]*10
        svg.append(f'<g id="dev--{ident}" data-kind="device" data-device="{ident}" data-type="resistor">'
                   f'<rect x="{x-5}" y="-10" width="10" height="20" fill="none" stroke="black"/></g>')
        for pin,inner,outer in (('P',10,20),('N',-10,-20)):
            svg.append(f'<g id="pin--{ident}--{pin}" data-kind="pin" data-device="{ident}" data-pin="{pin}">'
                       f'<line x1="{x}" y1="{inner}" x2="{x}" y2="{outer}" stroke="black"/></g>')
    for i,(a,b) in enumerate(segments):
        svg.append(f'<g id="wire--{i}" data-kind="wire"><line x1="{a[0]*10}" y1="{a[1]*10}" '
                   f'x2="{b[0]*10}" y2="{b[1]*10}" stroke="black"/></g>')
    for name,x,y in (('a',0,-20),('d',400,20)):
        svg.append(f'<g id="label--{name}" data-kind="label"><circle cx="{x}" cy="{y}" r="1"/>'
                   f'<text x="{x+3}" y="{y-4}" font-family="DejaVu Sans" font-size="7">{name}</text></g>')
    report=verify(truth,geometry,svg=''.join(svg)+'</svg>')
    assert (report['ir_status'],report['svg_status'])==('pass','pass'), report['summary']


def test_global_relabel_does_not_hide_a_real_short():
    truth=parse_text('series\nR1 a b 1k\nR2 b c 1k\nR3 c d 1k\n')
    groups=[_group(('R1','n'),labels=('a',)),
            _group(('R1','p'),('R2','n'),('R2','p'),('R3','n')),
            _group(('R3','p'),labels=('d',))]
    errors,_=compare(truth,groups)
    assert any(e['type']=='short' for e in errors), errors


def test_global_relabel_does_not_exchange_mos_pins():
    truth=parse_text('mos\nM1 d g s b nmos\nR1 d x 1k\nR2 s y 1k\n')
    groups=[_group(('M1','s'),('R1','p'),labels=('d',)),
            _group(('M1','d'),('R2','p'),labels=('s',)),
            _group(('M1','g')),_group(('M1','b')),_group(('R1','n')),_group(('R2','n'))]
    errors,_=compare(truth,groups)
    assert any(e['type'] in ('short','label_mismatch','wrong_pin') for e in errors), errors


def test_label_leader_touching_foreign_pin_lead_body_is_rejected():
    truth,geometry,svg=_ota()
    root=ET.fromstring(svg)
    ns='{http://www.w3.org/2000/svg}'
    label=ET.SubElement(root,ns+'g',{'id':'label--INP--test','data-kind':'label'})
    ET.SubElement(label,ns+'line',{'data-kind':'label-leader','x1':'40','y1':'100',
                  'x2':'70','y2':'85','stroke':'black','stroke-width':'0.5'})
    text=ET.SubElement(label,ns+'text',{'x':'72','y':'85','font-family':'DejaVu Sans','font-size':'8'})
    text.text='INP'
    report=verify(truth,geometry,svg=ET.tostring(root,encoding='unicode'))
    assert any(d['kind']=='leader_touches_net' and d['layer']=='svg' for d in report['diffs']),report['summary']
