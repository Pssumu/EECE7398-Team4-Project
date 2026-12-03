r"""
Hand-written reference circuits in the IR format.

five_t_ota(): the 5-transistor OTA (the circuit in AMSchem's Fig. 2), drawn the textbook way:

            VDD rail  (y = 0)
     M3 (diode) ---- M4          PMOS current mirror, mirror images about x = 10
      |               |-- VOUT
     M1 ----------- M2           NMOS differential pair, INP from the left, INN from the right
           \     /
             M5   <- BIAS        tail current source, centred on the axis
            VSS rail  (y = 20)
"""
from __future__ import annotations

from .ir import (
    Block, BlockKind, Device, DeviceType, Layout, Mirror, NetRole, Netlist, Placement,
    PortPlacement, Rail, Side, Stage, StageRole, Structure, SymmetryGroup,
)


def five_t_ota() -> tuple[Netlist, Structure, Layout]:
    def mos(id_, kind, d, g, s, b):
        return Device(id_, kind, {"D": d, "G": g, "S": s, "B": b},
                      params={"W": "10u", "L": "1u"}, model=f"{kind.value}_model")

    N, P = DeviceType.NMOS, DeviceType.PMOS
    netlist = Netlist(
        name="five_t_ota",
        devices=[
            mos("M1", N, "N1", "INP", "TAIL", "VSS"),
            mos("M2", N, "VOUT", "INN", "TAIL", "VSS"),
            mos("M3", P, "N1", "N1", "VDD", "VDD"),     # diode-connected: gate tied to drain
            mos("M4", P, "VOUT", "N1", "VDD", "VDD"),
            mos("M5", N, "TAIL", "BIAS", "VSS", "VSS"),
        ],
        ports=["INP", "INN", "VOUT", "BIAS", "VDD", "VSS"],
        supply_nets=["VDD"],
        ground_nets=["VSS"],
        source_file="examples.five_t_ota",
    )

    structure = Structure(
        circuit="five_t_ota",
        blocks=[
            Block("B1", BlockKind.DIFF_PAIR, ["M1", "M2"], {"M1": "left", "M2": "right"}),
            Block("B2", BlockKind.CURRENT_MIRROR, ["M3", "M4"], {"M3": "reference", "M4": "output"}),
            Block("B3", BlockKind.TAIL_SOURCE, ["M5"]),
        ],
        stages=[
            Stage("S1", 0, StageRole.INPUT, ["B1", "B2", "B3"], ["M1", "M2", "M3", "M4", "M5"],
                  input_nets=["INP", "INN"], output_nets=["VOUT"]),
        ],
        symmetry=[SymmetryGroup("AX1", [("M1", "M2"), ("M3", "M4")], on_axis=["M5"])],
        net_roles={
            "VDD": NetRole.SUPPLY, "VSS": NetRole.GROUND,
            "INP": NetRole.INPUT, "INN": NetRole.INPUT, "VOUT": NetRole.OUTPUT,
            "BIAS": NetRole.BIAS, "N1": NetRole.INTERNAL, "TAIL": NetRole.INTERNAL,
        },
    )

    H = Mirror.HORIZONTAL
    layout = Layout(
        circuit="five_t_ota",
        placements=[
            # The MOS channel (D/S line) sits 1 unit right of the symbol centre, or left when mirrored,
            # so columns are aligned on the channel: x = 7 (left branch), 13 (right), 10 (axis).
            Placement("M3", 8, 4, mirror=H, group="B2"),   # mirrored: gate faces M4; channel x = 7
            Placement("M4", 12, 4, group="B2"),            # gate faces M3; channel x = 13
            Placement("M1", 6, 10, group="B1"),            # gate faces left (INP); channel x = 7
            Placement("M2", 14, 10, mirror=H, group="B1"), # gate faces right (INN); channel x = 13
            Placement("M5", 9, 16, group="B3"),            # channel on the symmetry axis x = 10
        ],
        ports=[
            PortPlacement("INP", 0, 10, Side.LEFT),
            PortPlacement("INN", 20, 10, Side.RIGHT),
            PortPlacement("VOUT", 20, 7, Side.RIGHT),
            PortPlacement("BIAS", 0, 16, Side.LEFT),
        ],
        rails=[Rail("VDD", 0, 0, 20), Rail("VSS", 20, 0, 20)],
        produced_by="hand",
    )
    return netlist, structure, layout
