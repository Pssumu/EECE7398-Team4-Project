* ag-575: AnalogGenie #575 - Cross-coupled LC oscillator with input-driven tail transistor
* Razavi, RF Microelectronics, 2nd ed., page 708
* Original netlist (AnalogGenie, made by people): original/ag-575/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/575/575.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_575 VDD VSS VIN1 VOUT1 VOUT2
C1 VOUT2 VSS
C0 VSS VOUT1
L1 VDD VOUT2
L0 VDD VOUT1
M2 net8 VIN1 VSS VSS nmos4
M1 VOUT2 VOUT1 net8 VSS nmos4
M0 VOUT1 VOUT2 net8 VSS nmos4
.ends ag_575
.end
