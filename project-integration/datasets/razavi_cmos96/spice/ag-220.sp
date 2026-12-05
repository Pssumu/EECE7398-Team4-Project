* ag-220: AnalogGenie #220 - Differential pair with split source degeneration and tail current source
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 272
* Original netlist (AnalogGenie, made by people): original/ag-220/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/220/220.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_220 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1
R1 VOUT2 VDD
R0 VOUT1 VDD
R3 net09 net06
R2 net06 net07
M1 net06 VB1 VSS VSS nmos4
M2 VOUT2 VIN2 net09 VSS nmos4
M0 VOUT1 VIN1 net07 VSS nmos4
.ends ag_220
.end
