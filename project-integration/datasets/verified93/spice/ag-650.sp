* ag-650: AnalogGenie #650 - Source-coupled Schmitt trigger with resistor loads
* Camenzind, Designing Analog Chips, page 12-8
* Original netlist (AnalogGenie, made by people): original/ag-650/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/650/650.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_650 VDD VSS VIN1 VOUT1
R1 VDD VOUT1
R0 VDD net5
R6 net7 VSS
M0 VOUT1 net5 net7 VSS nmos4
M13 net5 VIN1 net7 VSS nmos4
.ends ag_650
.end
