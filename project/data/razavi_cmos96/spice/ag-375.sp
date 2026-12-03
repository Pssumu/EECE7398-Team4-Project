* ag-375: AnalogGenie #375 - 2VBE generator: stacked PNP emitter followers biased by PMOS current sources
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed., page 520
* Original netlist (AnalogGenie, made by people): original/ag-375/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/375/375.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_375 VDD VSS VOUT1 VB1
M1 VOUT1 VB1 VDD VDD pmos4
M0 net02 VB1 VDD VDD pmos4
Q1 VSS net02 VOUT1 pnp
Q0 VSS VSS net02 pnp
.ends ag_375
.end
