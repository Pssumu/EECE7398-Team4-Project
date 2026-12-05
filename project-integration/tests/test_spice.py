"""Tests for scripts/datasets/to_spice.py.  Run:  python -m pytest tests   (or)   python tests/test_spice.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "datasets"))

import to_spice as ts  # noqa: E402


def lines(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln and not ln.startswith("*")]


def test_analoggenie_line_by_line():
    src = ("M0 (VOUT1 VB1 VDD VDD) pmos4\nM1 (VOUT1 VIN1 VSS VSS) nmos4\n"
           "Q0 (VSS VSS net9 0) pnp\nR0 (net9 VOUT1) resistor\nD0 (net1 VSS) diode")
    devices = ts.read_analoggenie(src)
    text = ts.to_spice("ag-1", devices, ["VDD", "VSS", "VIN1", "VOUT1", "VB1"], ["* test"])
    assert lines(text) == [".subckt ag_1 VDD VSS VIN1 VOUT1 VB1",
                           "M0 VOUT1 VB1 VDD VDD pmos4", "M1 VOUT1 VIN1 VSS VSS nmos4",
                           "Q0 VSS VSS net9 pnp",            # substrate 0 = SPICE default
                           "R0 net9 VOUT1", "D0 net1 VSS diode", ".ends ag_1", ".end"]


def test_image2net_pins_and_names():
    golden = {"ckt_type": "x", "ckt_netlist": [
        {"component_type": "PMOS", "port_connection": {"Body": "VDD", "Drain": "out", "Gate": "g", "Source": "VDD"}},
        {"component_type": "NMOS", "port_connection": {"Body": "GND", "Drain": "out", "Gate": "g", "Source": "s"}},
        {"component_type": "Current", "port_connection": {"In": "VDD", "Out": "n1"}},
        {"component_type": "NPN", "port_connection": {"Base": "b", "Collector": "c", "Emitter": "e"}},
        {"component_type": "Res", "port_connection": {"Pos": "Vout\\+", "Neg": "GND"}}]}
    devices = ts.read_image2net(golden)
    assert ts.incompatibilities(devices, []) == []
    assert lines(ts.to_spice("i2n-1", devices, [], ["* test"])) == [
        "M0 out g VDD VDD pmos4", "M1 out g s GND nmos4",
        "I0 VDD n1",                        # In -> Out = n+ -> n-
        "Q0 c b e npn",
        "R0 Vout+ GND",                     # Spectre escape removed
        ".end"]


def test_not_compatible_is_refused():
    """A MOS without its body pin cannot be written without inventing one: refused, no file."""
    golden = {"ckt_type": "x", "ckt_netlist": [
        {"component_type": "PMOS", "port_connection": {"Drain": "out", "Gate": "g", "Source": "VDD"}}]}
    reasons = ts.check_source("json", json.dumps(golden))
    assert len(reasons) == 1 and "body not given" in reasons[0]
    assert ts.check_source("cir", "X0 (a b) opamp")[0].endswith("has no SPICE primitive")
    assert ts.check_source("cir", "M0 (a b c d) nmos4\nm0 (a b c d) nmos4")     # names differ only in case
    try:
        ts.to_spice("i2n-1", ts.read_image2net(golden), [], [])
        raise AssertionError("to_spice wrote a netlist that is not fully SPICE-compatible")
    except ValueError:
        pass


def test_datasets_read_back_equal_to_originals():
    """Every circuit of every dataset has a .sp file that reads back to exactly its original."""
    checked = 0
    for index in sorted((ROOT / "datasets").glob("*/index.json")):
        set_dir = index.parent
        for rec in json.loads(index.read_text(encoding="utf-8"))["circuits"]:
            orig, sp = set_dir / "original" / rec["id"], set_dir / (rec["spice"] or "missing")
            assert sp.is_file(), f"{rec['id']}: no SPICE file"
            if (orig / "netlist.cir").exists():
                devices = ts.read_analoggenie((orig / "netlist.cir").read_text(encoding="utf-8"))
                ports = (orig / "ports.txt").read_text(encoding="utf-8").split()
            else:
                devices = ts.read_image2net(json.loads((orig / "netlist.json").read_text(encoding="utf-8")))
                ports = []
            assert ts.incompatibilities(devices, ports) == [], rec["id"]
            back = ts.read_spice(sp.read_text(encoding="ascii"))
            assert back == (ts.with_default_substrate(devices), ports), rec["id"]
            checked += 1
    print(f"  {checked} dataset circuits checked")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
