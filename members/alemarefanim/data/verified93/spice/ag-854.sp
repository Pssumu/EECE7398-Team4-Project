* ag-854: AnalogGenie #854 - Self-biased supply-independent current reference
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 309
* Original netlist (AnalogGenie, made by people): original/ag-854/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/854/854.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_854 VDD VSS IB1 IB2
M5 net02 net07 VSS VSS nmos4
M4 IB1 net07 VSS VSS nmos4
M3 net05 net02 net07 VSS nmos4
R0 net07 VSS
M2 IB2 net05 VDD VDD pmos4
M1 net02 net05 VDD VDD pmos4
M0 net05 net05 VDD VDD pmos4
.ends ag_854
.end
