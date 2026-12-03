* ag-773: AnalogGenie #773 - CMOS inverter transconductor with series control transistors
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 496
* Original netlist (AnalogGenie, made by people): original/ag-773/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/773/773.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_773 VDD VSS VIN1 VOUT1 VCONT1 VCONT2
M3 VSS VCONT2 net8 VDD pmos4
M2 VOUT1 VIN1 net9 VDD pmos4
M1 VOUT1 VIN1 net8 VSS nmos4
M0 VDD VCONT1 net9 VSS nmos4
.ends ag_773
.end
