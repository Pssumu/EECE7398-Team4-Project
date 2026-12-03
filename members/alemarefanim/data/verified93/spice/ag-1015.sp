* ag-1015: AnalogGenie #1015 - Adaptively biased differential pair
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 402
* Original netlist (AnalogGenie, made by people): original/ag-1015/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1015/1015.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1015 VDD VSS VIN1 VIN2 VB1
M5 net31 net26 VDD VDD pmos4
M4 net7 net26 VDD VDD pmos4
M3 net26 net26 VDD VDD pmos4
M2 net35 net35 VDD VDD pmos4
M1 net36 net35 VDD VDD pmos4
M0 net2 net35 VDD VDD pmos4
M16 net36 net31 VSS VSS nmos4
M15 net31 net31 VSS VSS nmos4
M14 net20 net36 VSS VSS nmos4
M13 net36 net36 VSS VSS nmos4
M12 net20 VB1 VSS VSS nmos4
M11 net20 net7 VSS VSS nmos4
M10 net7 net7 VSS VSS nmos4
M9 net7 net2 VSS VSS nmos4
M8 net2 net2 VSS VSS nmos4
M7 net26 VIN1 net20 VSS nmos4
M6 net35 VIN2 net20 VSS nmos4
.ends ag_1015
.end
