* ag-381: AnalogGenie #381 - Low-voltage cascode PTAT core self-biased by R2 and R3
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 533
* Original netlist (AnalogGenie, made by people): original/ag-381/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/381/381.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_381 VDD VSS
M8 net032 net08 net028 VSS nmos4
M5 net07 net025 net032 VSS nmos4
M4 net031 net08 net023 VSS nmos4
M3 net08 net025 net031 VSS nmos4
Q1 VSS VSS net023 pnp
Q0 VSS VSS net026 pnp
R0 net028 net026
R1 net025 net08
R2 net024 net07
M7 net024 net07 net029 VDD pmos4
M13 net030 net024 VDD VDD pmos4
M1 net029 net024 VDD VDD pmos4
M6 net025 net07 net030 VDD pmos4
.ends ag_381
.end
