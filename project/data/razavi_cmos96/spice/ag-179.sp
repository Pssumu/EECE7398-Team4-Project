* ag-179: AnalogGenie #179 - Cascode stage with gate RC networks and PMOS load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 216
* Original netlist (AnalogGenie, made by people): original/ag-179/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/179/179.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_179 VDD VSS VIN1 VOUT1 VB1
M2 VOUT1 net6 VDD VDD pmos4
R0 VB1 net7
R1 net6 VOUT1
M0 net11 VIN1 VSS VSS nmos4
M1 VOUT1 net7 net11 VSS nmos4
C1 VSS net6
C0 net7 VOUT1
.ends ag_179
.end
