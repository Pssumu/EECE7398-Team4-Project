* ag-369: AnalogGenie #369 - Supply-independent bias with source-degenerated mirror
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 511
* Original netlist (AnalogGenie, made by people): original/ag-369/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/369/369.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_369 VDD VSS
M4 net014 net012 net017 VSS nmos4
M1 net012 net012 VSS VSS nmos4
R0 net017 VSS
M13 net014 net014 VDD VDD pmos4
M3 net012 net014 VDD VDD pmos4
.ends ag_369
.end
