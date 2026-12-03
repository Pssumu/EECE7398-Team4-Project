* ag-240: AnalogGenie #240 - Common-gate input stage driving a CS current output
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 283
* Original netlist (AnalogGenie, made by people): original/ag-240/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/240/240.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_240 VDD VSS IIN1 IOUT1 VB1
M2 IOUT1 net05 VSS VSS nmos4
M0 net05 VB1 IIN1 VSS nmos4
R1 net05 VDD
.ends ag_240
.end
