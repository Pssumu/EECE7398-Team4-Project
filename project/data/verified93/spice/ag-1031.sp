* ag-1031: AnalogGenie #1031 - Clamped comparator with cascode output stage
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 467
* Original netlist (AnalogGenie, made by people): original/ag-1031/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1031/1031.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1031 VDD VSS VIN1 VIN2 VOUT1 VB1
M6 VOUT1 net30 net42 VDD pmos4
M5 net35 net30 net41 VDD pmos4
M4 net9 net9 VDD VDD pmos4
M3 net20 net9 VDD VDD pmos4
M2 net41 net35 VDD VDD pmos4
M1 net42 net17 VDD VDD pmos4
M0 net17 net17 VDD VDD pmos4
R1 net20 net19
R0 net35 net30
M14 net11 VB1 VSS VSS nmos4
M13 net30 VB1 VSS VSS nmos4
M12 net40 net19 VSS VSS nmos4
M11 net39 net19 VSS VSS nmos4
M10 VOUT1 net20 net40 VSS nmos4
M9 net19 net20 net39 VSS nmos4
M8 net17 VIN1 net11 VSS nmos4
M7 net9 VIN2 net11 VSS nmos4
C0 VOUT1 VSS
.ends ag_1031
.end
