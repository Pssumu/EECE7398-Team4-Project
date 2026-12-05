"""Net role hints (IR v0 §4; decision §8.2): hints only, never connectivity."""
# Copied from members/Zhaoting-Zhou/code/tests on 2026-12-03 (imports adapted to project/).
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # project/
import json
from pathlib import Path

import pytest

from netlist_ir import validate
from netlist_ir.parser import parse_text
from netlist_ir.roles import net_roles, role_for

EXAMPLE = Path(__file__).parent / "data" / "netlist_ir" / "examples" / "hier_example.netlist.json"


@pytest.mark.parametrize(
    "net, is_port, kind, conf",
    [
        ("0", False, "ground", 1.0),
        ("VSS", True, "ground", 0.9),
        ("gnd", False, "ground", 0.9),
        ("VDD", False, "supply", 0.9),
        ("VCC2", True, "supply", 0.9),
        ("vdda", False, "supply", 0.9),
        ("VEE2", True, "supply", 0.6),   # rail, maybe negative supply
        ("VB1", True, "bias", 0.7),      # bias name beats "is a port"
        ("vcm", True, "bias", 0.7),
        ("X1.vbias", False, "bias", 0.7),  # local net: last segment
        ("Vinp", True, "io", 0.8),
        ("CK", True, "io", 0.8),         # any other port is io
        ("vout", False, "io", 0.5),      # io-looking name, not a port
        ("in", False, "io", 0.5),
    ],
)
def test_role_rules(net, is_port, kind, conf):
    assert role_for(net, is_port) == {"kind": kind, "confidence": conf}


@pytest.mark.parametrize("net", ["net0", "X1.n1", "X1.out", "mid", "Y"])
def test_no_role(net):
    assert role_for(net, False) is None


def test_role_never_merges_nets():
    # VSS and gnd both look like ground; they must stay two nets
    ir = parse_text("t\nR1 VSS gnd 1k\nR2 gnd a 1k\n")
    validate(ir)
    assert set(ir["nets"]) == {"VSS", "gnd", "a"}
    assert ir["nets"]["VSS"]["role"]["kind"] == ir["nets"]["gnd"]["role"]["kind"] == "ground"
    assert "role" not in ir["nets"]["a"]


def test_parser_writes_roles():
    ir = parse_text("t\nV1 in 0 DC 1\nR1 in out 1k\nR2 out 0 1k\n")
    validate(ir)
    roles = {k: n.get("role") for k, n in ir["nets"].items()}
    assert roles["0"] == {"kind": "ground", "confidence": 1.0}
    assert roles["in"]["kind"] == roles["out"]["kind"] == "io"


def test_example_roles_follow_the_rules():
    ir = json.loads(EXAMPLE.read_text())
    got = {k: n["role"] for k, n in ir["nets"].items() if "role" in n}
    assert got == net_roles(ir["nets"], ir["ports"])
