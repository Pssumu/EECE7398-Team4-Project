* ag-94: AnalogGenie #94 - Differential pair with resistor from M1 drain to tail
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 132
* Original netlist (AnalogGenie, made by people): original/ag-94/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/94/94.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_94 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1
R1 VOUT2 VDD
R0 VOUT1 VDD
R2 net07 VOUT1
M2 VOUT2 VIN2 net07 VSS nmos4
M0 VOUT1 VIN1 net07 VSS nmos4
M1 net07 VB1 VSS VSS nmos4
.ends ag_94
.end
