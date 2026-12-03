* ag-991: AnalogGenie #991 - Current-mirror OTA with cascoded output (P6.5-13)
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 349
* Original netlist (AnalogGenie, made by people): original/ag-991/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/991/991.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_991 VDD VSS VIN1 VIN2 VOUT1 VB1 VB2 VB3
M7 VOUT1 VB2 net33 VDD pmos4
M3 net33 net24 VDD VDD pmos4
M2 net24 net24 VDD VDD pmos4
M1 net13 net13 VDD VDD pmos4
M0 net10 net13 VDD VDD pmos4
M10 net10 net10 VSS VSS nmos4
M9 net32 net10 VSS VSS nmos4
M8 VOUT1 VB3 net32 VSS nmos4
M6 net20 VB1 VSS VSS nmos4
M5 net24 VIN1 net20 VSS nmos4
M4 net13 VIN2 net20 VSS nmos4
C0 VOUT1 VSS
.ends ag_991
.end
