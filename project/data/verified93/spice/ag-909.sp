* ag-909: AnalogGenie #909 - Two-stage CMOS op-amp with Miller RZ-C compensation
* Gray, Hurst, Lewis, Meyer, Analysis and Design of Analog Integrated Circuits, 5th ed., page 648
* Original netlist (AnalogGenie, made by people): original/ag-909/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/909/909.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_909 VDD VSS VIN1 VIN2 VOUT1 IB1
M9 net24 VIN2 net21 VDD pmos4
M8 net19 VIN1 net21 VDD pmos4
M1 IB1 IB1 VDD VDD pmos4
M7 VOUT1 IB1 VDD VDD pmos4
M0 net21 IB1 VDD VDD pmos4
M6 VOUT1 net24 VSS VSS nmos4
M5 net24 net19 VSS VSS nmos4
M4 net19 net19 VSS VSS nmos4
R0 net31 net24
C1 VOUT1 VSS
C0 VOUT1 net31
.ends ag_909
.end
