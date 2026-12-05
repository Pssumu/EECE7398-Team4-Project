* ag-305: AnalogGenie #305 - Cascode load stage with resistive CM sensing
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 377
* Original netlist (AnalogGenie, made by people): original/ag-305/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/305/305.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_305 VDD VSS VOUT1 VOUT2 VB1 VB2 VB3 VB4 VCM1
M1 net037 VB4 VSS VSS nmos4
M3 net039 VB4 VSS VSS nmos4
M4 VOUT1 VB1 net037 VSS nmos4
M5 VOUT2 VB1 net039 VSS nmos4
R5 VCM1 VOUT2
R6 VOUT1 VCM1
M6 VOUT1 VB2 net033 VDD pmos4
M7 VOUT2 VB2 net034 VDD pmos4
M8 net033 VB3 VDD VDD pmos4
M9 net034 VB3 VDD VDD pmos4
.ends ag_305
.end
