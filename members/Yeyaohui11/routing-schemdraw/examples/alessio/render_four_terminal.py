"""Explicitly place all MOS body terminals before routing and rendering."""
import argparse
from pathlib import Path
from agents.examples import five_t_ota
from agents.ir import save_json
from agents.place import place
from agents.rubric.structure_lite import analyze
from agents.spice import read_spice
from circuitviz.alessio import SchemdrawEnv, prepare_mos_bodies
from circuitviz.label_repair import repair_shorts_with_labels

p=argparse.ArgumentParser()
p.add_argument('--spice',type=Path,help='SPICE file; default is five_t_ota')
p.add_argument('--out',type=Path,default=Path('result/four-terminal'))
p.add_argument('--repair-short-labels',action='store_true',help='Opt in to converting shorting wires to net labels')
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
if a.spice:
    n=read_spice(a.spice);layout=place(n,analyze(n))
else:
    n,_,layout=five_t_ota()
env=SchemdrawEnv(require_mos_bodies=True)
layout=prepare_mos_bodies(n,layout)
routed=env.route(n,layout)
if a.repair_short_labels:
    routed,changes=repair_shorts_with_labels(n,routed)
    print('Label changes:',changes)
verdict=env.verify(n,routed)
print('Four-terminal layout verifier:',verdict)
if not verdict.exact:
    raise SystemExit('Layout is not an exact match; no SVG was generated.')
save_json(routed,a.out/'layout.json')
print('SVG:',env.render(n,routed,a.out/'schematic.svg'))
