* ag-329: AnalogGenie #329 - Folded-cascode differential amplifier
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 403
* Original netlist (AnalogGenie, made by people): original/ag-329/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/329/329.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_329 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4 VB5
M0 net01 VB5 VSS VSS nmos4
M11 net030 VIN1 net01 VSS nmos4
M10 net031 VIN2 net01 VSS nmos4
M1 net034 VB4 VSS VSS nmos4
M3 net035 VB4 VSS VSS nmos4
M4 VOUT1 VB1 net034 VSS nmos4
M5 VOUT2 VB1 net035 VSS nmos4
M6 VOUT1 VB2 net030 VDD pmos4
M7 VOUT2 VB2 net031 VDD pmos4
M8 net030 VB3 VDD VDD pmos4
M9 net031 VB3 VDD VDD pmos4
.ends ag_329
.end
