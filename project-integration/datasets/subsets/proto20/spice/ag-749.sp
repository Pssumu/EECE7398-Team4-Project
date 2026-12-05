* ag-749: AnalogGenie #749 - CMOS inverter comparator with offset cancellation
* Chan Carusone, Johns, Martin, Analog Integrated Circuit Design, 2nd ed., page 442
* Original netlist (AnalogGenie, made by people): original/ag-749/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/749/749.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_749 VDD VSS VIN1 VOUT1 VCONT1 VCONT2 VCONT3
C1 net4 net3
C0 VOUT1 VSS
M3 net3 VCONT2 VIN1 VSS nmos4
M2 VOUT1 VCONT3 net4 VSS nmos4
M1 VOUT1 net4 VSS VSS nmos4
M0 net3 VCONT1 VSS VSS nmos4
M5 VOUT1 net4 VDD VDD pmos4
.ends ag_749
.end
