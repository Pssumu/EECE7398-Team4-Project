"""The formal renderer must be the in-tree copy, even outside a team checkout."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
pytest.importorskip('schemdraw')
ROOT = Path(__file__).resolve().parents[1]


def test_renderer_imported_from_integration():
    import circuitviz
    assert Path(circuitviz.__file__).resolve().parent == ROOT/'circuitviz'


def test_formal_delivery_without_members_or_project_siblings(tmp_path):
    standalone = tmp_path/'project-integration'
    standalone.mkdir()
    for name in ('agents', 'netlist_ir', 'acceptance', 'circuitviz'):
        shutil.copytree(ROOT/name, standalone/name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    scripts = standalone/'scripts/delivery'
    scripts.mkdir(parents=True)
    shutil.copy2(ROOT/'scripts/delivery/deliver_schematic.py', scripts)
    source = standalone/'circuit.sp'
    shutil.copy2(ROOT/'tests/data/netlist_ir/l2_reference_style.sp', source)
    assert not (tmp_path/'members').exists() and not (tmp_path/'project').exists()
    out = tmp_path/'result'
    env = dict(os.environ, PYTHONPATH='', PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable, '-I', str(scripts/'deliver_schematic.py'), str(source),
                    '--out', str(out), '--optimize', '--l1-iters', '1', '--l2-rounds', '3',
                    '--local-ground', '--local-supply'], cwd=tmp_path, env=env,
                   check=True, capture_output=True, text=True)
    manifest = json.loads((out/'delivery.json').read_text())
    assert manifest['ir_status'] == manifest['svg_status'] == 'pass'
    assert manifest['local_ground']['symbols'] == 2
    assert manifest['local_supply']['symbols'] == 2
