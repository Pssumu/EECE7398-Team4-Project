* ag-856: AnalogGenie #856 - MOS self-biased current source with start-up
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 310
* Original netlist (AnalogGenie, made by people): original/ag-856/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/856/856.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_856 VDD VSS IB1 IB2
M1 net023 net07 VSS VSS nmos4
M2 net05 net023 VSS VSS nmos4
M6 net02 net07 VSS VSS nmos4
M8 IB1 net07 VSS VSS nmos4
M7 net05 net02 net07 VSS nmos4
R0 net07 VSS
M0 net023 net07 VDD VDD pmos4
M5 IB2 net05 VDD VDD pmos4
M3 net02 net05 VDD VDD pmos4
M4 net05 net05 VDD VDD pmos4
.ends ag_856
.end
