* ag-926: AnalogGenie #926 - Two-stage fully differential op-amp with Miller compensation
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 824
* Original netlist (AnalogGenie, made by people): original/ag-926/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/926/926.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_926 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VCM1
M4 net23 VIN2 net17 VDD pmos4
M3 net12 VIN1 net17 VDD pmos4
M2 VOUT1 VB1 VDD VDD pmos4
M1 net17 VCM1 VDD VDD pmos4
M0 VOUT2 VB1 VDD VDD pmos4
M9 VOUT1 net23 VSS VSS nmos4
M8 net23 VB2 VSS VSS nmos4
M7 net12 VB2 VSS VSS nmos4
M5 VOUT2 net12 VSS VSS nmos4
C1 net23 VOUT1
C0 net12 VOUT2
.ends ag_926
.end
