* ag-407: AnalogGenie #407 - Two differential pairs with resistor loads, second pair driven by the first's outputs
* Razavi, Design of Analog CMOS Integrated Circuits, 2nd ed.
* Original netlist (AnalogGenie, made by people): original/ag-407/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/407/407.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_407 VDD VSS VIN1 VIN2 VB1
R0 VDD net22
R3 VDD net28
R2 VDD net29
R1 VDD net24
M5 net25 VB1 VSS VSS nmos4
M4 net23 VB1 VSS VSS nmos4
M3 net29 net22 net25 VSS nmos4
M2 net28 net24 net25 VSS nmos4
M1 net24 VIN2 net23 VSS nmos4
M0 net22 VIN1 net23 VSS nmos4
.ends ag_407
.end
