* ag-365: AnalogGenie #365 - Telescopic-cascode OTA with source-follower outputs and resistive CMFB sensing
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 491
* Original netlist (AnalogGenie, made by people): original/ag-365/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/365/365.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_365 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4
M1 VOUT1 net048 VSS VSS nmos4
M8 net050 VB4 VSS VSS nmos4
M3 net054 VIN1 net050 VSS nmos4
M4 net051 VB1 net055 VSS nmos4
M11 net049 VB1 net054 VSS nmos4
M6 VOUT2 net048 VSS VSS nmos4
M10 net055 VIN2 net050 VSS nmos4
M5 VOUT1 net049 VDD VDD pmos4
M7 VOUT2 net051 VDD VDD pmos4
M12 net049 VB2 net45 net45 pmos4
M13 net051 VB2 net42 net42 pmos4
M14 net45 VB3 VDD VDD pmos4
M15 net42 VB3 VDD VDD pmos4
R1 net048 VOUT2
R0 VOUT1 net048
.ends ag_365
.end
