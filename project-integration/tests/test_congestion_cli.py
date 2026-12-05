"""Opt-in recovery must leave already-accepted normal drawings alone."""
import json
from pathlib import Path
import subprocess
import sys

import pytest


def test_recovery_is_not_used_when_normal_candidate_passes(tmp_path):
    pytest.importorskip('schemdraw')
    project=Path(__file__).resolve().parents[1]
    source=project/'tests/data/netlist_ir/samples/ag-1605.spi'
    out=tmp_path/'result'
    result=subprocess.run([sys.executable,str(project/'scripts/delivery/deliver_schematic.py'),str(source),
                           '--out',str(out),'--recover-congestion','--no-optimize'],capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stdout+result.stderr
    manifest=json.loads((out/'delivery.json').read_text())
    assert manifest['delivered_from']=='final'
    assert manifest['congestion_recovery']['status']=='not_needed'
    assert manifest['ir_status']==manifest['svg_status']=='pass'
