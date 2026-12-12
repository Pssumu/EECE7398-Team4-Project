* ag-20: AnalogGenie #20 - Source follower with NMOS current source and load resistor
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 72
* Original netlist (AnalogGenie, made by people): original/ag-20/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/20/20.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_20 VDD VSS VIN1 VOUT1 VB1
M0 VOUT1 VB1 VSS VSS nmos4
M1 VDD VIN1 VOUT1 VSS nmos4
R0 VOUT1 VSS
.ends ag_20
.end
