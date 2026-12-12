* ag-867: AnalogGenie #867 - PTAT bias with self-biased MOS loop and 1x/10x PNPs
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 339
* Original netlist (AnalogGenie, made by people): original/ag-867/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/867/867.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_867 VDD VSS
Q1 VSS VSS net48 pnp
Q0 VSS VSS net49 pnp
M5 net43 net43 net49 VSS nmos4
M3 net45 net43 net48 VSS nmos4
M1 net43 net45 VDD VDD pmos4
M0 net45 net45 VDD VDD pmos4
.ends ag_867
.end
