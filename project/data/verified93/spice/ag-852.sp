* ag-852: AnalogGenie #852 - Threshold-referenced self-biased current source
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 306
* Original netlist (AnalogGenie, made by people): original/ag-852/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/852/852.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_852 VDD VSS IOUT1
R0 VDD net2
R1 net5 VSS
M1 net2 net5 VSS VSS nmos4
M0 IOUT1 net2 net5 VSS nmos4
.ends ag_852
.end
