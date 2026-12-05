* ag-990: AnalogGenie #990 - Two-stage op amp with PMOS cascode mirror load (P6.5-9)
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 349
* Original netlist (AnalogGenie, made by people): original/ag-990/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/990/990.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_990 VDD VSS VIN1 VIN2 VOUT1
M5 net20 net8 net21 VDD pmos4
M4 net32 net8 net19 VDD pmos4
M3 VOUT1 net21 VDD VDD pmos4
M2 net21 net19 VDD VDD pmos4
M1 net19 net19 VDD VDD pmos4
M0 net9 net9 VDD VDD pmos4
M11 VOUT1 net8 VSS VSS nmos4
M10 net8 net8 VSS VSS nmos4
M9 net18 net8 VSS VSS nmos4
M8 net32 VIN1 net18 VSS nmos4
M7 net20 VIN2 net18 VSS nmos4
M6 net9 net9 net8 VSS nmos4
C1 VOUT1 VSS
C0 VOUT1 net20
.ends ag_990
.end
