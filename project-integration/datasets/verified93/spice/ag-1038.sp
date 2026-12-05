* ag-1038: AnalogGenie #1038 - Latched comparator with input sampling switches
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 487
* Original netlist (AnalogGenie, made by people): original/ag-1038/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1038/1038.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1038 VDD VSS VIN1 VOUT1 VOUT2 VREF1 VLATCH1 VLATCH2
M2 VOUT2 VOUT1 net16 VDD pmos4
M1 VOUT1 VOUT2 net16 VDD pmos4
M0 net16 VLATCH2 VDD VDD pmos4
M7 net15 VLATCH1 VSS VSS nmos4
M6 VOUT2 VOUT1 net15 VSS nmos4
M5 VOUT1 VOUT2 net15 VSS nmos4
M4 VIN1 VLATCH2 VOUT2 VSS nmos4
M3 VREF1 VLATCH2 VOUT1 VSS nmos4
.ends ag_1038
.end
