* ag-1028: AnalogGenie #1028 - Fully differential two-stage op amp (no CMFB)
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 440
* Original netlist (AnalogGenie, made by people): original/ag-1028/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1028/1028.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1028 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2
M4 VOUT2 net15 net22 VDD pmos4
M3 VOUT1 net9 net22 VDD pmos4
M2 net22 VB1 VDD VDD pmos4
M1 net15 VB1 VDD VDD pmos4
M0 net9 VB1 VDD VDD pmos4
M9 VOUT2 VB2 VSS VSS nmos4
M8 VOUT1 VB2 VSS VSS nmos4
M7 net13 VB2 VSS VSS nmos4
M6 net15 VIN2 net13 VSS nmos4
M5 net9 VIN1 net13 VSS nmos4
.ends ag_1028
.end
