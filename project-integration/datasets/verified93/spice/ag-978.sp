* ag-978: AnalogGenie #978 - Two-stage CMOS op amp
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 268
* Original netlist (AnalogGenie, made by people): original/ag-978/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/978/978.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_978 VDD VSS VIN1 VIN2 VOUT1 VB1
M2 VOUT1 net13 VDD VDD pmos4
M1 net12 net12 VDD VDD pmos4
M0 net13 net12 VDD VDD pmos4
M6 VOUT1 VB1 VSS VSS nmos4
M5 net9 VB1 VSS VSS nmos4
M4 net13 VIN2 net9 VSS nmos4
M3 net12 VIN1 net9 VSS nmos4
.ends ag_978
.end
