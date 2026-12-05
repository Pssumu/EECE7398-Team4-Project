* ag-943: AnalogGenie #943 - PTAT current reference with diodes and resistor
* Allen, Holberg, CMOS Analog Circuit Design, 3rd ed., page 158
* Original netlist (AnalogGenie, made by people): original/ag-943/netlist.cir
*   https://raw.githubusercontent.com/xz-group/AnalogGenie/efc25358939c6bedd247f28d3df61066964f3a90/Dataset/943/943.cir
* Converted to SPICE syntax by scripts/to_spice.py: same devices, pins and net names.
* No component values or device models: the source has none.
* Pin order: M drain gate source bulk | Q collector base emitter | D anode cathode | R C L node1 node2 | I n+ n- (current n+ -> source -> n-)
.subckt ag_943 VDD VSS IOUT1
M3 net38 net39 net37 VSS nmos4
M6 net39 net39 net36 VSS nmos4
R0 net37 net35
M2 IOUT1 net38 VDD VDD pmos4
M1 net38 net38 VDD VDD pmos4
M0 net39 net38 VDD VDD pmos4
D1 net35 VSS diode
D0 net36 VSS diode
.ends ag_943
.end
