* ag-586: AnalogGenie #586 - Class-A and class-C stages combined on a shared inductor load
* Razavi, RF Microelectronics, 2nd ed., page 811
* Original netlist (AnalogGenie, made by people): original/ag-586/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/586/586.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_586 VDD VSS VIN1 VB1
M1 net13 net8 VSS VSS nmos4
M0 net13 net7 VSS VSS nmos4
C2 VIN1 net7
C1 VIN1 net8
C0 net13 net18
R2 net7 VB1
R1 net8 VSS
R0 net18 VSS
L0 VDD net13
.ends ag_586
.end
