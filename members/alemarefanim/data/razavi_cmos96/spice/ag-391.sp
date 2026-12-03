* ag-391: AnalogGenie #391 - Differential pair with capacitive common-mode feedback to the tail
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 571
* Original netlist (AnalogGenie, made by people): original/ag-391/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/391/391.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_391 VDD VSS VIN1 VIN2 VB1
M5 VOUT2 VIN2 net012 VSS nmos4
M3 VOUT1 VIN1 net012 VSS nmos4
M0 net012 net013 VSS VSS nmos4
M9 VOUT2 VB1 VDD VDD pmos4
M8 VOUT1 VB1 VDD VDD pmos4
C0 VOUT1 net013
C1 net013 VOUT2
.ends ag_391
.end
