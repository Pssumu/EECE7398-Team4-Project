* ag-929: AnalogGenie #929 - Fully differential CMOS folded-cascode op amp
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 835
* Original netlist (AnalogGenie, made by people): original/ag-929/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/929/929.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_929 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4 VCM1
M6 VOUT2 VB4 net30 VDD pmos4
M5 VOUT1 VB4 net31 VDD pmos4
M4 net30 VB2 VDD VDD pmos4
M3 net31 VB2 VDD VDD pmos4
M2 net25 VIN2 net11 VDD pmos4
M1 net24 VIN1 net11 VDD pmos4
M0 net11 VB1 VDD VDD pmos4
M10 net25 VCM1 VSS VSS nmos4
M9 net24 VCM1 VSS VSS nmos4
M8 VOUT2 VB3 net25 VSS nmos4
M7 VOUT1 VB3 net24 VSS nmos4
.ends ag_929
.end
