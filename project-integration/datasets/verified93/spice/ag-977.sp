* ag-977: AnalogGenie #977 - Six source followers with diode and current-source loads
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 258
* Original netlist (AnalogGenie, made by people): original/ag-977/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/977/977.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_977 VDD VSS VIN1 VIN2 VIN3 VIN4 VIN5 VIN6 VOUT1 VOUT2 VOUT3 VOUT4 VOUT5 VOUT6 VB1 VB2
M9 VOUT5 VB1 VSS VSS nmos4
M8 VDD VIN5 VOUT5 VSS nmos4
M6 VDD VDD VOUT4 VSS nmos4
M5 VDD VIN3 VOUT3 VSS nmos4
M1 VOUT1 VOUT1 VSS VSS nmos4
M0 VDD VIN1 VOUT1 VSS nmos4
M11 VSS VIN6 VOUT6 VDD pmos4
M10 VOUT6 VB2 VDD VDD pmos4
M7 VSS VIN4 VOUT4 VDD pmos4
M4 VSS VSS VOUT3 VDD pmos4
M3 VSS VIN2 VOUT2 VDD pmos4
M2 VOUT2 VOUT2 VDD VDD pmos4
.ends ag_977
.end
