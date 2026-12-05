* ag-728: AnalogGenie #728 - Cascoded constant-gm (beta-multiplier) bias circuit
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 307
* Original netlist (AnalogGenie, made by people): original/ag-728/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/728/728.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_728 VDD VSS
M1 net5 net6 VDD VDD pmos4
M0 net6 net6 VDD VDD pmos4
M5 net4 net4 VSS VSS nmos4
M4 net10 net4 net9 VSS nmos4
M3 net5 net5 net4 VSS nmos4
M2 net6 net5 net10 VSS nmos4
R0 net9 VSS
.ends ag_728
.end
