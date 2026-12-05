* ag-205: AnalogGenie #205 - Cascode with PMOS current injection at the cascode node
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 269
* Original netlist (AnalogGenie, made by people): original/ag-205/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/205/205.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_205 VDD VSS VIN1 VOUT1 VB1 VB2
M1 net04 VIN1 VSS VSS nmos4
M0 VOUT1 VB2 net04 VSS nmos4
M2 net04 VB1 VDD VDD pmos4
R0 VDD VOUT1
.ends ag_205
.end
