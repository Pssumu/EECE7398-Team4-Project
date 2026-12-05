* ag-601: AnalogGenie #601 - Clocked NAND latch stage with clocked inverters (TSPC style)
* Razavi, RF Microelectronics, 2nd ed., page 880
* Original netlist (AnalogGenie, made by people): original/ag-601/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/601/601.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_601 VDD VSS VCLK1 VLOGICA1 VLOGICB1 LOGICQ2
M4 net20 VCLK1 net28 VSS nmos4
M5 net28 LOGICA1 net27 VSS nmos4
M6 net27 LOGICB1 VSS VSS nmos4
M7 net15 VCLK1 VSS VSS nmos4
M8 LOGICQ2 net15 VSS VSS nmos4
M0 net20 LOGICB1 VDD VDD pmos4
M1 net20 LOGICA1 VDD VDD pmos4
M2 net15 net20 VDD VDD pmos4
M3 LOGICQ2 VCLK1 VDD VDD pmos4
.ends ag_601
.end
