* ag-17: AnalogGenie #17 - Common-source gain stage with source-follower buffer
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 68
* Original netlist (AnalogGenie, made by people): original/ag-17/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/17/17.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_17 VDD VSS VIN1 VOUT1
R1 VOUT1 VSS
R0 VDD net2
M1 net2 VIN1 VSS VSS nmos4
M0 VDD net2 VOUT1 VSS nmos4
.ends ag_17
.end
