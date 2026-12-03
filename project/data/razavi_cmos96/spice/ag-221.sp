* ag-221: AnalogGenie #221 - Differential pair with source-coupling degeneration resistor and two tail sources
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 272
* Original netlist (AnalogGenie, made by people): original/ag-221/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/221/221.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_221 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1
M10 VOUT2 VIN2 net05 VSS nmos4
M9 VOUT1 VIN1 net04 VSS nmos4
M8 net05 VB1 VSS VSS nmos4
M7 net04 VB1 VSS VSS nmos4
R3 net04 net05
R2 VOUT2 VDD
R1 VOUT1 VDD
.ends ag_221
.end
