* ag-376: AnalogGenie #376 - Self-biased PTAT current reference with output mirror
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 523
* Original netlist (AnalogGenie, made by people): original/ag-376/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/376/376.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_376 VDD VSS IOUT1
R0 net019 net015
M3 net03 net03 net011 VSS nmos4
M1 net014 net03 net019 VSS nmos4
Q1 VSS VSS net015 pnp
Q0 VSS VSS net011 pnp
M4 net014 net014 VDD VDD pmos4
M6 IOUT1 net014 VDD VDD pmos4
M5 net03 net014 VDD VDD pmos4
.ends ag_376
.end
