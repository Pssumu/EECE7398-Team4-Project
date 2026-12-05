* ag-96: AnalogGenie #96 - Differential pair with PMOS loads gate-tied to the tail
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 133
* Original netlist (AnalogGenie, made by people): original/ag-96/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/96/96.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_96 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1
M2 VOUT2 VIN2 net017 VSS nmos4
M0 VOUT1 VIN1 net017 VSS nmos4
M1 net017 VB1 VSS VSS nmos4
M4 VOUT2 net017 VDD VDD pmos4
M3 VOUT1 net017 VDD VDD pmos4
.ends ag_96
.end
