* ag-380: AnalogGenie #380 - Cascode PTAT core with PMOS and NMOS cascode mirrors
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 533
* Original netlist (AnalogGenie, made by people): original/ag-380/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/380/380.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_380 VDD VSS
M0 net025 net018 net024 VSS nmos4
M3 net017 VB2 net025 VSS nmos4
M4 net026 net018 net016 VSS nmos4
M2 net018 VB2 net026 VSS nmos4
Q1 VSS VSS net016 pnp
Q0 VSS VSS net020 pnp
M5 net017 VB1 net028 VDD pmos4
M13 net027 net017 VDD VDD pmos4
M1 net028 net017 VDD VDD pmos4
M6 net018 VB1 net027 VDD pmos4
R0 net024 net020
.ends ag_380
.end
