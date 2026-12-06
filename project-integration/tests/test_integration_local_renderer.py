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


def test_historical_comparison_without_repository_siblings_or_git(tmp_path):
    standalone = tmp_path/'project-integration'
    standalone.mkdir()
    for name in ('agents', 'netlist_ir', 'legacy'):
        shutil.copytree(ROOT/name, standalone/name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    scripts = standalone/'scripts/pipeline'
    scripts.mkdir(parents=True)
    shutil.copy2(ROOT/'scripts/pipeline/diff_parsers.py', scripts)
    dataset = standalone/'datasets/verified93/spice'
    dataset.mkdir(parents=True)
    shutil.copy2(sorted((ROOT/'datasets/verified93/spice').glob('*.sp'))[0], dataset)
    assert not (tmp_path/'members').exists() and not (tmp_path/'project').exists()
    result = tmp_path/'parser_diff'
    env = dict(os.environ, PYTHONPATH='', PATH='', PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable, '-I', str(scripts/'diff_parsers.py'), '--out', str(result)],
                   cwd=tmp_path, env=env, check=True, capture_output=True, text=True)
    report = json.loads(result.with_suffix('.json').read_text())
    assert len(report['circuits']) == 1
    assert report['old_parser']['snapshot_matches_source'] is True
    assert report['old_parser']['git_blob'] == 'ff65b64871a1e4fe442151d909e29d1c47193501'
    assert report['old_parser']['ir_git_blob'] == 'd9ba02a341f4c29c5ea1eb4864a697006f49e300'
    old_ir = standalone/'legacy/alessio_parser/agents/ir.py'
    old_ir.write_text(old_ir.read_text() + '\n# altered\n')
    bad = subprocess.run([sys.executable, '-I', str(scripts/'diff_parsers.py'),
                          '--out', str(tmp_path/'tampered')], cwd=tmp_path, env=env,
                         capture_output=True, text=True)
    assert bad.returncode != 0 and 'historical parser or IR' in bad.stderr


def test_fixture_builder_resolves_its_dependencies_locally(tmp_path):
    standalone = tmp_path/'project-integration'
    standalone.mkdir()
    for name in ('agents', 'netlist_ir', 'circuitviz'):
        shutil.copytree(ROOT/name, standalone/name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for name in ('tests/fixtures/five_t_ota', 'tests/data/team_fixtures'):
        shutil.copytree(ROOT/name, standalone/name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    script = standalone/'tests/data/team_fixtures/build.py'
    code = ('import runpy, sys; d=runpy.run_path(sys.argv[1]); '
            'assert len(d["five_t_ota_placed"](None).placements) == 5; '
            'assert str(d["ALESSIO_FIXTURE"]).startswith(sys.argv[2])')
    env = dict(os.environ, PYTHONPATH='', PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable, '-I', '-c', code, str(script), str(standalone)],
                   cwd=tmp_path, env=env, check=True, capture_output=True, text=True)
