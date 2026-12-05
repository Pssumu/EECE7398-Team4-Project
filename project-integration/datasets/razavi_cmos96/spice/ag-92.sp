* ag-92: AnalogGenie #92 - Fully differential cascode with diode loads and resistor between the cascode sources
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 132
* Original netlist (AnalogGenie, made by people): original/ag-92/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/92/92.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_92 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2
M2 net017 VIN2 net016 VSS nmos4
M0 net014 VIN1 net016 VSS nmos4
M1 net016 VB1 VSS VSS nmos4
M6 VOUT2 VB2 net017 VSS nmos4
M5 VOUT1 VB2 net014 VSS nmos4
M4 VOUT2 VOUT2 VDD VDD pmos4
M3 VOUT1 VOUT1 VDD VDD pmos4
R0 net017 net014
.ends ag_92
.end
