* ag-928: AnalogGenie #928 - Fully differential telescopic-cascode op amp stage
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 834
* Original netlist (AnalogGenie, made by people): original/ag-928/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/928/928.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_928 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VCM1
M3 VOUT2 VB2 net17 VDD pmos4
M2 VOUT1 VB2 net18 VDD pmos4
M1 net17 VB1 VDD VDD pmos4
M0 net18 VB1 VDD VDD pmos4
M8 net14 VCM1 VSS VSS nmos4
M7 net19 VIN2 net14 VSS nmos4
M6 net20 VIN1 net14 VSS nmos4
M5 VOUT2 VB3 net19 VSS nmos4
M4 VOUT1 VB3 net20 VSS nmos4
.ends ag_928
.end
