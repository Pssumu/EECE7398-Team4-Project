* ag-333: AnalogGenie #333 - Two-stage op amp with PMOS input pair and NMOS mirror load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 408
* Original netlist (AnalogGenie, made by people): original/ag-333/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/333/333.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_333 VDD VSS VIN1 VIN2 VOUT1 VB1
M8 net4 net4 VSS VSS nmos4
M2 net3 net4 VSS VSS nmos4
M0 VOUT1 net3 VSS VSS nmos4
M7 net3 VIN2 net1 VDD pmos4
M6 net4 VIN1 net1 VDD pmos4
M5 net1 VB1 VDD VDD pmos4
M4 VOUT1 VB1 VDD VDD pmos4
.ends ag_333
.end
