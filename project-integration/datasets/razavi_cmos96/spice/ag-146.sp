* ag-146: AnalogGenie #146 - Current mirror with source degeneration in the diode branch
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 168
* Original netlist (AnalogGenie, made by people): original/ag-146/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/146/146.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_146 VDD VSS
R2 net14 VSS
R0 VDD net7
R1 VDD net13
M1 net13 net7 VSS VSS nmos4
M0 net7 net7 net14 VSS nmos4
.ends ag_146
.end
