* ag-1041: AnalogGenie #1041 - High-speed comparator: preamp, latch, self-biased diff amp, output driver
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 492
* Original netlist (AnalogGenie, made by people): original/ag-1041/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1041/1041.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1041 VDD VSS VIN1 VIN2 VOUT1 IB1
M3 net20 net20 VDD VDD pmos4
M9 VOUT1 net39 VDD VDD pmos4
M6 net39 net19 net36 VDD pmos4
M5 net31 net45 net36 VDD pmos4
M4 net45 net20 VDD VDD pmos4
M2 net36 net31 VDD VDD pmos4
M1 net19 net12 VDD VDD pmos4
M0 net12 net12 VDD VDD pmos4
M23 VOUT1 net39 VSS VSS nmos4
M22 net39 net19 net35 VSS nmos4
M21 net31 net45 net35 VSS nmos4
M20 IB1 IB1 VSS VSS nmos4
M19 net15 IB1 VSS VSS nmos4
M18 net22 net22 VSS VSS nmos4
M17 net45 net45 net22 VSS nmos4
M16 net45 net19 net22 VSS nmos4
M15 net19 net45 net22 VSS nmos4
M14 net19 net19 net22 VSS nmos4
M13 net35 net31 VSS VSS nmos4
M12 net20 VIN2 net15 VSS nmos4
M11 net12 VIN1 net15 VSS nmos4
.ends ag_1041
.end
