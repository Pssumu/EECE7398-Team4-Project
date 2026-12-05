* ag-858: AnalogGenie #858 - PTAT current generator with PNP pair and bias output
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 314
* Original netlist (AnalogGenie, made by people): original/ag-858/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/858/858.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
* Substrate of Q1 Q0 is 0 in the source; not written, because a 3-node Q has its substrate on 0 in SPICE.
.subckt ag_858 VDD VSS IB1
M5 net02 net02 net015 VSS nmos4
M3 net05 net02 net016 VSS nmos4
R0 net016 net019
Q1 VSS VSS net019 pnp
Q0 VSS VSS net015 pnp
M2 IB1 net05 VDD VDD pmos4
M1 net02 net05 VDD VDD pmos4
M0 net05 net05 VDD VDD pmos4
.ends ag_858
.end
