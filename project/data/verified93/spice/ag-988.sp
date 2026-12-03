* ag-988: AnalogGenie #988 - Two-stage op-amp with MOS-diode nulling resistor
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 346
* Original netlist (AnalogGenie, made by people): original/ag-988/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/988/988.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_988 VDD VSS VIN1 VIN2 VOUT1 VB1
M12 net25 net25 net18 net18 pmos4
M4 VOUT1 net18 VDD VDD pmos4
M3 net26 net26 VDD VDD pmos4
M2 net18 net26 VDD VDD pmos4
M1 net18 net11 VDD VDD pmos4
M0 net11 net11 VDD VDD pmos4
M11 VOUT1 VB1 VSS VSS nmos4
M10 net26 VB1 VSS VSS nmos4
M9 net25 VB1 VSS VSS nmos4
M8 net10 VB1 VSS VSS nmos4
M7 net18 VIN1 net10 VSS nmos4
M6 net11 VIN2 net10 VSS nmos4
C1 VOUT1 VSS
C0 VOUT1 net25
.ends ag_988
.end
