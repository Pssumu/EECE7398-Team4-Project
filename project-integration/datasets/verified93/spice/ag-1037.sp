* ag-1037: AnalogGenie #1037 - Dynamic latched comparator (Lewis-Gray type)
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 487
* Original netlist (AnalogGenie, made by people): original/ag-1037/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/1037/1037.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_1037 VDD VSS VIN1 VIN2 VOUT1 VOUT2 VCLK1
M9 net71 VIN2 VSS VSS nmos4
M8 net74 VIN1 VSS VSS nmos4
M7 net72 VOUT2 net71 VSS nmos4
M6 net73 VOUT1 net74 VSS nmos4
M5 VOUT1 VCLK1 net72 VSS nmos4
M4 VOUT2 VCLK1 net73 VSS nmos4
M0 VOUT2 VCLK1 VDD VDD pmos4
M3 VOUT1 VCLK1 VDD VDD pmos4
M2 VOUT1 VOUT2 VDD VDD pmos4
M1 VOUT2 VOUT1 VDD VDD pmos4
.ends ag_1037
.end
