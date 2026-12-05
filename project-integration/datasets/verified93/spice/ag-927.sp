* ag-927: AnalogGenie #927 - Fully differential two-stage CMOS op amp with CMFB sense circuit
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 827
* Original netlist (AnalogGenie, made by people): original/ag-927/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/927/927.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_927 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VCM1
M6 net70 net70 VDD VDD pmos4
M0 VOUT2 VB1 VDD VDD pmos4
M4 net57 VIN2 net55 VDD pmos4
M3 net52 VIN1 net55 VDD pmos4
M2 VOUT1 VB1 VDD VDD pmos4
M1 net55 net70 VDD VDD pmos4
M15 net67 VB3 VSS VSS nmos4
M14 net70 VOUT2 net67 VSS nmos4
M13 VDD VCM1 net67 VSS nmos4
M12 net64 VB3 VSS VSS nmos4
M11 VDD VCM1 net64 VSS nmos4
M10 net70 VOUT1 net64 VSS nmos4
M9 VOUT1 net57 VSS VSS nmos4
M8 net57 VB2 VSS VSS nmos4
M7 net52 VB2 VSS VSS nmos4
M5 VOUT2 net52 VSS VSS nmos4
C1 net57 VOUT1
C0 net52 VOUT2
.ends ag_927
.end
