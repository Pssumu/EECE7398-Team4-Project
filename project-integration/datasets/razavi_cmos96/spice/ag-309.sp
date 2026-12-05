* ag-309: AnalogGenie #309 - Fully differential telescopic-style cascode amplifier with triode-tail CMFB (M7/M8)
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 382
* Original netlist (AnalogGenie, made by people): original/ag-309/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/309/309.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_309 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4 VB5
M1 net029 VB4 VSS VSS nmos4
M3 net030 VB4 VSS VSS nmos4
M4 VOUT1 VB1 net029 VSS nmos4
M5 VOUT2 VB1 net030 VSS nmos4
M12 net19 VB5 net09 VSS nmos4
M0 net028 VIN2 net19 VSS nmos4
M11 net09 VOUT2 VSS VSS nmos4
M10 net09 VOUT1 VSS VSS nmos4
M2 net027 VIN1 net19 VSS nmos4
M6 VOUT1 VB2 net027 VDD pmos4
M7 VOUT2 VB2 net028 VDD pmos4
M8 net027 VB3 VDD VDD pmos4
M9 net028 VB3 VDD VDD pmos4
.ends ag_309
.end
