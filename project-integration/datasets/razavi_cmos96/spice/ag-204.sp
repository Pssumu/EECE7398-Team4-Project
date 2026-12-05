* ag-204: AnalogGenie #204 - Common-source stage with source degeneration and PMOS load driven from the source
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 269
* Original netlist (AnalogGenie, made by people): original/ag-204/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/204/204.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_204 VDD VSS VIN1 VOUT1
M0 VOUT1 net07 VDD VDD pmos4
M1 VOUT1 VIN1 net07 VSS nmos4
R0 VDD VOUT1
R3 net07 VSS
.ends ag_204
.end
