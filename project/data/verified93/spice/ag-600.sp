* ag-600: AnalogGenie #600 - Clocked regenerative latch with cross-coupled PMOS loads
* Razavi, RF Microelectronics, 2nd ed., page 878
* Original netlist (AnalogGenie, made by people): original/ag-600/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/600/600.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_600 VDD VSS VCLK1 LOGICD1 LOGICD2 LOGICQ1 LOGICQ2
M4 net10 VCLK1 VSS VSS nmos4
M1 LOGICQ1 LOGICD2 net10 VSS nmos4
M0 LOGICQ2 LOGICD1 net10 VSS nmos4
M3 LOGICQ1 LOGICQ2 VDD VDD pmos4
M2 LOGICQ2 LOGICQ1 VDD VDD pmos4
.ends ag_600
.end
