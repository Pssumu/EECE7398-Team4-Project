* ag-1006: AnalogGenie #1006 - Class B folded-cascode differential-output op-amp
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 391
* Original netlist (AnalogGenie, made by people): original/ag-1006/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1006/1006.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1006 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VB1 VB2 VB3 VB4
M7 VOUT2 VB2 net43 VDD pmos4
M6 VOUT1 VB2 net47 VDD pmos4
M5 net40 VB2 net11 VDD pmos4
M4 net24 VB2 net14 VDD pmos4
M3 net43 VB1 VDD VDD pmos4
M2 net47 VB1 VDD VDD pmos4
M1 net14 VB1 VDD VDD pmos4
M0 net11 VB1 VDD VDD pmos4
M20 net55 net40 VSS VSS nmos4
M19 net40 VB4 net55 VSS nmos4
M18 net54 net40 VSS VSS nmos4
M17 VOUT1 VB4 net54 VSS nmos4
M16 net53 net24 VSS VSS nmos4
M15 net24 VB4 net53 VSS nmos4
M14 net52 net24 VSS VSS nmos4
M13 VOUT2 VB4 net52 VSS nmos4
M12 net17 VB3 VSS VSS nmos4
M11 net47 VIN2 net17 VSS nmos4
M10 net14 VIN2 net17 VSS nmos4
M9 net43 VIN1 net17 VSS nmos4
M8 net11 VIN1 net17 VSS nmos4
C1 VOUT1 VSS
C0 VOUT2 VSS
.ends ag_1006
.end
