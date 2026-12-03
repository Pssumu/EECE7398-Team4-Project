"""Opt in to verifier-gated replacement of problematic wires by labels."""
import argparse
from pathlib import Path
from agents.ir import save_json
from agents.spice import read_spice
from agents.rubric.structure_lite import analyze
from agents.place import place
from circuitviz.alessio import SchemdrawEnv
from circuitviz.label_repair import repair_shorts_with_labels

p=argparse.ArgumentParser()
p.add_argument('spice', type=Path)
p.add_argument('--out', type=Path, default=Path('result/label-repair'))
a=p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
n=read_spice(a.spice); env=SchemdrawEnv(); layout=env.route(n, place(n, analyze(n)))
fixed, changes=repair_shorts_with_labels(n, layout)
print('Layout before:', env.verify(n, layout))
print('Label changes:', changes)
print('Layout after:', env.verify(n, fixed))
save_json(fixed, a.out/'layout.json')
print('SVG:', env.render(n, fixed, a.out/'schematic.svg'))
