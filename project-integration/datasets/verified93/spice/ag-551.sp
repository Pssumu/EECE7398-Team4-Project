* ag-551: AnalogGenie #551 - Charge pump with cascode devices and second-order loop filter
* Razavi, RF Microelectronics, 2nd ed., page 631
* Original netlist (AnalogGenie, made by people): original/ag-551/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/551/551.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_551 VDD VSS VB1 VB2 VCONT1 VCONT2 VCONT3
C0 VCONT3 VSS
C1 net039 VSS
R0 net039 VCONT3
M1 net041 VCONT2 VSS VSS nmos4
M0 VCONT3 VB2 net041 VSS nmos4
M3 net040 VCONT1 VDD VDD pmos4
M2 VCONT3 VB1 net040 VDD pmos4
.ends ag_551
.end
