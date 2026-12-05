* ag-219: AnalogGenie #219 - Common-source stage with degenerated PMOS current-source load
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 271
* Original netlist (AnalogGenie, made by people): original/ag-219/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/219/219.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_219 VDD VSS VIN1 VOUT1 VB1
M0 VOUT1 VIN1 VSS VSS nmos4
R1 net04 VDD
M2 VOUT1 VB1 net04 VDD pmos4
.ends ag_219
.end
