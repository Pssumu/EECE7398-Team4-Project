* ag-1039: AnalogGenie #1039 - Comparator: diode-loaded preamplifier with reset/FB switches and NMOS latch
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 490
* Original netlist (AnalogGenie, made by people): original/ag-1039/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1039/1039.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1039 VDD VSS VIN1 VIN2 VB1 VCLK1 VCLK2 VCLK3 VCLK4 LOGICQ1 LOGICQ2
M1 LOGICQ2 LOGICQ2 VDD VDD pmos4
M0 LOGICQ1 LOGICQ1 VDD VDD pmos4
M11 LOGICQ1 net1 net4 VSS nmos4
M10 net11 VB1 VSS VSS nmos4
M9 net18 VCLK4 net11 VSS nmos4
M8 net4 VCLK3 net11 VSS nmos4
M7 LOGICQ1 LOGICQ2 net18 VSS nmos4
M6 LOGICQ2 LOGICQ1 net18 VSS nmos4
M5 LOGICQ2 net5 net4 VSS nmos4
M4 LOGICQ2 VCLK2 net5 VSS nmos4
M3 LOGICQ1 VCLK1 LOGICQ2 VSS nmos4
M2 LOGICQ1 VCLK1 net1 VSS nmos4
C1 net5 VIN2
C0 net1 VIN1
.ends ag_1039
.end
