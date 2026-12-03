* ag-582: AnalogGenie #582 - Inductively loaded cascode stage
* Razavi, RF Microelectronics, 2nd ed., page 778
* Original netlist (AnalogGenie, made by people): original/ag-582/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/582/582.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_582 VDD VSS VIN1 VOUT1 VB1
L0 VDD VOUT1
M1 VOUT1 VB1 net9 VSS nmos4
M0 net9 VIN1 VSS VSS nmos4
.ends ag_582
.end
