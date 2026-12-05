* ag-364: AnalogGenie #364 - Two-stage op amp: telescopic-cascode first stage with common-source outputs
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 490
* Original netlist (AnalogGenie, made by people): original/ag-364/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/364/364.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_364 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4 VB5
M4 net035 VB1 net040 VSS nmos4
M11 net032 VB1 net041 VSS nmos4
M3 net041 VIN1 net034 VSS nmos4
M10 net040 VIN2 net034 VSS nmos4
M6 VOUT2 VB4 VSS VSS nmos4
M1 VOUT1 VB4 VSS VSS nmos4
M8 net034 VB5 VSS VSS nmos4
M15 net21 VB3 VDD VDD pmos4
M14 net16 VB3 VDD VDD pmos4
M13 net035 VB2 net21 net21 pmos4
M12 net032 VB2 net16 net16 pmos4
M7 VOUT2 net035 VDD VDD pmos4
M5 VOUT1 net032 VDD VDD pmos4
.ends ag_364
.end
