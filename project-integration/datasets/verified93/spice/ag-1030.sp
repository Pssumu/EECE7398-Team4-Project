* ag-1030: AnalogGenie #1030 - Push-pull (symmetrical) CMOS OTA
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 467
* Original netlist (AnalogGenie, made by people): original/ag-1030/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1030/1030.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1030 VDD VSS VIN1 VIN2 VOUT1 VB1
M3 net20 net11 VDD VDD pmos4
M2 VOUT1 net17 VDD VDD pmos4
M1 net17 net17 VDD VDD pmos4
M0 net11 net11 VDD VDD pmos4
M8 VOUT1 net20 VSS VSS nmos4
M7 net20 net20 VSS VSS nmos4
M6 net10 VB1 VSS VSS nmos4
M5 net17 VIN1 net10 VSS nmos4
M4 net11 VIN2 net10 VSS nmos4
C0 VOUT1 VSS
.ends ag_1030
.end
