* ag-568: AnalogGenie #568 - TSPC flip-flop with merged NAND input
* Razavi, RF Microelectronics, 2nd ed., page 698
* Original netlist (AnalogGenie, made by people): original/ag-568/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/568/568.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_568 VDD VSS VCLK1 LOGICA1 LOGICB1 LOGICQ1
M1 net32 VCLK1 net20 VSS nmos4
M5 net29 net20 VSS VSS nmos4
M2 net20 LOGICB1 net35 VSS nmos4
M7 LOGICQ1 net29 VSS VSS nmos4
M8 net35 LOGICA1 VSS VSS nmos4
M0 net32 LOGICB1 VDD VDD pmos4
M6 LOGICQ1 net30 VDD VDD pmos4
M3 net30 net32 VDD VDD pmos4
M4 net29 VCLK1 net30 VDD pmos4
M9 net32 LOGICA1 VDD VDD pmos4
.ends ag_568
.end
