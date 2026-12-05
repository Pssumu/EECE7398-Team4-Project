* ag-734: AnalogGenie #734 - Sub-1V resistive-divider bandgap reference with power-on reset
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 320
* Original netlist (AnalogGenie, made by people): original/ag-734/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/734/734.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_734 VDD VSS VCONT1 VREF1
M7 net7 net14 net15 VDD pmos4
M6 net7 net24 net8 VDD pmos4
M5 VREF1 net15 VDD VDD pmos4
M4 net24 net15 VDD VDD pmos4
M3 net14 net15 VDD VDD pmos4
M2 net10 net15 VDD VDD pmos4
M1 net15 net8 VDD VDD pmos4
M0 net8 net8 VDD VDD pmos4
M10 net15 VCONT1 VSS VSS nmos4
M9 net10 net10 VSS VSS nmos4
M8 net7 net10 VSS VSS nmos4
C1 net14 VSS
C0 VDD net15
R3 VREF1 VSS
R2 net24 VSS
R1 net24 net21
R0 net14 VSS
D3 net21 VSS diode
D2 net21 VSS diode
D1 net21 VSS diode
D0 net14 VSS diode
.ends ag_734
.end
