* ag-588: AnalogGenie #588 - Cascode stage with RC-filtered self-biased gate
* Razavi, RF Microelectronics, 2nd ed., page 816
* Original netlist (AnalogGenie, made by people): original/ag-588/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/588/588.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_588 VDD VSS VIN1 VOUT1
C0 net5 VSS
R0 net5 VOUT1
L0 VDD VOUT1
M1 VOUT1 net5 net7 VSS nmos4
M0 net7 VIN1 VSS VSS nmos4
.ends ag_588
.end
