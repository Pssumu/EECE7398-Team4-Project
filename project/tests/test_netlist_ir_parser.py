# Copied from members/Zhaoting-Zhou/code/tests on 2026-12-03 (imports adapted to project/).
import sys
from pathlib import Path as _P
sys.path.insert(0, str(_P(__file__).resolve().parents[1]))  # project/
import json
from pathlib import Path

import pytest

from netlist_ir.parser import ParseError, parse_file, parse_text

DATA = Path(__file__).parent / "data" / "netlist_ir"


def _canon_nets(nets):
    return {name: sorted(tuple(m) for m in members) for name, members in nets.items()}


def test_rc_divider_matches_expected():
    ir = parse_file(DATA / "rc_divider.sp")
    expected = json.loads((DATA / "rc_divider.expected.json").read_text())

    got_devices = {d["id"]: (d["type"], d["pins"]) for d in ir["devices"]}
    exp_devices = {d["id"]: (d["type"], d["pins"]) for d in expected["devices"]}
    assert got_devices == exp_devices
    got_nets = {name: n["pins"] for name, n in ir["nets"].items()}
    assert _canon_nets(got_nets) == _canon_nets(expected["nets"])


def test_continuation_and_comments():
    ir = parse_text("title\nR1 a\n+ b 1k ; trailing comment\n* comment\n.end\n")
    assert ir["devices"][0]["pins"] == {"p": "a", "n": "b"}


@pytest.mark.parametrize(
    "text",
    [
        "title\n.subckt foo a b\n",          # .subckt without .ends
        "title\n.option foo\nR1 a b 1k\n",   # directive outside v1 scope
        "title\nE1 a b c d 2\n",             # device outside v1 scope
        "title\nR1 a\n",                     # missing node
        "title\nR1 a b 1k\nr1 a c 1k\n",     # duplicate (case-insensitive)
        "title\n",                           # empty
        "title\nV1 In 0 1\nR1 in 0 1k\n",    # nodes differ only by case
        "title\nV1 in,0 DC 1\n",             # comma separator
        "title\nV1 (in 0) DC 1\n",           # parenthesised nodes
        "title\nR1 a\n+ 1k\n",              # value consumed as node -> missing value
        "title\nR1 a b 1k\n.end unexpected\n",
        "title\nR1 a b 1k\n.end\n+ .include other.sp\n",
        "title\nR1 a b 1k\n.end\nR2 b 0 1k\n",  # device after .end
        "title\nR1 a b 1k\n.end\n+\n",              # empty continuation after .end
        "title\nR1 a b 1k\n.end\n+ ; comment\n",    # comment-only continuation after .end
        "title\nV1 in 0 1\nR1 in gnd 1k\n",          # 0 and gnd together
    ],
)
def test_rejects_instead_of_dropping(text):
    with pytest.raises(ParseError):
        parse_text(text)


def test_dollar_comment_with_tab():
    ir = parse_text("title\nR1 a b 1k $\tcomment\n")
    assert ir["devices"][0]["pins"] == {"p": "a", "n": "b"}


def test_dollar_comment_eats_node_is_rejected():
    # "$<tab>0" starts a comment, so R1 is missing its second node + value
    with pytest.raises(ParseError):
        parse_text("title\nR1 a $\t0 1k\n")


def test_comments_after_end_ok():
    parse_text("title\nR1 a b 1k\n.end\n* trailing comment\n\n")


def test_title_is_kept_in_ir():
    ir = parse_file(DATA / "rc_divider.sp")
    assert ir["title"].startswith("RC divider")
