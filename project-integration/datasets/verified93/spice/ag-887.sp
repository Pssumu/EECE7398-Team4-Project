* ag-887: AnalogGenie #887 - Folded-cascode op amp with PMOS input pair
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 443
* Original netlist (AnalogGenie, made by people): original/ag-887/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/887/887.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_887 VDD VSS VIN1 VIN2 VOUT1 VB1 VB2 VB3
M6 VOUT1 net34 net35 VDD pmos4
M5 net34 net34 net18 VDD pmos4
M4 net18 net18 VDD VDD pmos4
M3 net35 net18 VDD VDD pmos4
M2 net27 VIN2 net9 VDD pmos4
M1 net24 VIN1 net9 VDD pmos4
M0 net9 VB1 VDD VDD pmos4
M10 net27 VB3 VSS VSS nmos4
M9 net24 VB3 VSS VSS nmos4
M8 VOUT1 VB2 net27 VSS nmos4
M7 net34 VB2 net24 VSS nmos4
C0 VOUT1 VSS
.ends ag_887
.end
