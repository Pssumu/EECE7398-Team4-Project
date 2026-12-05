* ag-983: AnalogGenie #983 - Two-stage op amp with a cascoded first stage
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 312
* Original netlist (AnalogGenie, made by people): original/ag-983/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/983/983.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_983 VDD VSS VIN1 VIN2 VOUT1 VB1
M16 VOUT1 net98 VDD VDD pmos4
M15 VSS net97 net98 VDD pmos4
M14 net98 net89 VDD VDD pmos4
M0 net113 net89 VDD VDD pmos4
M5 net89 net90 net113 VDD pmos4
M4 net97 net90 net112 VDD pmos4
M3 net93 net95 VDD VDD pmos4
M2 net95 net95 VDD VDD pmos4
M1 net112 net89 VDD VDD pmos4
M17 VOUT1 VB1 VSS VSS nmos4
M13 net91 VB1 VSS VSS nmos4
M12 net110 VIN2 net91 VSS nmos4
M11 net95 VIN2 net91 VSS nmos4
M10 net95 VIN1 net91 VSS nmos4
M9 net111 VIN1 net91 VSS nmos4
M8 net90 net93 net111 VSS nmos4
M7 net93 net93 net91 VSS nmos4
M6 net97 net93 net110 VSS nmos4
R0 net89 net90
C0 net97 VOUT1
.ends ag_983
.end
