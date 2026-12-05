* ag-201: AnalogGenie #201 - Folded cascode with NMOS input and PMOS common-gate device
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 268
* Original netlist (AnalogGenie, made by people): original/ag-201/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/201/201.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_201 VDD VSS VIN1 VOUT1 VB1
M7 net03 VIN1 VSS VSS nmos4
M5 VOUT1 VB1 net03 VDD pmos4
R1 VOUT1 VSS
R0 VDD net03
.ends ag_201
.end
