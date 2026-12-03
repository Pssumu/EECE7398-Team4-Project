* ag-442: AnalogGenie #442 - Bandgap PTAT core with self-biased cascode mirror
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 747
* Original netlist (AnalogGenie, made by people): original/ag-442/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/442/442.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q2 Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_442 VDD VSS VOUT1
Q2 VSS VSS net9 pnp
Q1 VSS VSS net11 pnp
Q0 VSS VSS net12 pnp
R1 VOUT1 net9
R0 net10 net11
M6 net2 net2 net12 VSS nmos4
M3 net8 net2 net10 VSS nmos4
M7 VOUT1 net8 VDD VDD pmos4
M5 net2 net8 VDD VDD pmos4
M4 net8 net8 VDD VDD pmos4
.ends ag_442
.end
