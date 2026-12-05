* ag-166: AnalogGenie #166 - Common-source stage with PMOS current-mirror load driving RD and CL
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 203
* Original netlist (AnalogGenie, made by people): original/ag-166/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/166/166.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_166 VDD VSS VIN1 VOUT1
R0 VOUT1 VSS
C0 VOUT1 VSS
M0 net9 VIN1 VSS VSS nmos4
M2 VOUT1 net9 VDD VDD pmos4
M1 net9 net9 VDD VDD pmos4
.ends ag_166
.end
